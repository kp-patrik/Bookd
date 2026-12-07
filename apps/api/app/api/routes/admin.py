import csv
import hashlib
import io
import secrets
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, Header, Query, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import business_ids_for_user, get_db, require_business_role, require_user
from app.api.errors import not_found, service_unavailable, slot_taken, unauthorized
from app.core.security import verify_password
from app.core.config import get_settings
from app.db.models import AuditLog, Booking, BookingStatus, Business, BusinessCategory, CategoryTaxonomy, CustomerProfile, Location, MarketingCampaign, Review, Service, Staff, StaffInvitation, StaffService, StaffSchedule, TimeOff, User, UserRole
from app.services.booking_lifecycle import transition_booking

router = APIRouter(prefix='/business-admin', tags=['business admin'], dependencies=[Depends(require_business_role(UserRole.staff))])


class ServicePayload(BaseModel):
    business_id: UUID
    name: str = Field(min_length=1, max_length=180)
    description: str | None = None
    duration_minutes: int = Field(gt=0, le=1440)
    buffer_minutes: int = Field(ge=0, le=240)
    price: Decimal = Field(ge=0)
    deposit_percent: Decimal = Field(ge=0, le=100)
    staff_ids: list[UUID] = []


class StaffPayload(BaseModel):
    business_id: UUID
    display_name: str = Field(min_length=1, max_length=180)
    role: UserRole = UserRole.staff
    bio: str | None = None
    user_id: UUID | None = None
    email: str | None = None


class SchedulePayload(BaseModel):
    weekday: int = Field(ge=0, le=6)
    starts_at: str
    ends_at: str
    is_closed: bool = False


class InvitationPayload(BaseModel):
    business_id: UUID
    email: str = Field(min_length=3, max_length=320)
    role: UserRole = UserRole.staff


class CategoryPayload(BaseModel):
    category_slug: str = Field(min_length=2, max_length=80)


class ClientProfilePayload(BaseModel):
    tags: list[str] = Field(default_factory=list, max_length=30)
    private_notes: str | None = Field(default=None, max_length=5000)
    blocked: bool = False


def _crm_cipher():
    settings = get_settings()
    if not settings.crm_encryption_key:
        raise service_unavailable('CRM encryption is not configured')
    from cryptography.fernet import Fernet
    return Fernet(settings.crm_encryption_key.encode())


def _owned_business(db: Session, user: User, business_id: UUID, minimum: UserRole = UserRole.staff) -> Business:
    if business_id not in business_ids_for_user(db, user):
        raise not_found('Business not found')
    business = db.scalar(select(Business).where(Business.id == business_id, Business.deleted_at.is_(None)))
    if business is None:
        raise not_found('Business not found')
    return business


@router.put('/businesses/{business_id}/category', response_model=None)
def assign_category(business_id: UUID, payload: CategoryPayload, db: Session = Depends(get_db), user: User = Depends(require_business_role(UserRole.owner))) -> dict[str, str]:
    _owned_business(db, user, business_id)
    category = db.scalar(select(CategoryTaxonomy).where(CategoryTaxonomy.slug == payload.category_slug, CategoryTaxonomy.active.is_(True)))
    if category is None:
        raise not_found('Category not found')
    existing = db.scalar(select(BusinessCategory).where(BusinessCategory.business_id == business_id))
    if existing is None:
        db.add(BusinessCategory(business_id=business_id, category_id=category.id, verified=False))
    else:
        existing.category_id = category.id
    db.commit()
    return {'business_id': str(business_id), 'category': category.slug}


@router.get('/businesses', response_model=None)
def businesses(db: Session = Depends(get_db), user: User = Depends(require_user)) -> list[Business]:
    return db.scalars(select(Business).where(Business.id.in_(business_ids_for_user(db, user)), Business.deleted_at.is_(None))).all()


@router.get('/services', response_model=None)
def services(db: Session = Depends(get_db), user: User = Depends(require_user)) -> list[Service]:
    return db.scalars(select(Service).join(Business).where(Business.id.in_(business_ids_for_user(db, user)), Service.deleted_at.is_(None))).all()


