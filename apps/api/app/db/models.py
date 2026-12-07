from __future__ import annotations

import enum
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    Time,
    UniqueConstraint,
    func,
    literal_column,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID, ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.session import Base


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class SoftDeleteMixin:
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class UUIDMixin:
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)


class UserRole(str, enum.Enum):
    customer = 'customer'
    owner = 'owner'
    manager = 'manager'
    staff = 'staff'


class BookingStatus(str, enum.Enum):
    held = 'held'
    pending = 'pending'
    confirmed = 'confirmed'
    completed = 'completed'
    cancelled = 'cancelled'
    no_show = 'no_show'
    expired = 'expired'


class PaymentStatus(str, enum.Enum):
    requires_payment = 'requires_payment'
    succeeded = 'succeeded'
    failed = 'failed'
    refunded = 'refunded'
    partially_refunded = 'partially_refunded'


class MembershipStatus(str, enum.Enum):
    trialing = 'trialing'
    active = 'active'
    paused = 'paused'
    cancelled = 'cancelled'
    expired = 'expired'


class BaseModel(UUIDMixin, TimestampMixin, Base):
    __abstract__ = True


class User(BaseModel, SoftDeleteMixin):
    __tablename__ = 'users'

    email: Mapped[str | None] = mapped_column(String(320), unique=True)
    phone: Mapped[str | None] = mapped_column(String(32), unique=True)
    password_hash: Mapped[str | None] = mapped_column(String(256))
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    role: Mapped[UserRole] = mapped_column(Enum(UserRole, name='user_role'), default=UserRole.customer, nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default='UTC', nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    deletion_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    anonymized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    identities: Mapped[list[AuthIdentity]] = relationship(back_populates='user', cascade='all, delete-orphan')
    devices: Mapped[list[Device]] = relationship(back_populates='user', cascade='all, delete-orphan')


class CustomerProfile(BaseModel):
    __tablename__ = 'customer_profiles'
    __table_args__ = (UniqueConstraint('business_id', 'customer_id', name='uq_customer_profile_business_customer'),)

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('businesses.id', ondelete='CASCADE'), nullable=False)
    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    tags: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    encrypted_private_notes: Mapped[str | None] = mapped_column(Text)
    blocked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class AuthIdentity(BaseModel):
    __tablename__ = 'auth_identities'
    __table_args__ = (UniqueConstraint('provider', 'provider_subject', name='uq_auth_provider_subject'),)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    provider_subject: Mapped[str] = mapped_column(String(255), nullable=False)
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    user: Mapped[User] = relationship(back_populates='identities')


class Device(BaseModel):
    __tablename__ = 'devices'
    __table_args__ = (UniqueConstraint('provider', 'push_token', name='uq_device_provider_token'),)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    push_token: Mapped[str] = mapped_column(String(512), nullable=False)
    platform: Mapped[str] = mapped_column(String(32), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    user: Mapped[User] = relationship(back_populates='devices')


class Session(BaseModel):
    __tablename__ = 'sessions'
    __table_args__ = (
        Index('ix_sessions_user_active', 'user_id', 'revoked_at', 'expires_at'),
        Index('ix_sessions_family', 'family_id'),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    device_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('devices.id', ondelete='SET NULL'))
    family_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    user: Mapped[User] = relationship()


class OTPChallenge(BaseModel):
    __tablename__ = 'otp_challenges'
    __table_args__ = (Index('ix_otp_challenges_phone_active', 'phone', 'expires_at'),)

    phone: Mapped[str] = mapped_column(String(32), nullable=False)
    code_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Business(BaseModel, SoftDeleteMixin):
    __tablename__ = 'businesses'

    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id'), nullable=False)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    slug: Mapped[str] = mapped_column(String(180), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    email: Mapped[str | None] = mapped_column(String(320))
    phone: Mapped[str | None] = mapped_column(String(32))
    website_url: Mapped[str | None] = mapped_column(String(500))
    timezone: Mapped[str] = mapped_column(String(64), default='UTC', nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default='EUR', nullable=False)
    free_cancellation_hours: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    deposit_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal('0'), nullable=False)
    is_published: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    owner: Mapped[User] = relationship()
    locations: Mapped[list[Location]] = relationship(back_populates='business', cascade='all, delete-orphan')
    services: Mapped[list[Service]] = relationship(back_populates='business', cascade='all, delete-orphan')
    staff: Mapped[list[Staff]] = relationship(back_populates='business', cascade='all, delete-orphan')


