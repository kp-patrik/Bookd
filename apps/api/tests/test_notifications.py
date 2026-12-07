from datetime import UTC, datetime, time
from uuid import uuid4

from app.db.models import NotificationPreference, OutboxEvent
from app.services.notifications import quiet_hours
from app.services.outbox import reschedule


def test_quiet_hours_supports_overnight_window():
    preference = NotificationPreference(
        user_id=uuid4(),
        notification_type='booking_reminder',
        quiet_hours_start=time(22),
        quiet_hours_end=time(8),
    )

    assert quiet_hours(preference, datetime(2026, 11, 5, 23, tzinfo=UTC))
    assert quiet_hours(preference, datetime(2026, 11, 5, 7, tzinfo=UTC))
    assert not quiet_hours(preference, datetime(2026, 11, 5, 12, tzinfo=UTC))


def test_outbox_retries_then_dead_letters():
    event = OutboxEvent(
        aggregate_type='booking',
        aggregate_id=uuid4(),
        event_type='booking.reminder',
        event_key='reminder-1',
        payload={},
    )

    for _ in range(10):
        reschedule(event)

    assert event.attempts == 10
    assert event.dead_lettered_at is not None