@router.post('/services', response_model=None)
def create_service(payload: ServicePayload, db: Session = Depends(get_db), user: User = Depends(require_business_role(UserRole.manager))) -> Service:
    _owned_business(db, user, payload.business_id)
    service = Service(**payload.model_dump(exclude={'staff_ids'}))
    db.add(service)
    db.flush()
    for staff_id in payload.staff_ids:
        staff = db.scalar(select(Staff).where(Staff.id == staff_id, Staff.business_id == payload.business_id, Staff.deleted_at.is_(None)))
        if staff is None:
            raise not_found('Staff member not found')
        db.add(StaffService(staff_id=staff_id, service_id=service.id))
    db.commit()
    db.refresh(service)
    return service


@router.patch('/services/{service_id}', response_model=None)
def update_service(service_id: UUID, payload: ServicePayload, db: Session = Depends(get_db), user: User = Depends(require_business_role(UserRole.manager))) -> Service:
    service = db.scalar(select(Service).where(Service.id == service_id, Service.business_id.in_(business_ids_for_user(db, user)), Service.deleted_at.is_(None)).with_for_update())
    if service is None or service.business_id != payload.business_id:
        raise not_found('Service not found')
    for key, value in payload.model_dump(exclude={'business_id', 'staff_ids'}).items():
        setattr(service, key, value)
    db.query(StaffService).filter(StaffService.service_id == service.id).delete(synchronize_session=False)
    for staff_id in payload.staff_ids:
        if db.scalar(select(Staff.id).where(Staff.id == staff_id, Staff.business_id == service.business_id, Staff.deleted_at.is_(None))) is None:
            raise not_found('Staff member not found')
        db.add(StaffService(staff_id=staff_id, service_id=service.id))
    db.commit()
    db.refresh(service)
    return service


@router.delete('/services/{service_id}', status_code=204)
def delete_service(service_id: UUID, db: Session = Depends(get_db), user: User = Depends(require_business_role(UserRole.manager))) -> None:
    service = db.scalar(select(Service).where(Service.id == service_id, Service.business_id.in_(business_ids_for_user(db, user)), Service.deleted_at.is_(None)))
    if service is None:
        raise not_found('Service not found')
    service.deleted_at = datetime.now().astimezone()
    db.commit()


@router.get('/staff', response_model=None)
def staff(db: Session = Depends(get_db), user: User = Depends(require_user)) -> list[Staff]:
    return db.scalars(select(Staff).join(Business).where(Business.id.in_(business_ids_for_user(db, user)), Staff.deleted_at.is_(None))).all()


@router.post('/staff', response_model=None)
def create_staff(payload: StaffPayload, db: Session = Depends(get_db), user: User = Depends(require_business_role(UserRole.owner))) -> Staff:
    _owned_business(db, user, payload.business_id)
    user_id = payload.user_id
    if user_id is None:
        if not payload.email:
            raise not_found('An existing user_id or email is required')
        first_name, _, last_name = payload.display_name.partition(' ')
        member = User(email=payload.email.lower(), first_name=first_name, last_name=last_name or first_name, role=UserRole.staff)
        db.add(member)
        db.flush()
        user_id = member.id
    if db.scalar(select(Staff.id).where(Staff.business_id == payload.business_id, Staff.user_id == user_id, Staff.deleted_at.is_(None))):
        raise not_found('Staff member already exists')
    staff = Staff(business_id=payload.business_id, user_id=user_id, display_name=payload.display_name, role=payload.role, bio=payload.bio)
    db.add(staff)
    db.commit()
    db.refresh(staff)
    return staff


@router.patch('/staff/{staff_id}', response_model=None)
def update_staff(staff_id: UUID, payload: StaffPayload, db: Session = Depends(get_db), user: User = Depends(require_business_role(UserRole.owner))) -> Staff:
    staff = db.scalar(select(Staff).where(Staff.id == staff_id, Staff.business_id.in_(business_ids_for_user(db, user)), Staff.deleted_at.is_(None)))
    if staff is None or staff.business_id != payload.business_id:
        raise not_found('Staff member not found')
    staff.display_name, staff.role, staff.bio = payload.display_name, payload.role, payload.bio
    db.commit()
    db.refresh(staff)
    return staff


@router.post('/staff/invitations', response_model=None)
def create_invitation(payload: InvitationPayload, db: Session = Depends(get_db), user: User = Depends(require_business_role(UserRole.owner))) -> dict[str, object]:
    _owned_business(db, user, payload.business_id)
    if payload.role not in {UserRole.manager, UserRole.staff}:
        raise not_found('Only manager and staff invitations are supported')
    raw_token = secrets.token_urlsafe(32)
    invitation = StaffInvitation(
        business_id=payload.business_id,
        email=payload.email.lower(),
        role=payload.role,
        token_hash=hashlib.sha256(raw_token.encode()).hexdigest(),
        expires_at=datetime.now(UTC) + timedelta(hours=48),
    )
    db.add(invitation)
    db.commit()
    return {'id': invitation.id, 'expires_at': invitation.expires_at, 'invite_token': raw_token}


