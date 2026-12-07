import hashlib
import json

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.api.schemas import BusinessOut, ServiceOut
from app.db.models import Business, Location, Service
from app.services.cache import get_json, set_json
from app.services.highlights import public_highlights

router = APIRouter(prefix='/discovery', tags=['discovery'])


@router.get('/businesses')
def search_businesses(
    response: Response,
    q: str | None = Query(default=None, max_length=100),
    city: str | None = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    cache_key = f'discovery:businesses:{q or ""}:{city or ""}:{page}:{page_size}'
    cached = get_json(cache_key)
    if cached:
        return cached
    filters = [Business.deleted_at.is_(None), Business.is_published.is_(True)]
    if q:
        filters.append(or_(Business.name.ilike(f'%{q}%'), Business.description.ilike(f'%{q}%')))
    if city:
        filters.append(Business.id.in_(select(Location.business_id).where(Location.city.ilike(city))))
    total = db.scalar(select(func.count()).select_from(Business).where(*filters)) or 0
    rows = db.scalars(select(Business).where(*filters).order_by(Business.name).offset((page - 1) * page_size).limit(page_size)).all()
    result = {'items': [BusinessOut.model_validate(row).model_dump(mode='json') for row in rows], 'page': page, 'page_size': page_size, 'total': total}
    if response is not None:
        response.headers['Cache-Control'] = 'public, max-age=30'
        response.headers['ETag'] = hashlib.sha256(json.dumps(result, sort_keys=True).encode()).hexdigest()
    set_json(cache_key, result, 30)
    return result


@router.get('/businesses/{business_id}/services', response_model=list[ServiceOut])
def business_services(business_id: str, response: Response, db: Session = Depends(get_db)) -> list[ServiceOut]:
    cached = get_json(f'discovery:services:{business_id}')
    if cached:
        return [ServiceOut.model_validate(item) for item in cached]
    rows = db.scalars(select(Service).where(Service.business_id == business_id, Service.deleted_at.is_(None), Service.active.is_(True))).all()
    result = [ServiceOut.model_validate(row) for row in rows]
    response.headers['Cache-Control'] = 'public, max-age=120'
    response.headers['ETag'] = hashlib.sha256(json.dumps([item.model_dump(mode='json') for item in result], sort_keys=True).encode()).hexdigest()
    set_json(f'discovery:services:{business_id}', [item.model_dump(mode='json') for item in result], 120)
    return result


@router.get('/nearby')
def nearby(city: str = Query(min_length=2), db: Session = Depends(get_db)) -> dict[str, object]:
    rows = db.scalars(select(Business).join(Location).where(Location.city.ilike(city), Business.is_published.is_(True), Business.deleted_at.is_(None)).limit(50)).all()
    return {'items': [BusinessOut.model_validate(row) for row in rows], 'city': city}


@router.get('/weekly-highlights')
def weekly_highlights(
    category: str = Query(default='barber', min_length=2, max_length=80),
    city: str = Query(default='Amsterdam', min_length=2, max_length=100),
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    return public_highlights(db, category, city, limit)
