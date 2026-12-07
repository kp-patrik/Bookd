from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.services.availability import WorkWindow, generate_slots


def test_slot_generation_respects_buffers_and_breaks() -> None:
    slots = generate_slots(
        local_day=date(2025, 1, 6),
        timezone=ZoneInfo('Europe/Bucharest'),
        windows=[WorkWindow(time(9), time(13))],
        duration=timedelta(minutes=75),
        blocked=[(
            datetime(2025, 1, 6, 10, 15, tzinfo=ZoneInfo('Europe/Bucharest')),
            datetime(2025, 1, 6, 11, tzinfo=ZoneInfo('Europe/Bucharest')),
        )],
    )

    assert slots[0][0].strftime('%H:%M') == '09:00'
    assert all(slot[0].strftime('%H:%M') >= '11:00' for slot in slots[1:])
    assert all(slot[1] - slot[0] == timedelta(minutes=75) for slot in slots)


def test_slot_generation_uses_business_timezone_on_dst_day() -> None:
    slots = generate_slots(
        local_day=date(2025, 3, 30),
        timezone=ZoneInfo('Europe/Amsterdam'),
        windows=[WorkWindow(time(9), time(11))],
        duration=timedelta(minutes=60),
        blocked=[],
    )

    assert slots[0][0].isoformat() == '2025-03-30T09:00:00+02:00'