@router.post('/staff/invitations/{token}/accept', response_model=None)
def accept_invitation(token: str, db: Session = Depends(get_db), user: User = Depends(require_user)) -> Staff:
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    invitation = db.scalar(select(StaffInvitation).where(StaffInvitation.token_hash == token_hash).with_for_update())
    if invitation is None or invitation.used_at is not None or invitation.expires_at <= datetime.now(UTC) or user.email != invitation.email:
        raise not_found('Invitation not found or expired')
    existing = db.scalar(select(Staff).where(Staff.business_id == invitation.business_id, Staff.user_id == user.id, Staff.deleted_at.is_(None)))
    staff = existing or Staff(business_id=invitation.business_id, user_id=user.id, display_name=f'{user.first_name} {user.last_name}', role=invitation.role)
    if existing is None:
        db.add(staff)
    invitation.used_at = datetime.now(UTC)
    db.commit()
    db.refresh(staff)
    return staff


@router.put('/staff/{staff_id}/schedule', response_model=None)
def save_schedule(staff_id: UUID, payload: SchedulePayload, db: Session = Depends(get_db), user: User = Depends(require_business_role(UserRole.manager))) -> StaffSchedule:
    staff = db.scalar(select(Staff).where(Staff.id == staff_id, Staff.business_id.in_(business_ids_for_user(db, user)), Staff.deleted_at.is_(None)))
    if staff is None:
        raise not_found('Staff member not found')
    from datetime import time
    schedule = db.scalar(select(StaffSchedule).where(StaffSchedule.staff_id == staff_id, StaffSchedule.weekday == payload.weekday))
    if schedule is None:
        schedule = StaffSchedule(staff_id=staff_id, weekday=payload.weekday, starts_at=time.fromisoformat(payload.starts_at), ends_at=time.fromisoformat(payload.ends_at))
        db.add(schedule)
    else:
        schedule.starts_at, schedule.ends_at = time.fromisoformat(payload.starts_at), time.fromisoformat(payload.ends_at)
    schedule.is_closed = payload.is_closed
    db.commit()
    db.refresh(schedule)
    return schedule


@router.post('/staff/{staff_id}/time-off', response_model=None)
def create_time_off(staff_id: UUID, starts_at: datetime, ends_at: datetime, reason: str | None = None, db: Session = Depends(get_db), user: User = Depends(require_business_role(UserRole.manager))) -> TimeOff:
    staff = db.scalar(select(Staff).where(Staff.id == staff_id, Staff.business_id.in_(business_ids_for_user(db, user)), Staff.deleted_at.is_(None)))
    if staff is None:
        raise not_found('Staff member not found')
    location_id = db.scalar(select(Location.id).where(Location.business_id == staff.business_id, Location.deleted_at.is_(None)).limit(1))
    if location_id is None:
        raise not_found('Business location not found')
    item = TimeOff(staff_id=staff_id, location_id=location_id, starts_at=starts_at, ends_at=ends_at, reason=reason)
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.get('/calendar', response_model=None)
def calendar(
    starts_at: datetime = Query(...),
    ends_at: datetime = Query(...),
    staff_id: UUID | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(require_business_role(UserRole.staff)),
) -> dict[str, object]:
    business_ids = business_ids_for_user(db, user)
    rows = db.scalars(select(Booking).where(
        Booking.business_id.in_(business_ids),
        Booking.starts_at < ends_at,
        Booking.ends_at > starts_at,
        Booking.deleted_at.is_(None),
        Booking.status.not_in([BookingStatus.expired]),
        *( [Booking.staff_id == staff_id] if staff_id else [] ),
    ).order_by(Booking.starts_at)).all()
    return {'items': [{
        'id': row.id,
        'business_id': row.business_id,
        'location_id': row.location_id,
        'staff_id': row.staff_id,
        'customer_id': row.customer_id,
        'status': row.status.value,
        'starts_at': row.starts_at,
        'ends_at': row.ends_at,
        'service': row.items[0].service_name if row.items else 'Appointment',
    } for row in rows]}


