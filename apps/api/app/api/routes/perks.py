from datetime import UTC, datetime
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db, require_business_role, require_user
from app.api.errors import conflict, not_found
from app.db.models import Business, CustomerPointsBalance, PerkLedger, PerkRule, Referral, ReferralInvite, Reward, User, UserRole
from app.services.perks import PerkEngine

router = APIRouter(prefix='/perks', tags=['perks'])


class PerkRuleInput(BaseModel):
    business_id: UUID
    name: str = Field(min_length=2, max_length=180)
    event_type: str = Field(min_length=2, max_length=64)
    points: int = Field(ge=0)
    conditions: dict[str, object] = Field(default_factory=dict)
    daily_customer_limit: int | None = Field(default=None, ge=0)
    daily_business_limit: int | None = Field(default=None, ge=0)


@router.get('/rules', response_model=None, dependencies=[Depends(require_business_role(UserRole.manager))])
def list_rules(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> list[PerkRule]:
    return db.scalars(select(PerkRule).join(Business).where(
        Business.owner_id == user.id,
        PerkRule.deleted_at.is_(None),
    ).order_by(PerkRule.created_at)).all()


@router.post('/rules', response_model=None, dependencies=[Depends(require_business_role(UserRole.owner))])
def create_rule(payload: PerkRuleInput, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> PerkRule:
    business = db.scalar(select(Business).where(Business.id == payload.business_id, Business.owner_id == user.id, Business.deleted_at.is_(None)))
    if business is None:
        raise not_found('Business not found')
    rule = PerkRule(**payload.model_dump())
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule


@router.patch('/rules/{rule_id}', response_model=None, dependencies=[Depends(require_business_role(UserRole.owner))])
def update_rule(rule_id: UUID, payload: PerkRuleInput, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> PerkRule:
    rule = db.scalar(select(PerkRule).join(Business).where(PerkRule.id == rule_id, Business.owner_id == user.id, PerkRule.deleted_at.is_(None)))
    if rule is None:
        raise not_found('Perk rule not found')
    for key, value in payload.model_dump(exclude={'business_id'}).items():
        setattr(rule, key, value)
    db.commit()
    db.refresh(rule)
    return rule


@router.delete('/rules/{rule_id}', dependencies=[Depends(require_business_role(UserRole.owner))])
def delete_rule(rule_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict[str, str]:
    rule = db.scalar(select(PerkRule).join(Business).where(PerkRule.id == rule_id, Business.owner_id == user.id, PerkRule.deleted_at.is_(None)))
    if rule is None:
        raise not_found('Perk rule not found')
    rule.deleted_at = datetime.now(UTC)
    db.commit()
    return {'status': 'deleted'}


@router.get('/balance')
def balance(db: Session = Depends(get_db), user: User = Depends(require_user)) -> dict[str, int]:
    points = db.scalar(select(CustomerPointsBalance.points).where(CustomerPointsBalance.customer_id == user.id))
    if points is None:
        points = int(db.scalar(select(func.coalesce(func.sum(PerkLedger.points), 0)).where(
            PerkLedger.customer_id == user.id,
            PerkLedger.expired_at.is_(None),
        )) or 0)
    return {'points': int(points)}


@router.get('/ledger')
def ledger(db: Session = Depends(get_db), user: User = Depends(require_user)) -> list[dict[str, object]]:
    rows = db.scalars(select(PerkLedger).where(PerkLedger.customer_id == user.id).order_by(PerkLedger.created_at.desc()).limit(100)).all()
    return [{'id': row.id, 'points': row.points, 'reason': row.reason, 'created_at': row.created_at} for row in rows]


@router.get('/rewards', response_model=None)
def rewards(db: Session = Depends(get_db), user: User = Depends(require_user)) -> list[Reward]:
    return db.scalars(select(Reward).where(Reward.active.is_(True), Reward.deleted_at.is_(None))).all()


class RedeemRequest(BaseModel):
    reward_id: UUID
    idempotency_key: str = Field(min_length=8, max_length=128)


@router.post('/redeem', dependencies=[Depends(require_user)])
def redeem(payload: RedeemRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict[str, object]:
    try:
        redemption = PerkEngine(db).redeem(
            customer_id=user.id,
            reward_id=payload.reward_id,
            idempotency_key=payload.idempotency_key,
        )
    except ValueError as exc:
        raise not_found(str(exc)) from exc
    except PermissionError as exc:
        raise conflict(str(exc)) from exc
    db.commit()
    return {'status': 'redeemed', 'redemption_id': redemption.id}


@router.get('/referral')
def referral_code(db: Session = Depends(get_db), user: User = Depends(require_user)) -> dict[str, str]:
    invite = db.scalar(select(ReferralInvite).where(ReferralInvite.owner_id == user.id))
    if invite is None:
        invite = ReferralInvite(owner_id=user.id, code=f'BOOKD-{uuid4().hex[:8].upper()}')
        db.add(invite)
        db.commit()
        db.refresh(invite)
    return {'code': invite.code, 'link': f'https://bookd.app/invite/{invite.code}'}


class ReferralApplyRequest(BaseModel):
    code: str = Field(min_length=8, max_length=64)
    business_id: UUID


@router.post('/referral/apply')
def apply_referral(payload: ReferralApplyRequest, db: Session = Depends(get_db), user: User = Depends(require_user)) -> dict[str, object]:
    invite = db.scalar(select(ReferralInvite).where(ReferralInvite.code == payload.code.upper()))
    if invite is None:
        raise not_found('Referral code not found')
    if invite.owner_id == user.id:
        raise conflict('You cannot refer yourself')
    today = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    referrals_today = db.scalar(select(func.count(Referral.id)).where(
        Referral.referrer_id == invite.owner_id,
        Referral.created_at >= today,
    )) or 0
    if referrals_today >= 5:
        raise conflict('Daily referral limit reached')
    referral = Referral(
        business_id=payload.business_id,
        referrer_id=invite.owner_id,
        referred_id=user.id,
        code=invite.code,
    )
    db.add(referral)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise conflict('Referral already applied') from exc
    return {'status': 'applied', 'referral_id': referral.id}
