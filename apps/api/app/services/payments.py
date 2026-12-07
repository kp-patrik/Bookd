from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID

import stripe
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.errors import conflict, not_found
from app.core.config import get_settings
from app.db.models import AuditLog, Booking, BookingStatus, Business, Payment, PaymentStatus, Refund, WebhookEvent

_MINOR_UNIT = Decimal('100')


def to_minor_units(amount: Decimal) -> int:
    value = (amount * _MINOR_UNIT).quantize(Decimal('1'), rounding=ROUND_HALF_UP)
    if value <= 0:
        raise ValueError('Payment amount must be positive')
    return int(value)


def transition_payment(payment: Payment, target: PaymentStatus) -> None:
    allowed = {
        PaymentStatus.requires_payment: {PaymentStatus.succeeded, PaymentStatus.failed},
        PaymentStatus.succeeded: {PaymentStatus.refunded, PaymentStatus.partially_refunded},
        PaymentStatus.failed: set(),
        PaymentStatus.refunded: set(),
        PaymentStatus.partially_refunded: {PaymentStatus.refunded},
    }
    if target != payment.status and target not in allowed[payment.status]:
        raise ValueError(f'Invalid payment transition: {payment.status.value} -> {target.value}')
    payment.status = target


def configure_stripe() -> None:
    settings = get_settings()
    if not settings.stripe_secret_key:
        raise RuntimeError('STRIPE_SECRET_KEY is required for payments')
    stripe.api_key = settings.stripe_secret_key


def booking_amount(booking: Booking) -> Decimal:
    return sum(
        (item.unit_price * item.quantity for item in booking.items),
        Decimal('0'),
    )


def create_payment_intent(
    db: Session,
    booking: Booking,
    customer_id: UUID,
    idempotency_key: str,
) -> tuple[Payment, str]:
    if booking.customer_id != customer_id:
        raise not_found('Booking not found')
    if booking.status not in {BookingStatus.held, BookingStatus.pending}:
        raise conflict('This booking cannot be paid')
    amount = booking_amount(booking)
    amount_minor = to_minor_units(amount)
    settings = get_settings()
    if settings.payments_mode == 'connect':
        raise RuntimeError('Stripe Connect payments are not enabled')
    existing = db.scalar(select(Payment).where(Payment.idempotency_key == idempotency_key).with_for_update())
    if existing:
        if existing.provider_payment_id is None:
            raise RuntimeError('Payment record is missing its provider payment ID')
        configure_stripe()
        intent = stripe.PaymentIntent.retrieve(existing.provider_payment_id)
        return existing, intent.client_secret
    configure_stripe()
    business = db.get(Business, booking.business_id)
    if business is None:
        raise not_found('Business not found')
    intent = stripe.PaymentIntent.create(
        amount=amount_minor,
        currency=business.currency.lower(),
        automatic_payment_methods={'enabled': True},
        metadata={'booking_id': str(booking.id), 'business_id': str(booking.business_id)},
        idempotency_key=idempotency_key,
    )
    payment = Payment(
        booking_id=booking.id,
        customer_id=customer_id,
        provider='stripe',
        provider_payment_id=intent.id,
        amount=amount,
        amount_minor=amount_minor,
        currency=business.currency.upper(),
        status=PaymentStatus.requires_payment,
        idempotency_key=idempotency_key,
    )
    db.add(payment)
    db.flush()
    return payment, intent.client_secret


def process_webhook_event(db: Session, event: WebhookEvent) -> None:
    payload = event.payload
    event_object = payload.get('data', {}).get('object', {})
    provider_payment_id = event_object.get('payment_intent') or event_object.get('id')
    payment = db.scalar(
        select(Payment)
        .where(Payment.provider_payment_id == provider_payment_id)
        .with_for_update()
    )
    if payment is None:
        event.processed_at = datetime.now(UTC)
        return
    booking = db.scalar(select(Booking).where(Booking.id == payment.booking_id).with_for_update())
    if booking is None:
        event.processed_at = datetime.now(UTC)
        return
    target: PaymentStatus | None = None
    if event.event_type == 'payment_intent.succeeded':
        target = PaymentStatus.succeeded
        if booking.status in {BookingStatus.held, BookingStatus.pending}:
            booking.status = BookingStatus.confirmed
            booking.hold_expires_at = None
    elif event.event_type == 'payment_intent.payment_failed':
        target = PaymentStatus.failed
    elif event.event_type == 'charge.refunded':
        refunded_minor = int(event_object.get('amount_refunded', 0))
        target = PaymentStatus.refunded if refunded_minor >= payment.amount_minor else PaymentStatus.partially_refunded
    elif event.event_type == 'charge.dispute.created':
        db.add(AuditLog(
            action='payment.dispute.created',
            entity_type='payment',
            entity_id=payment.id,
            business_id=booking.business_id,
            changes={'event_id': event.event_id},
        ))
    if target is not None:
        transition_payment(payment, target)
    event.processed_at = datetime.now(UTC)


def refund_payment(
    db: Session,
    payment: Payment,
    amount_minor: int,
    idempotency_key: str,
    reason: str | None,
    actor_id: UUID,
) -> Refund:
    if amount_minor <= 0:
        raise ValueError('Refund amount must be positive')
    existing = db.scalar(select(Refund).where(Refund.idempotency_key == idempotency_key).with_for_update())
    if existing:
        return existing
    already_refunded = db.scalar(select(Refund.amount_minor).where(Refund.payment_id == payment.id)) or 0
    if already_refunded + amount_minor > payment.amount_minor:
        raise conflict('Refund exceeds the amount paid')
    if payment.status not in {PaymentStatus.succeeded, PaymentStatus.partially_refunded}:
        raise conflict('Only successful payments can be refunded')
    configure_stripe()
    refund = stripe.Refund.create(
        payment_intent=payment.provider_payment_id,
        amount=amount_minor,
        reason='requested_by_customer' if reason == 'requested_by_customer' else None,
        idempotency_key=idempotency_key,
    )
    record = Refund(
        payment_id=payment.id,
        provider_refund_id=refund.id,
        amount=Decimal(amount_minor) / _MINOR_UNIT,
        amount_minor=amount_minor,
        idempotency_key=idempotency_key,
        reason=reason,
    )
    db.add(record)
    transition_payment(
        payment,
        PaymentStatus.refunded if already_refunded + amount_minor == payment.amount_minor else PaymentStatus.partially_refunded,
    )
    db.add(AuditLog(
        actor_id=actor_id,
        business_id=db.scalar(select(Booking.business_id).where(Booking.id == payment.booking_id)),
        action='payment.refund.requested',
        entity_type='payment',
        entity_id=payment.id,
        changes={'amount_minor': amount_minor, 'refund_id': refund.id},
    ))
    db.flush()
    return record