@router.post('/calendar/block', response_model=None)
def block_time(
    starts_at: datetime,
    ends_at: datetime,
    staff_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(require_business_role(UserRole.manager)),
) -> dict[str, object]:
    staff = db.scalar(select(Staff).where(Staff.id == staff_id, Staff.business_id.in_(business_ids_for_user(db, user)), Staff.active.is_(True)))
    if staff is None:
        raise not_found('Staff member not found')
    location_id = db.scalar(select(Location.id).where(Location.business_id == staff.business_id).limit(1))
    if location_id is None:
        raise not_found('Business location not found')
    block = Booking(
        business_id=staff.business_id,
        location_id=location_id,
        customer_id=user.id,
        staff_id=staff_id,
        status=BookingStatus.confirmed,
        starts_at=starts_at,
        ends_at=ends_at,
        idempotency_key=f'block:{uuid4()}',
        metadata_json={'blocked_time': True},
    )
    db.add(block)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise slot_taken() from exc
    return {'id': block.id, 'status': 'blocked'}


@router.post('/calendar/{booking_id}/status', response_model=None)
def update_booking_status(
    booking_id: UUID,
    status: BookingStatus,
    db: Session = Depends(get_db),
    user: User = Depends(require_business_role(UserRole.staff)),
) -> dict[str, object]:
    booking = db.scalar(select(Booking).where(
        Booking.id == booking_id,
        Booking.business_id.in_(business_ids_for_user(db, user)),
        Booking.deleted_at.is_(None),
    ).with_for_update())
    if booking is None:
        raise not_found('Booking not found')
    transition_booking(booking, status)
    db.add(AuditLog(actor_id=user.id, business_id=booking.business_id, action=f'booking.{status.value}', entity_type='booking', entity_id=booking.id, changes={}))
    db.commit()
    return {'id': booking.id, 'status': booking.status.value}


@router.post('/calendar/{booking_id}/reschedule', response_model=None)
def reschedule_booking(
    booking_id: UUID,
    starts_at: datetime,
    ends_at: datetime,
    db: Session = Depends(get_db),
    user: User = Depends(require_business_role(UserRole.staff)),
) -> dict[str, object]:
    booking = db.scalar(select(Booking).where(Booking.id == booking_id, Booking.business_id.in_(business_ids_for_user(db, user)), Booking.deleted_at.is_(None)).with_for_update())
    if booking is None:
        raise not_found('Booking not found')
    conflict_row = db.scalar(select(Booking).where(
        Booking.id != booking.id,
        Booking.staff_id == booking.staff_id,
        Booking.status.in_([BookingStatus.held, BookingStatus.pending, BookingStatus.confirmed]),
        Booking.starts_at < ends_at,
        Booking.ends_at > starts_at,
        Booking.deleted_at.is_(None),
    ).with_for_update())
    if conflict_row:
        raise slot_taken({'booking_id': str(conflict_row.id)})
    booking.starts_at, booking.ends_at = starts_at, ends_at
    db.add(AuditLog(actor_id=user.id, business_id=booking.business_id, action='booking.rescheduled_by_dashboard', entity_type='booking', entity_id=booking.id, changes={'starts_at': starts_at.isoformat(), 'ends_at': ends_at.isoformat()}))
    db.commit()
    return {'id': booking.id, 'starts_at': booking.starts_at, 'ends_at': booking.ends_at, 'status': booking.status.value}


@router.get('/events')
def events(user: User = Depends(require_business_role(UserRole.staff))) -> dict[str, str]:
    return {'status': 'connected'}


@router.get('/clients')
def clients(q: str = '', page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db), user: User = Depends(require_business_role(UserRole.manager))) -> dict[str, object]:
    business_ids = business_ids_for_user(db, user)
    client_ids = select(Booking.customer_id).where(Booking.business_id.in_(business_ids)).distinct()
    query = select(User).where(User.id.in_(client_ids), User.deleted_at.is_(None))
    if q.strip():
        pattern = f'%{q.strip()}%'
        query = query.where((User.first_name.ilike(pattern)) | (User.last_name.ilike(pattern)) | (User.email.ilike(pattern)))
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(query.order_by(User.last_name, User.first_name).offset((page - 1) * page_size).limit(page_size)).all()
    return {'items': [{'id': row.id, 'name': f'{row.first_name} {row.last_name}', 'email': row.email} for row in rows], 'page': page, 'page_size': page_size, 'total': total}


