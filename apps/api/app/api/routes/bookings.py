from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.api.errors import bad_request, conflict, not_found, slot_taken
from app.api.schemas import AvailabilityQuery, BookingAction, BookingCreate, BookingOut
from app.db.models import AuditLog, Booking, BookingItem, BookingStatus, BookingStatusHistory, Business, Location, OutboxEvent, Payment, PaymentStatus, Referral, Service, Staff, StaffService, User
from app.services.availability import availability_for_service
from app.services.booking_lifecycle import cancellation_consequence, refund_for_cancellation, transition_booking
from app.services.perks import PerkEngine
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
    location = db.scalar(select(Location).where(
        Location.id == payload.location_id,
        Location.business_id == payload.business_id,
        Location.deleted_at.is_(None),
    ))
    if location is None:
        raise not_found('Location not found')
    business = db.get(Business, payload.business_id)
    if business is None or business.deleted_at is not None:
        raise not_found('Business not found')
    if payload.starts_at.tzinfo is None:
        raise bad_request('starts_at must include a timezone')
    if payload.hold:
        active_holds = db.scalar(select(func.count()).select_from(Booking).where(
            Booking.customer_id == user.id,
            Booking.status == BookingStatus.held,
            Booking.hold_expires_at > datetime.now(UTC),
            Booking.deleted_at.is_(None),
        ))
        if active_holds is not None and active_holds >= 2:
            raise conflict('You already have two active holds')
    staff_query = select(Staff).join(StaffService, StaffService.staff_id == Staff.id).where(
        StaffService.service_id == service.id,
        Staff.business_id == payload.business_id,
        Staff.active.is_(True),
        Staff.deleted_at.is_(None),
    )
    if payload.staff_id:
        staff_query = staff_query.where(Staff.id == payload.staff_id)
    staff_rows = db.scalars(staff_query.with_for_update()).all()
    if not staff_rows:
        raise not_found('Specialist not found')
    ends_at = payload.starts_at + timedelta(minutes=service.duration_minutes + service.buffer_minutes)
    status = BookingStatus.held if payload.hold else BookingStatus.pending
    available = availability_for_service(
        db, service, payload.starts_at.date(), payload.starts_at.date(),
        staff_id=payload.staff_id, location_id=payload.location_id,
    )
    matching = [slot for slot in available if slot.starts_at == payload.starts_at and slot.ends_at == ends_at]
    if not matching:
        alternatives = [
            {'starts_at': slot.starts_at.isoformat(), 'ends_at': slot.ends_at.isoformat(), 'staff_id': str(slot.staff_id)}
            for slot in available
            if abs((slot.starts_at - payload.starts_at).total_seconds()) <= 3600
        ][:3]
        raise slot_taken({'alternatives': alternatives})
    day_start = payload.starts_at.replace(hour=0, minute=0, second=0, microsecond=0)
    day_end = day_start + timedelta(days=1)
    staff_load = {
        candidate.id: db.scalar(select(func.count()).select_from(Booking).where(
            Booking.staff_id == candidate.id,
            Booking.starts_at < day_end,
            Booking.ends_at > day_start,
            Booking.status.in_([BookingStatus.held, BookingStatus.pending, BookingStatus.confirmed]),
            Booking.deleted_at.is_(None),
        )) or 0
        for candidate in staff_rows
    }
    selected_staff_id = min(
        (slot.staff_id for slot in matching),
        key=lambda candidate_id: (staff_load.get(candidate_id, 0), candidate_id.int),
    )
    booking = Booking(business_id=payload.business_id, location_id=payload.location_id, customer_id=user.id, staff_id=selected_staff_id, status=status, starts_at=payload.starts_at, ends_at=ends_at, hold_expires_at=datetime.now(UTC) + timedelta(minutes=5) if payload.hold else None, party_size=payload.party_size, idempotency_key=payload.idempotency_key)
    booking.items.append(BookingItem(service_id=service.id, staff_id=selected_staff_id, service_name=service.name, duration_minutes=service.duration_minutes, unit_price=service.price))
    db.add(booking)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise slot_taken({'alternatives': []}) from exc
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
    slots = availability_for_service(
        db, service, query.date_from, query.date_to,
        staff_id=query.staff_id, location_id=query.location_id,
    )
    return {
        'service_id': service.id,
        'date_from': query.date_from,
        'date_to': query.date_to,
        'slots': [
            {
                'starts_at': slot.starts_at,
                'ends_at': slot.ends_at,
                'staff_id': slot.staff_id,
                'location_id': slot.location_id,
            }
            for slot in slots
        ],
    }


