from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.errors import conflict
from app.db.models import Booking, BookingStatus, Business, Payment, PaymentStatus
from app.services.payments import refund_payment


ALLOWED_BOOKING_TRANSITIONS: dict[BookingStatus, set[BookingStatus]] = {
    BookingStatus.held: {BookingStatus.confirmed, BookingStatus.cancelled, BookingStatus.expired},
    BookingStatus.pending: {BookingStatus.confirmed, BookingStatus.cancelled},
    BookingStatus.confirmed: {BookingStatus.completed, BookingStatus.cancelled, BookingStatus.no_show},
    BookingStatus.completed: set(),
    BookingStatus.cancelled: set(),
    BookingStatus.no_show: set(),
    BookingStatus.expired: set(),
}


@dataclass(frozen=True)
class CancellationConsequence:
    outcome: str
    refund_minor: int
    retained_minor: int
    message: str


def transition_booking(booking: Booking, target: BookingStatus) -> None:
    if target == booking.status:
        return
    if target not in ALLOWED_BOOKING_TRANSITIONS[booking.status]:
        raise conflict(f'Booking cannot move from {booking.status.value} to {target.value}')
    booking.status = target


def cancellation_consequence(
    business: Business,
    booking: Booking,
    at: datetime,
    paid_minor: int,
) -> CancellationConsequence:
    if booking.status not in {BookingStatus.held, BookingStatus.pending, BookingStatus.confirmed}:
        raise conflict('This booking cannot be cancelled')
    free_until = booking.starts_at - timedelta(hours=business.free_cancellation_hours)
    if at <= free_until:
        return CancellationConsequence(
            outcome='full_refund',
            refund_minor=paid_minor,
            retained_minor=0,
            message='You can cancel for a full refund.',
        )
    retained = min(paid_minor, round(paid_minor * business.deposit_percent / Decimal('100')))
    refund = paid_minor - retained
    return CancellationConsequence(
        outcome='partial_refund' if refund else 'no_refund',
        refund_minor=refund,
        retained_minor=retained,
        message='This is a late cancellation; the deposit is retained.',
    )


def refund_for_cancellation(
    db: Session,
    booking: Booking,
    consequence: CancellationConsequence,
    actor_id: UUID,
    idempotency_key: str,
) -> None:
    payment = db.scalar(
        select(Payment)
        .where(Payment.booking_id == booking.id, Payment.status.in_([PaymentStatus.succeeded, PaymentStatus.partially_refunded]))
        .with_for_update()
    )
    if payment is None or consequence.refund_minor == 0:
        return
    refund_payment(db, payment, consequence.refund_minor, idempotency_key, 'booking_cancellation', actor_id)
