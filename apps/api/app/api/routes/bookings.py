from datetime import UTC, datetime, time, timedelta
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.api.errors import bad_request, conflict, not_found
from app.api.schemas import AvailabilityQuery, BookingAction, BookingCreate, BookingOut
from app.db.models import Booking, BookingItem, BookingStatus, BusinessHours, Service, Staff, TimeOff, User
from app.services.perks import PerkEngine
from app.services.waitlist import WaitlistService
from app.services.cache import delete_prefix
from app.services.outbox import enqueue

router = APIRouter(prefix='/bookings', tags=['bookings'])


def get_booking(db: Session, booking_id: UUID, user: User) -> Booking:
    booking = db.scalar(select(Booking).where(Booking.id == booking_id, Booking.customer_id == user.id, Booking.deleted_at.is_(None)).with_for_update())
    if booking is None:
        raise not_found('Booking not found')
    return booking


@router.get('', response_model=list[BookingOut])
def list_bookings(page: int = Query(default=1, ge=1), page_size: int = Query(default=20, ge=1, le=100), db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> list[BookingOut]:
    rows = db.scalars(select(Booking).where(Booking.customer_id == user.id, Booking.deleted_at.is_(None)).order_by(Booking.starts_at.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    return [BookingOut.model_validate(row) for row in rows]


@router.post('/hold', response_model=BookingOut)
@router.post('', response_model=BookingOut)
def create_booking(payload: BookingCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> BookingOut:
    existing = db.scalar(select(Booking).where(Booking.idempotency_key == payload.idempotency_key))
    if existing:
        return BookingOut.model_validate(existing)
    service = db.get(Service, payload.service_id)
    if service is None or service.business_id != payload.business_id or not service.active:
        raise not_found('Service not found')
    staff = db.get(Staff, payload.staff_id) if payload.staff_id else None
    if payload.staff_id and (staff is None or staff.business_id != payload.business_id):
        raise not_found('Specialist not found')
    ends_at = payload.starts_at + timedelta(minutes=service.duration_minutes + service.buffer_minutes)
    status = BookingStatus.held if payload.hold else BookingStatus.pending
    booking = Booking(business_id=payload.business_id, location_id=payload.location_id, customer_id=user.id, staff_id=staff.id if staff else None, status=status, starts_at=payload.starts_at, ends_at=ends_at, hold_expires_at=datetime.now(UTC) + timedelta(minutes=5) if payload.hold else None, party_size=payload.party_size, idempotency_key=payload.idempotency_key)
    booking.items.append(BookingItem(service_id=service.id, staff_id=staff.id if staff else None, service_name=service.name, duration_minutes=service.duration_minutes, unit_price=service.price))
    db.add(booking)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise conflict('That time is no longer available') from exc
    enqueue(
        db,
        aggregate_type='booking',
        aggregate_id=booking.id,
        event_type='booking.created',
        event_key=payload.idempotency_key,
        payload={'booking_id': str(booking.id), 'business_id': str(booking.business_id), 'customer_id': str(booking.customer_id)},
    )
    db.commit()
    db.refresh(booking)
    delete_prefix(f'discovery:availability:{booking.business_id}')
    return BookingOut.model_validate(booking)


@router.get('/availability')
def availability(query: AvailabilityQuery = Depends(), db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict[str, object]:
    service = db.get(Service, query.service_id)
    if service is None:
        raise not_found('Service not found')
    return {'service_id': service.id, 'date_from': query.date_from, 'date_to': query.date_to, 'slots': [], 'message': 'Slot generation is ready for business-hours and staff-schedule data.'}


@router.post('/{booking_id}/confirm', response_model=BookingOut)
def confirm_booking(booking_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> BookingOut:
    booking = get_booking(db, booking_id, user)
    if booking.status != BookingStatus.held or booking.hold_expires_at is None or booking.hold_expires_at <= datetime.now(UTC):
        raise conflict('The booking hold has expired')
    booking.status = BookingStatus.confirmed
    booking.hold_expires_at = None
    db.commit()
    db.refresh(booking)
    return BookingOut.model_validate(booking)


@router.post('/{booking_id}/cancel', response_model=BookingOut)
def cancel_booking(booking_id: UUID, payload: BookingAction, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> BookingOut:
    booking = get_booking(db, booking_id, user)
    if booking.status in {BookingStatus.cancelled, BookingStatus.completed, BookingStatus.no_show}:
        raise conflict('This booking cannot be cancelled')
    booking.status = BookingStatus.cancelled
    booking.cancellation_reason = payload.reason
    PerkEngine(db).reverse_booking_awards(booking, 'Booking cancelled; points reversed')
    WaitlistService(db).offer_next(booking)
    db.commit()
    db.refresh(booking)
    return BookingOut.model_validate(booking)


@router.post('/{booking_id}/complete', response_model=BookingOut)
def complete_booking(booking_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> BookingOut:
    booking = get_booking(db, booking_id, user)
    if booking.status != BookingStatus.confirmed:
        raise conflict('Only confirmed bookings can be completed')
    booking.status = BookingStatus.completed
    amount = sum((item.unit_price * item.quantity for item in booking.items), Decimal('0'))
    PerkEngine(db).award_completed_booking(booking, amount)
    db.commit()
    db.refresh(booking)
    return BookingOut.model_validate(booking)


@router.post('/{booking_id}/no-show', response_model=BookingOut)
def mark_no_show(booking_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> BookingOut:
    booking = get_booking(db, booking_id, user)
    if booking.status not in {BookingStatus.confirmed, BookingStatus.completed}:
        raise conflict('This booking cannot be marked as a no-show')
    booking.status = BookingStatus.no_show
    PerkEngine(db).reverse_booking_awards(booking, 'No-show; points reversed')
    db.commit()
    db.refresh(booking)
    return BookingOut.model_validate(booking)


@router.post('/{booking_id}/reschedule', response_model=BookingOut)
def reschedule_booking(booking_id: UUID, starts_at: datetime, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> BookingOut:
    booking = get_booking(db, booking_id, user)
    duration = booking.ends_at - booking.starts_at
    booking.starts_at = starts_at
    booking.ends_at = starts_at + duration
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise conflict('That time is no longer available') from exc
    db.refresh(booking)
    return BookingOut.model_validate(booking)


@router.post('/{booking_id}/rebook', response_model=BookingOut)
def rebook(booking_id: UUID, starts_at: datetime, idempotency_key: str = Query(min_length=8, max_length=128), db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> BookingOut:
    previous = get_booking(db, booking_id, user)
    item = previous.items[0] if previous.items else None
    if item is None:
        raise bad_request('This booking has no service to rebook')
    return create_booking(
        BookingCreate(
            business_id=previous.business_id,
            location_id=previous.location_id,
            service_id=item.service_id,
            staff_id=item.staff_id,
            starts_at=starts_at,
            party_size=previous.party_size,
            idempotency_key=idempotency_key,
        ),
        db,
        user,
    )
