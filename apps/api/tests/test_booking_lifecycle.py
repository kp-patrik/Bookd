from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi import HTTPException

from app.db.models import BookingStatus
from app.services.booking_lifecycle import cancellation_consequence, transition_booking


def test_cancellation_policy_is_full_refund_inside_window(business_factory, booking_factory):
    business = business_factory(free_cancellation_hours=2, deposit_percent=Decimal('25'))
    booking = booking_factory(business=business, starts_at=datetime.now(UTC) + timedelta(hours=4))

    consequence = cancellation_consequence(
        business,
        booking,
        datetime.now(UTC),
        1000,
    )

    assert consequence.outcome == 'full_refund'
    assert consequence.refund_minor == 1000
    assert consequence.retained_minor == 0


def test_cancellation_policy_retains_deposit_outside_window(business_factory, booking_factory):
    business = business_factory(free_cancellation_hours=2, deposit_percent=Decimal('25'))
    booking = booking_factory(business=business, starts_at=datetime.now(UTC) + timedelta(hours=1))

    consequence = cancellation_consequence(
        business,
        booking,
        datetime.now(UTC),
        1000,
    )

    assert consequence.outcome == 'partial_refund'
    assert consequence.refund_minor == 750
    assert consequence.retained_minor == 250


def test_terminal_booking_status_cannot_change(booking_factory):
    booking = booking_factory(status=BookingStatus.completed)

    with pytest.raises(HTTPException):
        transition_booking(booking, BookingStatus.cancelled)
