from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.db.models import (
    Booking,
    BookingStatus,
    CustomerPointsBalance,
    Payment,
    PaymentStatus,
    PerkLedger,
    PerkRule,
    Referral,
    Reward,
    RewardRedemption,
    Review,
)


@dataclass(frozen=True)
class Award:
    rule: PerkRule
    points: int
    reason: str


class PerkEngine:
    """Evaluates business-owned rules and writes immutable ledger entries."""

    def __init__(self, db: Session):
        self.db = db

    def _rules(self, business_id: UUID, event_type: str) -> list[PerkRule]:
        return list(self.db.scalars(select(PerkRule).where(
            PerkRule.business_id == business_id,
            PerkRule.event_type == event_type,
            PerkRule.active.is_(True),
            PerkRule.deleted_at.is_(None),
        )))

    def _already_awarded(self, rule: PerkRule, customer_id: UUID, reference_type: str, reference_id: UUID) -> bool:
        key = self._award_key(rule.id, customer_id, reference_type, reference_id)
        return self.db.scalar(select(PerkLedger.id).where(PerkLedger.award_key == key)) is not None

    @staticmethod
    def _award_key(rule_id: UUID, customer_id: UUID, reference_type: str, reference_id: UUID) -> str:
        return f'{rule_id}:{customer_id}:{reference_type}:{reference_id}'

    def _within_limits(self, rule: PerkRule, customer_id: UUID, business_id: UUID, now: datetime, points: int) -> bool:
        day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        query = select(func.coalesce(func.sum(PerkLedger.points), 0)).where(
            PerkLedger.created_at >= day_start,
            PerkLedger.created_at < day_start + timedelta(days=1),
            PerkLedger.rule_id == rule.id,
        )
        customer_total = int(self.db.scalar(query.where(PerkLedger.customer_id == customer_id)) or 0)
        if rule.daily_customer_limit is not None and customer_total + points > rule.daily_customer_limit:
            return False
        business_total = int(self.db.scalar(query.where(PerkLedger.business_id == business_id)) or 0)
        return rule.daily_business_limit is None or business_total + points <= rule.daily_business_limit

    def _write(self, *, rule: PerkRule, booking: Booking, points: int, reason: str, reference_type: str, reference_id: UUID, customer_id: UUID | None = None) -> PerkLedger | None:
        customer_id = customer_id or booking.customer_id
        if points <= 0 or self._already_awarded(rule, customer_id, reference_type, reference_id):
            return None
        if not self._within_limits(rule, customer_id, booking.business_id, datetime.now(UTC), points):
            return None
        current = self._locked_balance(customer_id)
        expires_at = datetime.now(UTC) + timedelta(days=365)
        entry = PerkLedger(
            business_id=booking.business_id,
            customer_id=customer_id,
            rule_id=rule.id,
            points=points,
            balance_after=current + points,
            reason=reason,
            reference_type=reference_type,
            reference_id=reference_id,
            award_key=self._award_key(rule.id, customer_id, reference_type, reference_id),
            expires_at=expires_at,
        )
        self._set_balance(customer_id, current + points)
        self.db.add(entry)
        return entry

    def _locked_balance(self, customer_id: UUID) -> int:
        self.db.execute(insert(CustomerPointsBalance).values(
            customer_id=customer_id,
            points=0,
        ).on_conflict_do_nothing(index_elements=['customer_id']))
        balance = self.db.scalar(select(CustomerPointsBalance).where(
            CustomerPointsBalance.customer_id == customer_id,
        ).with_for_update())
        return balance.points

    def _set_balance(self, customer_id: UUID, points: int) -> None:
        balance = self.db.scalar(select(CustomerPointsBalance).where(
            CustomerPointsBalance.customer_id == customer_id,
        ).with_for_update())
        if balance is None:
            balance = CustomerPointsBalance(customer_id=customer_id, points=points)
            self.db.add(balance)
        else:
            balance.points = points

    def _points_for_booking(self, rule: PerkRule, booking: Booking, amount: Decimal, now: datetime) -> int:
        conditions = rule.conditions
        points = int(amount * Decimal(str(conditions.get('points_per_currency', rule.points))))
        days_ahead = (booking.starts_at.date() - booking.created_at.date()).days
        if days_ahead >= int(conditions.get('early_booking_days', 7)):
            points = round(points * float(conditions.get('early_booking_multiplier', 1)))
        if conditions.get('off_peak_start') and conditions.get('off_peak_end'):
            start = str(conditions['off_peak_start'])
            end = str(conditions['off_peak_end'])
            if start <= booking.starts_at.strftime('%H:%M') < end:
                points += int(conditions.get('off_peak_bonus', 0))
        if conditions.get('streak_bonus', 0):
            streak_length = int(conditions.get('streak_length', 3))
            recent = self.db.scalars(select(Booking.status).where(
                Booking.customer_id == booking.customer_id,
                Booking.business_id == booking.business_id,
                Booking.ends_at < booking.starts_at,
            ).order_by(Booking.ends_at.desc()).limit(streak_length - 1)).all()
            if len(recent) == streak_length - 1 and all(status == BookingStatus.completed for status in recent):
                points += int(conditions['streak_bonus'])
        return points

    def award_completed_booking(self, booking: Booking, amount: Decimal, now: datetime | None = None) -> list[PerkLedger]:
        if booking.status != BookingStatus.completed:
            return []
        now = now or datetime.now(UTC)
        entries: list[PerkLedger] = []
        for rule in self._rules(booking.business_id, 'booking_completed'):
            points = self._points_for_booking(rule, booking, amount, now)
            entry = self._write(rule=rule, booking=booking, points=points, reason=rule.name, reference_type='booking', reference_id=booking.id)
            if entry:
                entries.append(entry)
        self.db.flush()
        return entries

    def award_review(self, review: Review) -> list[PerkLedger]:
        booking = self.db.get(Booking, review.booking_id)
        if booking is None or booking.status != BookingStatus.completed:
            return []
        entries: list[PerkLedger] = []
        for rule in self._rules(review.business_id, 'review_created'):
            entry = self._write(rule=rule, booking=booking, points=rule.points, reason=rule.name, reference_type='review', reference_id=review.id)
            if entry:
                entries.append(entry)
        self.db.flush()
        return entries

    def award_referral(self, referral: Referral, booking: Booking) -> list[PerkLedger]:
        paid = self.db.scalar(select(Payment.id).where(
            Payment.booking_id == booking.id,
            Payment.status == PaymentStatus.succeeded,
        ))
        if referral.completed_at is None or referral.referrer_id == referral.referred_id or booking.status != BookingStatus.completed or paid is None:
            return []
        entries: list[PerkLedger] = []
        for rule in self._rules(referral.business_id, 'referral_completed'):
            entry = self._write(rule=rule, booking=booking, points=rule.points, reason=rule.name, reference_type='referral', reference_id=referral.id, customer_id=referral.referrer_id)
            if entry:
                entries.append(entry)
        self.db.flush()
        return entries

    def reverse_booking_awards(self, booking: Booking, reason: str) -> list[PerkLedger]:
        existing_reversal = self.db.scalar(select(PerkLedger.id).where(
            PerkLedger.customer_id == booking.customer_id,
            PerkLedger.reference_type == 'booking_reversal',
            PerkLedger.reference_id == booking.id,
        ))
        if existing_reversal:
            return []
        awards = self.db.scalars(select(PerkLedger).where(
            PerkLedger.customer_id == booking.customer_id,
            PerkLedger.reference_type == 'booking',
            PerkLedger.reference_id == booking.id,
            PerkLedger.points > 0,
        )).all()
        current = self._locked_balance(booking.customer_id)
        reversals: list[PerkLedger] = []
        for award in awards:
            reversal = PerkLedger(
                business_id=booking.business_id,
                customer_id=booking.customer_id,
                rule_id=award.rule_id,
                points=-award.points,
                balance_after=current - award.points,
                reason=reason,
                reference_type='booking_reversal',
                reference_id=booking.id,
                award_key=f'reversal:{award.id}',
            )
            current -= award.points
            self.db.add(reversal)
            current -= award.points
            reversals.append(reversal)
        self._set_balance(booking.customer_id, current)
        self.db.flush()
        return reversals

    def redeem(self, *, customer_id: UUID, reward_id: UUID, idempotency_key: str) -> RewardRedemption:
        existing = self.db.scalar(select(RewardRedemption).where(
            RewardRedemption.idempotency_key == idempotency_key,
            RewardRedemption.customer_id == customer_id,
        ))
        if existing is not None:
            return existing
        reward = self.db.get(Reward, reward_id)
        if reward is None or not reward.active or reward.deleted_at is not None:
            raise ValueError('Reward not found')
        current = self._locked_balance(customer_id)
        if current < reward.points_cost:
            raise PermissionError('You do not have enough points')
        redemption = RewardRedemption(
            reward_id=reward.id,
            customer_id=customer_id,
            points_spent=reward.points_cost,
            idempotency_key=idempotency_key,
        )
        self.db.add(redemption)
        self._set_balance(customer_id, current - reward.points_cost)
        self.db.add(PerkLedger(
            business_id=reward.business_id,
            customer_id=customer_id,
            points=-reward.points_cost,
            balance_after=current - reward.points_cost,
            reason=f'Redeemed {reward.name}',
            reference_type='redemption',
            reference_id=redemption.id,
            award_key=f'redemption:{idempotency_key}',
        ))
        self.db.flush()
        return redemption

    def expire_points(self, now: datetime | None = None) -> int:
        now = now or datetime.now(UTC)
        expired = self.db.scalars(select(PerkLedger).where(
            PerkLedger.points > 0,
            PerkLedger.expires_at <= now,
            PerkLedger.expired_at.is_(None),
        ).with_for_update(skip_locked=True)).all()
        count = 0
        for award in expired:
            current = self._locked_balance(award.customer_id)
            award.expired_at = now
            self.db.add(PerkLedger(
                business_id=award.business_id,
                customer_id=award.customer_id,
                rule_id=award.rule_id,
                points=-award.points,
                balance_after=current - award.points,
                reason='Points expired',
                reference_type='expiry',
                reference_id=award.id,
                award_key=f'expiry:{award.id}',
            ))
            self._set_balance(award.customer_id, current - award.points)
            count += 1
        self.db.flush()
        return count