@router.get('/{booking_id}', response_model=BookingOut)
def get_booking_details(booking_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> BookingOut:
    return BookingOut.model_validate(get_booking(db, booking_id, user))


@router.post('/{booking_id}/confirm', response_model=BookingOut)
def confirm_booking(booking_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> BookingOut:
    booking = get_booking(db, booking_id, user)
    if booking.status != BookingStatus.held or booking.hold_expires_at is None or booking.hold_expires_at <= datetime.now(UTC):
        raise conflict('The booking hold has expired')
    from app.db.models import Payment, PaymentStatus

    payment = db.scalar(select(Payment).where(Payment.booking_id == booking.id, Payment.status == PaymentStatus.succeeded))
    if payment is None:
        raise conflict('Payment must succeed before the booking is confirmed')
    booking.status = BookingStatus.confirmed
    booking.hold_expires_at = None
    db.commit()
    db.refresh(booking)
    return BookingOut.model_validate(booking)


@router.post('/{booking_id}/cancel', response_model=BookingOut)
def cancel_booking(booking_id: UUID, payload: BookingAction, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> BookingOut:
    booking = get_booking(db, booking_id, user)
    existing_event = db.scalar(select(AuditLog).where(
        AuditLog.entity_id == booking.id,
        AuditLog.action == 'booking.cancelled',
        AuditLog.changes['idempotency_key'].as_string() == payload.idempotency_key,
    ))
    if existing_event:
        return BookingOut.model_validate(booking)
    business = db.get(Business, booking.business_id)
    if business is None:
        raise not_found('Business not found')
    payment = db.scalar(select(Payment).where(Payment.booking_id == booking.id, Payment.status.in_([PaymentStatus.succeeded, PaymentStatus.partially_refunded])))
    paid_minor = payment.amount_minor if payment else 0
    consequence = cancellation_consequence(business, booking, datetime.now(UTC), paid_minor)
    previous_status = booking.status
    transition_booking(booking, BookingStatus.cancelled)
    booking.cancellation_reason = payload.reason
    refund_for_cancellation(db, booking, consequence, user.id, payload.idempotency_key)
    booking.status_history.append(BookingStatusHistory(
        from_status=previous_status,
        to_status=BookingStatus.cancelled,
        changed_by_id=user.id,
        reason=payload.reason,
    ))
    db.add(AuditLog(
        actor_id=user.id,
        business_id=booking.business_id,
        action='booking.cancelled',
        entity_type='booking',
        entity_id=booking.id,
        changes={'idempotency_key': payload.idempotency_key, 'refund_minor': consequence.refund_minor},
    ))
    enqueue(
        db,
        aggregate_type='booking',
        aggregate_id=booking.id,
        event_type='booking.cancelled',
        event_key=payload.idempotency_key,
        payload={'booking_id': str(booking.id), 'business_id': str(booking.business_id), 'customer_id': str(booking.customer_id)},
    )
    db.commit()
    db.refresh(booking)
    return BookingOut.model_validate(booking)


@router.get('/{booking_id}/cancel-preview')
def cancel_preview(booking_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict[str, object]:
    booking = db.scalar(select(Booking).where(
        Booking.id == booking_id,
        Booking.customer_id == user.id,
        Booking.deleted_at.is_(None),
    ))
    if booking is None:
        raise not_found('Booking not found')
    business = db.get(Business, booking.business_id)
    if business is None:
        raise not_found('Business not found')
    payment = db.scalar(select(Payment).where(Payment.booking_id == booking.id, Payment.status.in_([PaymentStatus.succeeded, PaymentStatus.partially_refunded])))
    consequence = cancellation_consequence(business, booking, datetime.now(UTC), payment.amount_minor if payment else 0)
    return {
        'booking_id': booking.id,
        'outcome': consequence.outcome,
        'refund_minor': consequence.refund_minor,
        'retained_minor': consequence.retained_minor,
        'message': consequence.message,
    }


@router.post('/{booking_id}/complete', response_model=BookingOut)
def complete_booking(booking_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> BookingOut:
    booking = get_booking(db, booking_id, user)
    if booking.status != BookingStatus.confirmed:
        raise conflict('Only confirmed bookings can be completed')
    booking.status = BookingStatus.completed
    enqueue(
        db,
        aggregate_type='booking',
        aggregate_id=booking.id,
        event_type='booking.completed',
        event_key=f'booking-completed:{booking.id}',
        payload={'booking_id': str(booking.id), 'business_id': str(booking.business_id)},
    )
    payment = db.scalar(select(Payment).where(
        Payment.booking_id == booking.id,
        Payment.status == PaymentStatus.succeeded,
    ))
    referral = db.scalar(select(Referral).where(
        Referral.referred_id == booking.customer_id,
        Referral.business_id == booking.business_id,
        Referral.completed_at.is_(None),
    ))
    if payment is not None and referral is not None:
        referral.completed_at = datetime.now(UTC)
        enqueue(
            db,
            aggregate_type='referral',
            aggregate_id=referral.id,
            event_type='referral.completed',
            event_key=f'referral-completed:{referral.id}',
            payload={'referral_id': str(referral.id), 'booking_id': str(booking.id), 'business_id': str(booking.business_id)},
        )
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
def reschedule_booking(booking_id: UUID, starts_at: datetime, idempotency_key: str = Query(min_length=8, max_length=128), db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> BookingOut:
    booking = get_booking(db, booking_id, user)
    existing_event = db.scalar(select(Booking).join(
        OutboxEvent,
        OutboxEvent.aggregate_id == Booking.id,
    ).where(
        Booking.id == booking.id,
        OutboxEvent.event_type == 'booking.rescheduled',
        OutboxEvent.event_key == idempotency_key,
    ))
    if existing_event:
        return BookingOut.model_validate(booking)
    if starts_at.tzinfo is None:
        raise bad_request('starts_at must include a timezone')
    if booking.status != BookingStatus.confirmed:
        raise conflict('Only confirmed bookings can be rescheduled')
    business = db.get(Business, booking.business_id)
    if business is None:
        raise not_found('Business not found')
    payment = db.scalar(select(Payment).where(Payment.booking_id == booking.id, Payment.status.in_([PaymentStatus.succeeded, PaymentStatus.partially_refunded])))
    policy = cancellation_consequence(business, booking, datetime.now(UTC), payment.amount_minor if payment else 0)
    duration = booking.ends_at - booking.starts_at
    new_ends_at = starts_at + duration
    staff = db.scalar(select(Staff).where(Staff.id == booking.staff_id).with_for_update())
    if staff is None:
        raise conflict('Booking has no assigned specialist')
    conflicting = db.scalar(select(Booking).where(
        Booking.id != booking.id,
        Booking.staff_id == booking.staff_id,
        Booking.status.in_([BookingStatus.held, BookingStatus.pending, BookingStatus.confirmed]),
        Booking.starts_at < new_ends_at,
        Booking.ends_at > starts_at,
        Booking.deleted_at.is_(None),
    ).with_for_update())
    if conflicting:
        raise slot_taken({'alternatives': []})
    previous_status = booking.status
    booking.starts_at = starts_at
    booking.ends_at = new_ends_at
    booking.status_history.append(BookingStatusHistory(
        from_status=previous_status,
        to_status=previous_status,
        changed_by_id=user.id,
        reason=f"Booking rescheduled ({policy.outcome})",
    ))
    enqueue(
        db,
        aggregate_type='booking',
        aggregate_id=booking.id,
        event_type='booking.rescheduled',
        event_key=idempotency_key,
        payload={'booking_id': str(booking.id), 'business_id': str(booking.business_id), 'customer_id': str(booking.customer_id)},
    )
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