class Location(BaseModel, SoftDeleteMixin):
    __tablename__ = 'locations'

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('businesses.id', ondelete='CASCADE'), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    address_line1: Mapped[str] = mapped_column(String(200), nullable=False)
    address_line2: Mapped[str | None] = mapped_column(String(200))
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    postal_code: Mapped[str] = mapped_column(String(20), nullable=False)
    country_code: Mapped[str] = mapped_column(String(2), nullable=False)
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    business: Mapped[Business] = relationship(back_populates='locations')
    hours: Mapped[list[BusinessHours]] = relationship(back_populates='location', cascade='all, delete-orphan')
    time_off: Mapped[list[TimeOff]] = relationship(back_populates='location', cascade='all, delete-orphan')


class BusinessHours(BaseModel):
    __tablename__ = 'business_hours'
    __table_args__ = (UniqueConstraint('location_id', 'weekday', name='uq_location_weekday_hours'),)

    location_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('locations.id', ondelete='CASCADE'), nullable=False)
    weekday: Mapped[int] = mapped_column(Integer, nullable=False)
    opens_at: Mapped[Time] = mapped_column(Time, nullable=False)
    closes_at: Mapped[Time] = mapped_column(Time, nullable=False)
    breaks: Mapped[list[dict[str, str]]] = mapped_column(JSONB, default=list, nullable=False)
    is_closed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    location: Mapped[Location] = relationship(back_populates='hours')


class TimeOff(BaseModel):
    __tablename__ = 'time_off'

    location_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('locations.id', ondelete='CASCADE'), nullable=False)
    staff_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('staff.id', ondelete='CASCADE'))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reason: Mapped[str | None] = mapped_column(String(255))
    location: Mapped[Location] = relationship(back_populates='time_off')


class ServiceCategory(BaseModel, SoftDeleteMixin):
    __tablename__ = 'service_categories'

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('businesses.id', ondelete='CASCADE'), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    services: Mapped[list[Service]] = relationship(back_populates='category')


class CategoryTaxonomy(BaseModel):
    __tablename__ = 'category_taxonomy'

    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    label_ro: Mapped[str] = mapped_column(String(180), nullable=False)
    label_en: Mapped[str] = mapped_column(String(180), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class BusinessCategory(BaseModel):
    __tablename__ = 'business_categories'
    __table_args__ = (UniqueConstraint('business_id', 'category_id', name='uq_business_category'),)

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('businesses.id', ondelete='CASCADE'), nullable=False)
    category_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('category_taxonomy.id', ondelete='CASCADE'), nullable=False)
    verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class Service(BaseModel, SoftDeleteMixin):
    __tablename__ = 'services'
    __table_args__ = (CheckConstraint('duration_minutes > 0', name='ck_service_duration_positive'), CheckConstraint('price >= 0', name='ck_service_price_nonnegative'))

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('businesses.id', ondelete='CASCADE'), nullable=False)
    category_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('service_categories.id', ondelete='SET NULL'))
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    buffer_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    deposit_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal('0'), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    business: Mapped[Business] = relationship(back_populates='services')
    category: Mapped[ServiceCategory | None] = relationship(back_populates='services')


class Staff(BaseModel, SoftDeleteMixin):
    __tablename__ = 'staff'
    __table_args__ = (UniqueConstraint('business_id', 'user_id', name='uq_business_staff_user'),)

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('businesses.id', ondelete='CASCADE'), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id'), nullable=False)
    display_name: Mapped[str] = mapped_column(String(180), nullable=False)
    role: Mapped[UserRole] = mapped_column(Enum(UserRole, name='staff_role'), default=UserRole.staff, nullable=False)
    bio: Mapped[str | None] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    business: Mapped[Business] = relationship(back_populates='staff')
    user: Mapped[User] = relationship()
    services: Mapped[list[StaffService]] = relationship(back_populates='staff', cascade='all, delete-orphan')
    schedules: Mapped[list[StaffSchedule]] = relationship(back_populates='staff', cascade='all, delete-orphan')


class StaffInvitation(BaseModel):
    __tablename__ = 'staff_invitations'
    __table_args__ = (UniqueConstraint('token_hash', name='uq_staff_invitation_token'),)

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('businesses.id', ondelete='CASCADE'), nullable=False)
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    role: Mapped[UserRole] = mapped_column(Enum(UserRole, name='staff_invitation_role'), default=UserRole.staff, nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class StaffService(BaseModel):
    __tablename__ = 'staff_services'
    __table_args__ = (UniqueConstraint('staff_id', 'service_id', name='uq_staff_service'),)

    staff_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('staff.id', ondelete='CASCADE'), nullable=False)
    service_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('services.id', ondelete='CASCADE'), nullable=False)
    staff: Mapped[Staff] = relationship(back_populates='services')


