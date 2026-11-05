from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db, require_business_role, require_user
from app.api.errors import conflict, not_found
from app.db.models import Business, PerkLedger, PerkRule, Reward, RewardRedemption, User, UserRole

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
    points = db.scalar(select(func.coalesce(func.sum(PerkLedger.points), 0)).where(PerkLedger.customer_id == user.id)) or 0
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


@router.post('/redeem', dependencies=[Depends(require_user)])
def redeem(payload: RedeemRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict[str, object]:
    reward = db.scalar(select(Reward).where(Reward.id == payload.reward_id, Reward.active.is_(True)))
    if reward is None:
        raise not_found('Reward not found')
    total = int(db.scalar(select(func.coalesce(func.sum(PerkLedger.points), 0)).where(PerkLedger.customer_id == user.id)) or 0)
    if total < reward.points_cost:
        raise conflict('You do not have enough points')
    redemption = RewardRedemption(reward_id=reward.id, customer_id=user.id, points_spent=reward.points_cost)
    db.add(redemption)
    db.add(PerkLedger(business_id=reward.business_id, customer_id=user.id, points=-reward.points_cost, balance_after=total - reward.points_cost, reason=f'Redeemed {reward.name}'))
    db.commit()
    return {'status': 'redeemed', 'redemption_id': redemption.id}