@router.get('/clients/{customer_id}', response_model=None)
def client_detail(customer_id: UUID, business_id: UUID, db: Session = Depends(get_db), user: User = Depends(require_business_role(UserRole.manager))) -> dict[str, object]:
    business_ids = business_ids_for_user(db, user)
    if business_id not in business_ids:
        raise not_found('Client not found')
    customer = db.get(User, customer_id)
    if customer is None or db.scalar(select(Booking.id).where(Booking.customer_id == customer_id, Booking.business_id == business_id)) is None:
        raise not_found('Client not found')
    profile = db.scalar(select(CustomerProfile).where(CustomerProfile.business_id == business_id, CustomerProfile.customer_id == customer_id))
    history = db.scalars(select(Booking).where(Booking.business_id == business_id, Booking.customer_id == customer_id).order_by(Booking.starts_at.desc()).limit(100)).all()
    notes = _crm_cipher().decrypt(profile.encrypted_private_notes.encode()).decode() if profile and profile.encrypted_private_notes else None
    return {'id': customer.id, 'name': f'{customer.first_name} {customer.last_name}', 'email': customer.email, 'tags': profile.tags if profile else [], 'private_notes': notes, 'blocked': profile.blocked if profile else False, 'history': [{'id': item.id, 'status': item.status.value, 'starts_at': item.starts_at, 'ends_at': item.ends_at} for item in history]}


@router.put('/clients/{customer_id}', response_model=None)
def update_client(customer_id: UUID, business_id: UUID, payload: ClientProfilePayload, db: Session = Depends(get_db), user: User = Depends(require_business_role(UserRole.manager))) -> dict[str, object]:
    _owned_business(db, user, business_id)
    if db.scalar(select(Booking.id).where(Booking.customer_id == customer_id, Booking.business_id == business_id)) is None:
        raise not_found('Client not found')
    profile = db.scalar(select(CustomerProfile).where(CustomerProfile.business_id == business_id, CustomerProfile.customer_id == customer_id))
    if profile is None:
        profile = CustomerProfile(business_id=business_id, customer_id=customer_id)
        db.add(profile)
    profile.tags = sorted(set(tag.strip() for tag in payload.tags if tag.strip()))
    profile.blocked = payload.blocked
    profile.encrypted_private_notes = _crm_cipher().encrypt(payload.private_notes.encode()).decode() if payload.private_notes else None
    db.commit()
    return {'status': 'updated', 'blocked': profile.blocked, 'tags': profile.tags}


@router.get('/clients/export')
def export_clients(x_step_up_password: str | None = Header(default=None), db: Session = Depends(get_db), user: User = Depends(require_business_role(UserRole.manager))) -> StreamingResponse:
    if not x_step_up_password or not user.password_hash or not verify_password(x_step_up_password, user.password_hash):
        raise unauthorized('Step-up authentication is required')
    client_rows = clients(db=db, user=user)['items']
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['id', 'name', 'email'])
    for row in client_rows:
        safe = lambda value: f"'{value}" if isinstance(value, str) and value[:1] in ('=', '+', '-', '@') else value
        writer.writerow([safe(str(row['id'])), safe(row['name']), safe(row['email'] or '')])
    return StreamingResponse(iter([output.getvalue()]), media_type='text/csv', headers={'Content-Disposition': 'attachment; filename=clients.csv'})


@router.post('/clients/import', response_model=None)
async def import_clients(
    business_id: UUID,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(require_business_role(UserRole.manager)),
) -> dict[str, object]:
    _owned_business(db, user, business_id)
    if file.content_type not in {'text/csv', 'application/csv', 'text/plain'}:
        raise not_found('A CSV file is required')
    raw = await file.read()
    if len(raw) > 5 * 1024 * 1024:
        raise not_found('CSV file is too large')
    try:
        records = list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))))
    except UnicodeDecodeError as exc:
        raise not_found('CSV must be UTF-8 encoded') from exc
    required = {'email', 'first_name', 'last_name'}
    if not records or not required.issubset(records[0]):
        raise not_found('CSV requires email, first_name and last_name columns')
    imported = 0
    skipped = 0
    seen: set[str] = set()
    for record in records:
        email = (record.get('email') or '').strip().lower()
        if not email or email in seen:
            skipped += 1
            continue
        seen.add(email)
        existing = db.scalar(select(User).where(User.email == email))
        customer = existing or User(email=email, first_name=(record.get('first_name') or '').strip()[:100], last_name=(record.get('last_name') or '').strip()[:100])
        if not customer.first_name or not customer.last_name:
            skipped += 1
            continue
        if existing is None:
            db.add(customer)
            db.flush()
        if db.scalar(select(Booking.id).where(Booking.business_id == business_id, Booking.customer_id == customer.id)) is None:
            db.add(CustomerProfile(business_id=business_id, customer_id=customer.id, tags=[]))
        imported += 1
    db.commit()
    return {'imported': imported, 'skipped': skipped}