class StaffSchedule(BaseModel):
    __tablename__ = 'staff_schedules'
    __table_args__ = (UniqueConstraint('staff_id', 'weekday', name='uq_staff_weekday_schedule'),)

    staff_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('staff.id', ondelete='CASCADE'), nullable=False)
    weekday: Mapped[int] = mapped_column(Integer, nullable=False)
    starts_at: Mapped[Time] = mapped_column(Time, nullable=False)
    ends_at: Mapped[Time] = mapped_column(Time, nullable=False)
    is_closed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    staff: Mapped[Staff] = relationship(back_populates='schedules')


class Booking(BaseModel, SoftDeleteMixin):
    __tablename__ = 'bookings'
    __table_args__ = (
        CheckConstraint('ends_at > starts_at', name='ck_booking_time_order'),
        CheckConstraint("status <> 'held' OR hold_expires_at IS NOT NULL", name='ck_held_booking_expiry'),
        ExcludeConstraint(
            ('staff_id', '='),
            (literal_column("tstzrange(starts_at, ends_at, '[)')"), '&&'),
            name='excl_staff_booking_overlap',
            where=text("status IN ('held', 'pending', 'confirmed')"),
        ),
    )

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('businesses.id'), nullable=False)
    location_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('locations.id'), nullable=False)
    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id'), nullable=False)
    staff_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('staff.id'), nullable=True)
    status: Mapped[BookingStatus] = mapped_column(Enum(BookingStatus, name='booking_status'), default=BookingStatus.pending, nullable=False)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    hold_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    party_size: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    cancellation_reason: Mapped[str | None] = mapped_column(String(500))
    notes: Mapped[str | None] = mapped_column(Text)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    items: Mapped[list[BookingItem]] = relationship(back_populates='booking', cascade='all, delete-orphan')
    status_history: Mapped[list[BookingStatusHistory]] = relationship(back_populates='booking', cascade='all, delete-orphan')


class BookingItem(BaseModel):
    __tablename__ = 'booking_items'

    booking_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('bookings.id', ondelete='CASCADE'), nullable=False)
    service_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('services.id'), nullable=False)
    staff_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('staff.id'))
    service_name: Mapped[str] = mapped_column(String(180), nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    booking: Mapped[Booking] = relationship(back_populates='items')


class BookingStatusHistory(BaseModel):
    __tablename__ = 'booking_status_history'

    booking_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('bookings.id', ondelete='CASCADE'), nullable=False)
    from_status: Mapped[BookingStatus | None] = mapped_column(Enum(BookingStatus, name='booking_history_from_status'))
    to_status: Mapped[BookingStatus] = mapped_column(Enum(BookingStatus, name='booking_history_to_status'), nullable=False)
    changed_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('users.id'))
    reason: Mapped[str | None] = mapped_column(String(500))
    booking: Mapped[Booking] = relationship(back_populates='status_history')


class WaitlistEntry(BaseModel, SoftDeleteMixin):
    __tablename__ = 'waitlist_entries'

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('businesses.id'), nullable=False)
    location_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('locations.id'), nullable=False)
    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id'), nullable=False)
    service_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('services.id'), nullable=False)
    staff_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('staff.id'))
    preferred_date: Mapped[Date | None] = mapped_column(Date)
    preferred_start: Mapped[Time | None] = mapped_column(Time)
    preferred_end: Mapped[Time | None] = mapped_column(Time)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    claim_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    offered_starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    offered_ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(32), default='waiting', nullable=False)
    offered_booking_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('bookings.id', ondelete='SET NULL'))
    offered_staff_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('staff.id', ondelete='SET NULL'))


