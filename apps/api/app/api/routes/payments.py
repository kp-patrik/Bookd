from __future__ import annotations

from uuid import UUID

import stripe
from fastapi import APIRouter, Depends, Header, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.api.errors import not_found
from app.core.config import get_settings
from app.db.models import Payment, User, WebhookEvent
from app.services.payments import create_payment_intent, refund_payment

router = APIRouter(prefix='/payments', tags=['payments'])


class DepositIntentRequest(BaseModel):
    booking_id: UUID
    idempotency_key: str = Field(min_length=8, max_length=128)


class RefundRequest(BaseModel):
    amount_minor: int = Field(gt=0)
    idempotency_key: str = Field(min_length=8, max_length=128)
    reason: str | None = Field(default=None, max_length=255)


@router.post('/deposit-intent')
def create_deposit_intent(
    payload: DepositIntentRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    from app.db.models import Booking

    booking = db.scalar(select(Booking).where(Booking.id == payload.booking_id, Booking.customer_id == user.id))
    if booking is None:
        raise not_found('Booking not found')
    try:
        payment, client_secret = create_payment_intent(db, booking, user.id, payload.idempotency_key)
        db.commit()
    except stripe.StripeError:
        db.rollback()
        raise
    db.refresh(payment)
    return {
        'payment_id': payment.id,
        'payment_intent_id': payment.provider_payment_id,
        'client_secret': client_secret,
        'status': payment.status.value,
        'amount_minor': payment.amount_minor,
        'currency': payment.currency,
    }


@router.post('/webhooks/stripe')
async def stripe_webhook(
    request: Request,
    db: Session = Depends(get_db),
    stripe_signature: str | None = Header(default=None, alias='Stripe-Signature'),
) -> JSONResponse:
    settings = get_settings()
    if not settings.stripe_webhook_secret:
        return JSONResponse({'error': 'Stripe webhook secret is not configured'}, status_code=503)
    raw_body = await request.body()
    if not stripe_signature:
        return JSONResponse({'error': 'Missing Stripe signature'}, status_code=400)
    try:
        event = stripe.Webhook.construct_event(raw_body, stripe_signature, settings.stripe_webhook_secret)
    except (ValueError, stripe.error.SignatureVerificationError):
        return JSONResponse({'error': 'Invalid Stripe webhook signature'}, status_code=400)
    event_id = str(event['id'])
    statement = insert(WebhookEvent).values(
        provider='stripe',
        event_id=event_id,
        event_type=str(event['type']),
        payload=event.to_dict_recursive(),
    ).on_conflict_do_nothing(index_elements=['event_id']).returning(WebhookEvent.id)
    inserted_id = db.execute(statement).scalar_one_or_none()
    if inserted_id is None:
        db.rollback()
        return JSONResponse({'status': 'duplicate'})
    webhook_event = db.scalar(select(WebhookEvent).where(WebhookEvent.event_id == event_id))
    if webhook_event is None:
        db.rollback()
        return JSONResponse({'error': 'Could not persist webhook event'}, status_code=500)
    db.commit()
    from app.jobs import process_stripe_webhook

    process_stripe_webhook.delay(str(webhook_event.id))
    return JSONResponse({'status': 'accepted'})


@router.post('/{payment_id}/refund')
def refund(
    payment_id: UUID,
    payload: RefundRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    payment = db.scalar(select(Payment).where(Payment.id == payment_id, Payment.customer_id == user.id).with_for_update())
    if payment is None:
        raise not_found('Payment not found')
    try:
        record = refund_payment(db, payment, payload.amount_minor, payload.idempotency_key, payload.reason, user.id)
        db.commit()
    except stripe.StripeError:
        db.rollback()
        raise
    return {'refund_id': record.id, 'provider_refund_id': record.provider_refund_id, 'amount_minor': record.amount_minor}