@router.get('/reviews', response_model=None)
def reviews(db: Session = Depends(get_db), user: User = Depends(require_business_role(UserRole.manager))) -> dict[str, object]:
    rows = db.scalars(select(Review).where(Review.business_id.in_(business_ids_for_user(db, user)), Review.deleted_at.is_(None)).order_by(Review.created_at.desc()).limit(100)).all()
    return {'items': [{'id': row.id, 'rating': row.rating, 'body': row.body or '', 'reply': row.reply or '', 'created_at': row.created_at} for row in rows]}


@router.get('/analytics')
def analytics(starts_at: datetime | None = None, ends_at: datetime | None = None, db: Session = Depends(get_db), user: User = Depends(require_business_role(UserRole.manager))) -> dict[str, object]:
    business_ids = business_ids_for_user(db, user)
    query = select(Booking).where(Booking.business_id.in_(business_ids), Booking.deleted_at.is_(None))
    if starts_at:
        query = query.where(Booking.starts_at >= starts_at)
    if ends_at:
        query = query.where(Booking.starts_at < ends_at)
    rows = db.scalars(query).all()
    completed = [row for row in rows if row.status == BookingStatus.completed]
    service_totals: dict[str, float] = {}
    for row in completed:
        for item in row.items:
            service_totals[item.service_name] = service_totals.get(item.service_name, 0) + float(item.unit_price * item.quantity)
    top_services = [{'name': name, 'revenue': revenue} for name, revenue in sorted(service_totals.items(), key=lambda entry: entry[1], reverse=True)[:5]]
    return {'revenue': sum(service_totals.values()), 'bookings': len(rows), 'occupancy': len(completed), 'no_show_rate': round(sum(row.status == BookingStatus.no_show for row in rows) / len(rows) * 100, 2) if rows else 0, 'top_services': top_services}


@router.get('/campaigns', response_model=None)
def campaigns(db: Session = Depends(get_db), user: User = Depends(require_business_role(UserRole.manager))) -> list[MarketingCampaign]:
    return db.scalars(select(MarketingCampaign).where(MarketingCampaign.business_id.in_(business_ids_for_user(db, user)), MarketingCampaign.deleted_at.is_(None)).order_by(MarketingCampaign.created_at.desc())).all()


class CampaignPayload(BaseModel):
    business_id: UUID
    name: str = Field(min_length=2, max_length=180)
    audience: dict[str, object] = Field(default_factory=dict)
    channel: str = Field(pattern='^(email|sms|push)$')


@router.post('/campaigns', response_model=None)
def create_campaign(payload: CampaignPayload, db: Session = Depends(get_db), user: User = Depends(require_business_role(UserRole.manager))) -> MarketingCampaign:
    _owned_business(db, user, payload.business_id)
    if payload.audience.get('type') == 'win_back':
        raise not_found('Win-back campaigns are unavailable until notification delivery is enabled')
    campaign = MarketingCampaign(**payload.model_dump())
    db.add(campaign)
    db.commit()
    db.refresh(campaign)
    return campaign


@router.patch('/campaigns/{campaign_id}', response_model=None)
def update_campaign(campaign_id: UUID, payload: CampaignPayload, db: Session = Depends(get_db), user: User = Depends(require_business_role(UserRole.manager))) -> MarketingCampaign:
    campaign = db.scalar(select(MarketingCampaign).where(MarketingCampaign.id == campaign_id, MarketingCampaign.business_id.in_(business_ids_for_user(db, user)), MarketingCampaign.deleted_at.is_(None)))
    if campaign is None or campaign.business_id != payload.business_id:
        raise not_found('Campaign not found')
    if payload.audience.get('type') == 'win_back':
        raise not_found('Win-back campaigns are unavailable until notification delivery is enabled')
    campaign.name, campaign.audience, campaign.channel = payload.name, payload.audience, payload.channel
    db.commit()
    db.refresh(campaign)
    return campaign