class Payment(BaseModel):
    __tablename__ = 'payments'

    booking_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('bookings.id'), nullable=False)
    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id'), nullable=False)
    provider: Mapped[str] = mapped_column(String(32), default='stripe', nullable=False)
    provider_payment_id: Mapped[str | None] = mapped_column(String(255), unique=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    amount_minor: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    status: Mapped[PaymentStatus] = mapped_column(Enum(PaymentStatus, name='payment_status'), default=PaymentStatus.requires_payment, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)


class Deposit(BaseModel):
    __tablename__ = 'deposits'

    booking_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('bookings.id'), nullable=False)
    payment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('payments.id'), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    captured: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    refundable_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Refund(BaseModel):
    __tablename__ = 'refunds'

    payment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('payments.id'), nullable=False)
    provider_refund_id: Mapped[str | None] = mapped_column(String(255), unique=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    amount_minor: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    reason: Mapped[str | None] = mapped_column(String(255))


class WebhookEvent(BaseModel):
    __tablename__ = 'webhook_events'

    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    event_id: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    event_type: Mapped[str] = mapped_column(String(120), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class MembershipPlan(BaseModel, SoftDeleteMixin):
    __tablename__ = 'membership_plans'

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('businesses.id', ondelete='CASCADE'), nullable=False)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    interval_months: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    benefits: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Membership(BaseModel):
    __tablename__ = 'memberships'

    plan_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('membership_plans.id'), nullable=False)
    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id'), nullable=False)
    status: Mapped[MembershipStatus] = mapped_column(Enum(MembershipStatus, name='membership_status'), default=MembershipStatus.active, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    current_period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    paused_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Tier(BaseModel):
    __tablename__ = 'tiers'
    __table_args__ = (UniqueConstraint('business_id', 'name', name='uq_business_tier_name'),)

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('businesses.id', ondelete='CASCADE'), nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    minimum_points: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    benefits: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)


class PerkRule(BaseModel, SoftDeleteMixin):
    __tablename__ = 'perk_rules'

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('businesses.id', ondelete='CASCADE'), nullable=False)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    points: Mapped[int] = mapped_column(Integer, nullable=False)
    conditions: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    daily_customer_limit: Mapped[int | None] = mapped_column(Integer)
    daily_business_limit: Mapped[int | None] = mapped_column(Integer)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class MarketingCampaign(BaseModel, SoftDeleteMixin):
    __tablename__ = 'marketing_campaigns'

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('businesses.id', ondelete='CASCADE'), nullable=False)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    audience: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    channel: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default='draft', nullable=False)
    sent_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    open_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class PerkLedger(BaseModel):
    __tablename__ = 'perk_ledger'

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('businesses.id'), nullable=False)
    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id'), nullable=False)
    rule_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('perk_rules.id'))
    points: Mapped[int] = mapped_column(Integer, nullable=False)
    balance_after: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(String(255), nullable=False)
    reference_type: Mapped[str | None] = mapped_column(String(64))
    reference_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    award_key: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CustomerPointsBalance(BaseModel):
    __tablename__ = 'customer_points_balances'
    __table_args__ = (UniqueConstraint('customer_id', name='uq_customer_points_balance'),)

    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    points: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class CustomerTier(BaseModel):
    __tablename__ = 'customer_tiers'
    __table_args__ = (UniqueConstraint('customer_id', 'business_id', name='uq_customer_business_tier'),)

    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('businesses.id', ondelete='CASCADE'), nullable=False)
    tier_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('tiers.id', ondelete='SET NULL'))
    points: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class Reward(BaseModel, SoftDeleteMixin):
    __tablename__ = 'rewards'

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('businesses.id'), nullable=False)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    points_cost: Mapped[int] = mapped_column(Integer, nullable=False)
    value: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class RewardRedemption(BaseModel):
    __tablename__ = 'reward_redemptions'

    reward_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('rewards.id'), nullable=False)
    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id'), nullable=False)
    points_spent: Mapped[int] = mapped_column(Integer, nullable=False)
    redeemed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)


class Referral(BaseModel):
    __tablename__ = 'referrals'
    __table_args__ = (UniqueConstraint('referrer_id', 'referred_id', name='uq_referral_pair'),)

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('businesses.id'), nullable=False)
    referrer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id'), nullable=False)
    referred_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id'), nullable=False)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ReferralInvite(BaseModel):
    __tablename__ = 'referral_invites'
    __table_args__ = (UniqueConstraint('owner_id', name='uq_referral_invite_owner'),)

    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)


class Review(BaseModel, SoftDeleteMixin):
    __tablename__ = 'reviews'
    __table_args__ = (UniqueConstraint('booking_id', 'customer_id', name='uq_review_booking_customer'), CheckConstraint('rating BETWEEN 1 AND 5', name='ck_review_rating_range'))

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('businesses.id'), nullable=False)
    booking_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('bookings.id'), nullable=False)
    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id'), nullable=False)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    body: Mapped[str | None] = mapped_column(Text)
    reply: Mapped[str | None] = mapped_column(Text)
    replied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    flagged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class WeeklyHighlight(BaseModel):
    __tablename__ = 'weekly_highlights'
    __table_args__ = (
        UniqueConstraint('category_id', 'city', 'week_start', 'entity_type', 'entity_id', name='uq_weekly_highlight_entity'),
        Index('ix_weekly_highlights_lookup', 'category_id', 'city', 'week_start', 'rank'),
    )

    category_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('category_taxonomy.id', ondelete='CASCADE'), nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    week_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(20), nullable=False)
    entity_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    score: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    rank: Mapped[int] = mapped_column(Integer, nullable=False)
    badge: Mapped[str] = mapped_column(String(32), default='winner', nullable=False)
    score_breakdown: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)


