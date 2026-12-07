from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Iterable
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db.models import (
    Booking,
    BookingStatus,
    Business,
    BusinessHours,
    Location,
    Service,
    Staff,
    StaffSchedule,
    StaffService,
    TimeOff,
)


@dataclass(frozen=True)
class Slot:
    starts_at: datetime
    ends_at: datetime
    staff_id: UUID
    location_id: UUID


@dataclass(frozen=True)
class WorkWindow:
    starts_at: time
    ends_at: time


def _overlaps(start: datetime, end: datetime, other_start: datetime, other_end: datetime) -> bool:
    return start < other_end and end > other_start


def generate_slots(
    *,
    local_day: date,
    timezone: ZoneInfo,
    windows: Iterable[WorkWindow],
    duration: timedelta,
    blocked: Iterable[tuple[datetime, datetime]],
    step: timedelta = timedelta(minutes=15),
) -> list[tuple[datetime, datetime]]:
    slots: list[tuple[datetime, datetime]] = []
    for window in windows:
        cursor = datetime.combine(local_day, window.starts_at, timezone)
        window_end = datetime.combine(local_day, window.ends_at, timezone)
        while cursor + duration <= window_end:
            end = cursor + duration
            if not any(_overlaps(cursor, end, blocked_start, blocked_end) for blocked_start, blocked_end in blocked):
                slots.append((cursor, end))
            cursor += step
    return slots


def _windows_for_staff(
    staff_id: UUID,
    local_day: date,
    business_hours: dict[int, BusinessHours],
    schedules: dict[UUID, dict[int, StaffSchedule]],
) -> list[WorkWindow]:
    schedule = schedules.get(staff_id, {}).get(local_day.weekday())
    if schedule is not None:
        return [] if schedule.is_closed else [WorkWindow(schedule.starts_at, schedule.ends_at)]
    hours = business_hours.get(local_day.weekday())
    return [] if hours is None or hours.is_closed else [WorkWindow(hours.opens_at, hours.closes_at)]


def _subtract_breaks(window: WorkWindow, breaks: list[dict[str, str]]) -> list[WorkWindow]:
    windows = [window]
    for item in breaks:
        break_start = time.fromisoformat(item['starts_at'])
        break_end = time.fromisoformat(item['ends_at'])
        next_windows: list[WorkWindow] = []
        for current in windows:
            if break_end <= current.starts_at or break_start >= current.ends_at:
                next_windows.append(current)
                continue
            if current.starts_at < break_start:
                next_windows.append(WorkWindow(current.starts_at, break_start))
            if break_end < current.ends_at:
                next_windows.append(WorkWindow(break_end, current.ends_at))
        windows = next_windows
    return windows


def _blocked_bookings(db: Session, staff_id: UUID, start: datetime, end: datetime) -> list[tuple[datetime, datetime]]:
    rows = db.scalars(select(Booking).where(
        Booking.staff_id == staff_id,
        Booking.starts_at < end,
        Booking.ends_at > start,
        Booking.deleted_at.is_(None),
        or_(
            Booking.status.in_([BookingStatus.pending, BookingStatus.confirmed]),
            (Booking.status == BookingStatus.held) & (Booking.hold_expires_at > datetime.now(start.tzinfo)),
        ),
    )).all()
    return [(row.starts_at, row.ends_at) for row in rows]


def availability_for_service(
    db: Session,
    service: Service,
    date_from: date,
    date_to: date,
    staff_id: UUID | None = None,
    location_id: UUID | None = None,
) -> list[Slot]:
    business = db.get(Business, service.business_id)
    if business is None:
        return []
    locations = db.scalars(select(Location).where(Location.business_id == service.business_id, Location.deleted_at.is_(None))).all()
    if location_id:
        locations = [location for location in locations if location.id == location_id]
    allowed_staff_ids = db.scalars(select(StaffService.staff_id).join(Staff).where(
        StaffService.service_id == service.id,
        Staff.business_id == service.business_id,
        Staff.active.is_(True),
        Staff.deleted_at.is_(None),
    )).all()
    if staff_id is not None:
        allowed_staff_ids = [candidate for candidate in allowed_staff_ids if candidate == staff_id]
    staff_rows = db.scalars(select(Staff).where(Staff.id.in_(allowed_staff_ids))).all()
    schedules = {
        staff.id: {schedule.weekday: schedule for schedule in staff.schedules}
        for staff in staff_rows
    }
    timezone = ZoneInfo(business.timezone)
    results: list[Slot] = []
    current = date_from
    duration = timedelta(minutes=service.duration_minutes + service.buffer_minutes)
    while current <= date_to:
        for location in locations:
            hours = {hour.weekday: hour for hour in location.hours}
            time_off = db.scalars(select(TimeOff).where(
                TimeOff.location_id == location.id,
                TimeOff.ends_at > datetime.combine(current, time.min, timezone),
                TimeOff.starts_at < datetime.combine(current + timedelta(days=1), time.min, timezone),
            )).all()
            for staff in staff_rows:
                blocked = _blocked_bookings(
                    db,
                    staff.id,
                    datetime.combine(current, time.min, timezone),
                    datetime.combine(current + timedelta(days=1), time.min, timezone),
                )
                blocked.extend((item.starts_at, item.ends_at) for item in time_off if item.staff_id is None or item.staff_id == staff.id)
                for starts_at, ends_at in generate_slots(
                    local_day=current,
                    timezone=timezone,
                    windows=[
                        window
                        for window in _windows_for_staff(staff.id, current, hours, schedules)
                        for window in _subtract_breaks(
                            window,
                            [] if staff.id in schedules else (
                                [{'starts_at': item['starts_at'], 'ends_at': item['ends_at']} for item in hours[current.weekday()].breaks]
                                if current.weekday() in hours else []
                            ),
                        )
                    ],
                    duration=duration,
                    blocked=blocked,
                ):
                    results.append(Slot(starts_at, ends_at, staff.id, location.id))
        current += timedelta(days=1)
    return sorted(results, key=lambda slot: (slot.starts_at, slot.staff_id.int))


def choose_staff(slots: Iterable[Slot], starts_at: datetime, ends_at: datetime) -> UUID | None:
    candidates = [slot for slot in slots if slot.starts_at == starts_at and slot.ends_at == ends_at]
    return candidates[0].staff_id if candidates else None
