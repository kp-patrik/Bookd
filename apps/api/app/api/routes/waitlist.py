from datetime import date, time
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.api.errors import conflict, not_found
from app.db.models import Business, Location, Service, Staff, User, WaitlistEntry
from app.services.waitlist import WaitlistService

router = APIRouter(prefix='/waitlist', tags=['waitlist'])


class JoinRequest(BaseModel):
    business_id: UUID
    location_id: UUID
    service_id: UUID
    staff_id: UUID | None = None
    preferred_date: date | None = None
    preferred_start: time | None = None
    preferred_end: time | None = None


@router.post('')
def join(payload: JoinRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict[str, object]:
    valid = db.scalar(select(Business.id).join(Location, Location.business_id == Business.id).join(Service, Service.business_id == Business.id).where(
        Business.id == payload.business_id,
        Location.id == payload.location_id,
        Service.id == payload.service_id,
        Business.deleted_at.is_(None),
        Location.deleted_at.is_(None),
        Service.deleted_at.is_(None),
        Service.active.is_(True),
    ))
    if valid is None:
        raise not_found('Business, location or service does not match')
    if payload.staff_id is not None and db.scalar(select(Staff.id).where(
        Staff.id == payload.staff_id,
        Staff.business_id == payload.business_id,
        Staff.active.is_(True),
        Staff.deleted_at.is_(None),
    )) is None:
        raise not_found('Specialist does not belong to this business')
    entry = WaitlistEntry(customer_id=user.id, active=True, **payload.model_dump())
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return {'id': entry.id, 'status': 'active'}


@router.get('')
def list_entries(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> list[dict[str, object]]:
    entries = db.scalars(select(WaitlistEntry).where(WaitlistEntry.customer_id == user.id, WaitlistEntry.active.is_(True))).all()
    return [{
        'id': entry.id,
        'business_id': entry.business_id,
        'location_id': entry.location_id,
        'service_id': entry.service_id,
        'staff_id': entry.offered_staff_id or entry.staff_id,
        'status': entry.status,
        'claim_expires_at': entry.claim_expires_at,
        'offered_starts_at': entry.offered_starts_at,
        'offered_ends_at': entry.offered_ends_at,
    } for entry in entries]


@router.delete('/{entry_id}')
def leave(entry_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict[str, str]:
    entry = db.scalar(select(WaitlistEntry).where(WaitlistEntry.id == entry_id, WaitlistEntry.customer_id == user.id))
    if entry is None:
        raise not_found('Waitlist entry not found')
    entry.active = False
    db.commit()
    return {'status': 'removed'}


@router.post('/{entry_id}/not-interested')
def not_interested(entry_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict[str, str]:
    entry = db.scalar(select(WaitlistEntry).where(
        WaitlistEntry.id == entry_id,
        WaitlistEntry.customer_id == user.id,
        WaitlistEntry.status == 'offered',
    ).with_for_update())
    if entry is None:
        raise not_found('Waitlist offer not found')
    entry.status = 'declined'
    entry.active = False
    entry.claim_expires_at = None
    db.commit()
    return {'status': 'declined'}


@router.post('/{entry_id}/claim')
def claim(entry_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict[str, object]:
    try:
        booking = WaitlistService(db).claim(entry_id, user)
    except ValueError as exc:
        raise not_found(str(exc)) from exc
    except IntegrityError as exc:
        db.rollback()
        raise conflict('This slot has already been claimed') from exc
    db.commit()
    return {'status': 'claimed', 'entry_id': entry_id, 'booking_id': booking.id}
