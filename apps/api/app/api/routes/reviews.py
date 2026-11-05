from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import business_ids_for_user, get_current_user, get_db, require_business_role
from app.api.errors import conflict, not_found
from app.db.models import Review, User, UserRole

router = APIRouter(prefix='/reviews', tags=['reviews'])


class ReviewCreate(BaseModel):
    business_id: UUID
    booking_id: UUID
    rating: int = Field(ge=1, le=5)
    body: str | None = None


@router.post('', response_model=None)
def create(payload: ReviewCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> Review:
    if db.scalar(select(Review).where(Review.booking_id == payload.booking_id, Review.customer_id == user.id)):
        raise conflict('A review already exists for this booking')
    review = Review(customer_id=user.id, **payload.model_dump())
    db.add(review)
    db.commit()
    db.refresh(review)
    return review


@router.get('/business/{business_id}', response_model=None)
def list_reviews(business_id: UUID, db: Session = Depends(get_db)) -> list[Review]:
    return db.scalars(select(Review).where(Review.business_id == business_id, Review.deleted_at.is_(None)).order_by(Review.created_at.desc()).limit(100)).all()


@router.post('/{review_id}/reply', response_model=None, dependencies=[Depends(require_business_role(UserRole.manager))])
def reply(review_id: UUID, payload: dict[str, str], db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> Review:
    review = db.get(Review, review_id)
    if review is None:
        raise not_found('Review not found')
    if review.business_id not in business_ids_for_user(db, user):
        raise not_found('Review not found')
    review.reply = payload.get('reply', '').strip()
    db.commit()
    db.refresh(review)
    return review


@router.post('/{review_id}/report')
def report(review_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict[str, str]:
    review = db.get(Review, review_id)
    if review is None:
        raise not_found('Review not found')
    review.flagged_at = datetime.now(UTC)
    db.commit()
    return {'status': 'reported'}
