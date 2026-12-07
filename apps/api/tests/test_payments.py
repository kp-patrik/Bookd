import hashlib
import hmac
import json
import time
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app
from app.services.payments import to_minor_units, transition_payment
from app.db.models import BookingItem, BookingStatus, Business, Payment, PaymentStatus
from app.services import payments as payment_service


def _signed_payload(payload: bytes, secret: str) -> str:
    timestamp = str(int(time.time()))
    digest = hmac.new(secret.encode(), f'{timestamp}.{payload.decode()}'.encode(), hashlib.sha256).hexdigest()
    return f't={timestamp},v1={digest}'


def test_payment_amount_is_server_minor_units() -> None:
    from decimal import Decimal

    assert to_minor_units(Decimal('12.34')) == 1234


def test_payment_state_transitions_are_restricted() -> None:
    payment = Payment(
        booking_id='00000000-0000-0000-0000-000000000001',
        customer_id='00000000-0000-0000-0000-000000000002',
        amount=12,
        amount_minor=1200,
        currency='EUR',
        idempotency_key='state-test-key',
        status=PaymentStatus.requires_payment,
    )
    transition_payment(payment, PaymentStatus.succeeded)
    assert payment.status == PaymentStatus.succeeded

    try:
        transition_payment(payment, PaymentStatus.failed)
    except ValueError:
        pass
    else:
        raise AssertionError('invalid payment transition was accepted')


def test_payment_intent_uses_booking_total_not_client_amount(
    monkeypatch,
    db,
    booking_factory,
    service_factory,
) -> None:
    booking = booking_factory(
        status=BookingStatus.held,
        hold_expires_at=datetime.now(UTC) + timedelta(minutes=5),
    )
    service = service_factory(business=db.get(Business, booking.business_id))
    booking.items.append(BookingItem(
        service_id=service.id,
        staff_id=booking.staff_id,
        service_name=service.name,
        duration_minutes=service.duration_minutes,
        unit_price=service.price,
        quantity=1,
    ))
    captured: dict[str, int] = {}

    class FakeIntent:
        id = 'pi_server_amount'
        client_secret = 'secret'

    monkeypatch.setattr(payment_service, 'configure_stripe', lambda: None)
    monkeypatch.setattr(
        payment_service.stripe.PaymentIntent,
        'create',
        lambda **kwargs: (captured.update({'amount': kwargs['amount']}) or FakeIntent()),
    )
    payment_service.create_payment_intent(db, booking, booking.customer_id, 'server-amount-key')

    assert captured['amount'] == int(service.price * 100)


def test_forged_and_replayed_stripe_webhooks_are_rejected_or_ignored(monkeypatch) -> None:
    secret = 'whsec_test_bookd'
    settings = get_settings()
    monkeypatch.setattr(settings, 'stripe_webhook_secret', secret)
    monkeypatch.setattr('app.jobs.process_stripe_webhook.delay', lambda _: None)
    event_id = f'evt_test_payment_failed_{uuid4()}'
    payload = json.dumps({
        'id': event_id,
        'type': 'payment_intent.payment_failed',
        'data': {'object': {'id': 'pi_test_payment'}},
    }).encode()
    client = TestClient(app)

    forged = client.post(
        '/api/v1/payments/webhooks/stripe',
        content=payload,
        headers={'Stripe-Signature': 't=1,v1=forged'},
    )
    assert forged.status_code == 400

    signed = client.post(
        '/api/v1/payments/webhooks/stripe',
        content=payload,
        headers={'Stripe-Signature': _signed_payload(payload, secret)},
    )
    assert signed.status_code == 200
    replay = client.post(
        '/api/v1/payments/webhooks/stripe',
        content=payload,
        headers={'Stripe-Signature': _signed_payload(payload, secret)},
    )
    assert replay.status_code == 200
    assert replay.json() == {'status': 'duplicate'}
