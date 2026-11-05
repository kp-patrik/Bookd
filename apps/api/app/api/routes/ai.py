import hashlib
import json
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_business_role
from app.api.errors import not_found
from app.db.models import Business, Review, User, UserRole
from app.services.ai import business_insight, parse_booking_request, summarize_reviews
from app.services.cache import get_json, set_json

router = APIRouter(prefix='/ai', tags=['ai'])


@router.get('/booking-parse')
def booking_parse(q: str = Query(min_length=3, max_length=240)) -> dict[str, object]:
    parsed = parse_booking_request(q)
    return {'filters': parsed.__dict__, 'requires_confirmation': True}


@router.get('/businesses/{business_id}/review-summary')
def review_summary(business_id: UUID, response: Response, db: Session = Depends(get_db)) -> dict[str, object]:
    key = f'ai:review-summary:{business_id}'
    cached = get_json(key)
    if cached:
        return cached
    if db.get(Business, business_id) is None:
        raise not_found('Business not found')
    reviews = db.scalars(select(Review).where(Review.business_id == business_id, Review.deleted_at.is_(None)).order_by(Review.created_at.desc()).limit(50)).all()
    result = summarize_reviews([{'rating': review.rating, 'body': review.body} for review in reviews])
    set_json(key, result, 300)
    response.headers['Cache-Control'] = 'public, max-age=300'
    response.headers['ETag'] = hashlib.sha256(json.dumps(result, sort_keys=True).encode()).hexdigest()
    return result


@router.get('/business-insight')
def business_insight_route(occupancy: float = Query(ge=0, le=1), period: str = Query(default='Tuesday afternoons', max_length=80), user: User = Depends(require_business_role(UserRole.manager))) -> dict[str, str]:
    return business_insight({'occupancy': occupancy, 'period': period})
