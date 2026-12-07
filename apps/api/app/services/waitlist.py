from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import (
    Booking,
    BookingItem,
    BookingStatus,
    Notification,
    PerkLedger,
    Service,
    Tier,
    User,
    WaitlistEntry,
)


class WaitlistService:
    claim_window = timedelta(minutes=10)

    def __init__(self, db: Session):
        self.db = db

    def _tier_points(self, customer_id: UUID, business_id: UUID) -> int:
        return int(self.db.scalar(select(func.coalesce(func.sum(PerkLedger.points), 0)).where(
            PerkLedger.customer_id == customer_id,
            PerkLedger.business_id == business_id,
        )) or 0)

    def _tier_rank(self, customer_id: UUID, business_id: UUID) -> int:
        points = self._tier_points(customer_id, business_id)
        return int(self.db.scalar(select(func.coalesce(func.max(Tier.minimum_points), 0)).where(
            Tier.business_id == business_id,
            Tier.minimum_points <= points,
        )) or 0)

    def _matches(self, entry: WaitlistEntry, cancelled: Booking) -> bool:
        if not entry.active or entry.status != 'waiting' or entry.service_id != cancelled.items[0].service_id:
            return False
        if entry.staff_id is not None and entry.staff_id != cancelled.staff_id:
            return False
        offered_date = cancelled.starts_at.date()
        if entry.preferred_date is not None and entry.preferred_date != offered_date:
            return False
        if entry.preferred_start is not None and cancelled.starts_at.timetz().replace(tzinfo=None) < entry.preferred_start:
            return False
        if entry.preferred_end is not None and cancelled.ends_at.timetz().replace(tzinfo=None) > entry.preferred_end:
            return False
        return True

    def offer_next(self, cancelled: Booking, now: datetime | None = None) -> WaitlistEntry | None:
        now = now or datetime.now(UTC)
        if not cancelled.items:
            return None
        entries = self.db.scalars(select(WaitlistEntry).where(
            WaitlistEntry.business_id == cancelled.business_id,
            WaitlistEntry.location_id == cancelled.location_id,
            WaitlistEntry.service_id == cancelled.items[0].service_id,
            WaitlistEntry.active.is_(True),
            WaitlistEntry.status == 'waiting',
            WaitlistEntry.deleted_at.is_(None),
        ).with_for_update(skip_locked=True)).all()
        candidates = [entry for entry in entries if self._matches(entry, cancelled)]
        candidates.sort(key=lambda entry: (-self._tier_rank(entry.customer_id, entry.business_id), entry.created_at))
        candidate = candidates[0] if candidates else None
        if candidate is None:
            return None
        candidate.status = 'offered'
        candidate.claim_expires_at = now + self.claim_window
        candidate.offered_starts_at = cancelled.starts_at
        candidate.offered_ends_at = cancelled.ends_at
        candidate.offered_booking_id = cancelled.id
        candidate.offered_staff_id = cancelled.staff_id
        candidate.notified_at = now
        tier = self.db.scalar(select(Tier).where(
            Tier.business_id == candidate.business_id,
            Tier.minimum_points <= self._tier_points(candidate.customer_id, candidate.business_id),
        ).order_by(Tier.minimum_points.desc()))
        discount_percent = int((tier.benefits if tier else {}).get('waitlist_discount_percent', 0))
        self.db.add(Notification(
            user_id=candidate.customer_id,
            notification_type='waitlist_claim',
            title='A slot just opened',
            body=f'Claim your {cancelled.starts_at.strftime("%H:%M")} appointment within 10 minutes.',
            data={
                'waitlist_entry_id': str(candidate.id),
                'expires_at': candidate.claim_expires_at.isoformat(),
                'discount_percent': discount_percent,
                'deep_link': f'bookd://waitlist/{candidate.id}',
            },
        ))
        self.db.flush()
        return candidate

    def claim(self, entry_id: UUID, customer: User, now: datetime | None = None) -> Booking:
        now = now or datetime.now(UTC)
        entry = self.db.scalar(select(WaitlistEntry).where(
            WaitlistEntry.id == entry_id,
            WaitlistEntry.customer_id == customer.id,
        ).with_for_update())
        if entry is None or entry.status != 'offered' or entry.claim_expires_at is None or entry.claim_expires_at <= now:
            raise ValueError('This waitlist offer has expired or is no longer available')
        service = self.db.get(Service, entry.service_id)
        if service is None or entry.offered_starts_at is None or entry.offered_ends_at is None:
            raise ValueError('The offered slot is no longer available')
        staff_id = entry.offered_staff_id or entry.staff_id
        if staff_id is None:
            raise ValueError('The offered slot has no assigned specialist')
        booking = Booking(
            business_id=entry.business_id,
            location_id=entry.location_id,
            customer_id=customer.id,
            staff_id=staff_id,
            status=BookingStatus.confirmed,
            starts_at=entry.offered_starts_at,
            ends_at=entry.offered_ends_at,
            party_size=1,
            idempotency_key=f'waitlist:{entry.id}:{uuid4()}',
        )
        booking.items.append(BookingItem(
            service_id=service.id,
            staff_id=staff_id,
            service_name=service.name,
            duration_minutes=service.duration_minutes,
            unit_price=service.price,
        ))
        entry.status = 'claimed'
        entry.active = False
        entry.claimed_at = now
        entry.claim_expires_at = None
        self.db.add(booking)
        self.db.flush()
        return booking

    def expire_and_offer_next(self, now: datetime | None = None) -> int:
        now = now or datetime.now(UTC)
        expired = self.db.scalars(select(WaitlistEntry).where(
            WaitlistEntry.status == 'offered',
            WaitlistEntry.claim_expires_at <= now,
        ).with_for_update(skip_locked=True)).all()
        offered = 0
        for entry in expired:
            entry.status = 'expired'
            entry.claim_expires_at = None
            entry.offered_starts_at = None
            entry.offered_ends_at = None
            entry.offered_staff_id = None
            self.db.flush()
            synthetic = self.db.get(Booking, entry.offered_booking_id) if entry.offered_booking_id else None
            if synthetic and self.offer_next(synthetic, now):
                offered += 1
        return offered