class HallOfFame(BaseModel):
    __tablename__ = 'hall_of_fame'
    __table_args__ = (
        UniqueConstraint('category_id', 'city', 'entity_type', 'entity_id', name='uq_hall_of_fame_entity'),
    )

    category_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('category_taxonomy.id', ondelete='CASCADE'), nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(20), nullable=False)
    entity_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    wins: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_week_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    best_score: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)


class ReviewPhoto(BaseModel):
    __tablename__ = 'review_photos'

    review_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('reviews.id', ondelete='CASCADE'), nullable=False)
    url: Mapped[str] = mapped_column(String(1000), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class Favorite(BaseModel):
    __tablename__ = 'favorites'
    __table_args__ = (UniqueConstraint('customer_id', 'business_id', name='uq_favorite_customer_business'),)

    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('businesses.id', ondelete='CASCADE'), nullable=False)


class Notification(BaseModel):
    __tablename__ = 'notifications'

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    notification_type: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    data: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    delivery_key: Mapped[str | None] = mapped_column(String(255), unique=True)


class NotificationPreference(BaseModel):
    __tablename__ = 'notification_preferences'
    __table_args__ = (UniqueConstraint('user_id', 'notification_type', name='uq_notification_preference_type'),)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    notification_type: Mapped[str] = mapped_column(String(64), nullable=False)
    push_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    email_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sms_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    quiet_hours_start: Mapped[Time | None] = mapped_column(Time)
    quiet_hours_end: Mapped[Time | None] = mapped_column(Time)


class PushDevice(BaseModel):
    __tablename__ = 'push_devices'
    __table_args__ = (UniqueConstraint('expo_token', name='uq_push_device_token'),)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    expo_token: Mapped[str] = mapped_column(String(255), nullable=False)
    platform: Mapped[str] = mapped_column(String(20), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class NotificationDelivery(BaseModel):
    __tablename__ = 'notification_deliveries'
    __table_args__ = (UniqueConstraint('notification_id', 'channel', 'device_id', name='uq_notification_delivery_target'),)

    notification_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('notifications.id', ondelete='CASCADE'), nullable=False)
    device_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('push_devices.id', ondelete='SET NULL'))
    channel: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default='pending', nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    provider_id: Mapped[str | None] = mapped_column(String(255))
    last_error: Mapped[str | None] = mapped_column(Text)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AuditLog(BaseModel):
    __tablename__ = 'audit_log'

    actor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('users.id'))
    business_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('businesses.id'))
    action: Mapped[str] = mapped_column(String(120), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    changes: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    ip_address: Mapped[str | None] = mapped_column(String(64))


class OutboxEvent(BaseModel):
    __tablename__ = 'outbox_events'
    __table_args__ = (
        UniqueConstraint('aggregate_type', 'aggregate_id', 'event_type', 'event_key', name='uq_outbox_event_key'),
        Index('ix_outbox_pending_created_at', 'published_at', 'created_at'),
    )

    aggregate_type: Mapped[str] = mapped_column(String(80), nullable=False)
    aggregate_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    event_type: Mapped[str] = mapped_column(String(120), nullable=False)
    event_key: Mapped[str] = mapped_column(String(255), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    dead_lettered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class IdempotencyRecord(BaseModel):
    __tablename__ = 'idempotency_records'
    __table_args__ = (UniqueConstraint('scope', 'idempotency_key', name='uq_idempotency_scope_key'),)

    scope: Mapped[str] = mapped_column(String(120), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status_code: Mapped[int] = mapped_column(Integer, nullable=False)
    response_body: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)


class Consent(BaseModel):
    __tablename__ = 'consents'
    __table_args__ = (UniqueConstraint('user_id', 'consent_type', 'version', name='uq_user_consent_version'),)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    consent_type: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    granted: Mapped[bool] = mapped_column(Boolean, nullable=False)
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class DataExport(BaseModel):
    __tablename__ = 'data_exports'

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default='pending', nullable=False)
    payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ready_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


Index('ix_bookings_staff_starts_at', Booking.staff_id, Booking.starts_at)
Index('ix_bookings_business_starts_at', Booking.business_id, Booking.starts_at)
Index('ix_waitlist_business_active', WaitlistEntry.business_id, WaitlistEntry.active)
Index('ix_perk_ledger_customer_created_at', PerkLedger.customer_id, PerkLedger.created_at)
