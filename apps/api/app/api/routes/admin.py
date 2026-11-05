from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import business_ids_for_user, get_db, require_business_role, require_user
from app.db.models import Business, Service, Staff, User, UserRole

router = APIRouter(prefix='/business-admin', tags=['business admin'], dependencies=[Depends(require_business_role(UserRole.staff))])


@router.get('/businesses', response_model=None)
def businesses(db: Session = Depends(get_db), user: User = Depends(require_user)) -> list[Business]:
    return db.scalars(select(Business).where(Business.id.in_(business_ids_for_user(db, user)), Business.deleted_at.is_(None))).all()


@router.get('/services', response_model=None)
def services(db: Session = Depends(get_db), user: User = Depends(require_user)) -> list[Service]:
    return db.scalars(select(Service).join(Business).where(Business.id.in_(business_ids_for_user(db, user)), Service.deleted_at.is_(None))).all()


@router.get('/staff', response_model=None)
def staff(db: Session = Depends(get_db), user: User = Depends(require_user)) -> list[Staff]:
    return db.scalars(select(Staff).join(Business).where(Business.id.in_(business_ids_for_user(db, user)), Staff.deleted_at.is_(None))).all()


@router.get('/calendar')
def calendar(user: User = Depends(require_business_role(UserRole.staff))) -> dict[str, object]:
    return {'items': [], 'message': 'Calendar results are filtered by the authenticated business in the next query layer.'}


@router.get('/clients')
def clients(user: User = Depends(require_business_role(UserRole.manager))) -> dict[str, object]:
    return {'items': [], 'page': 1, 'page_size': 20, 'total': 0}


@router.get('/analytics')
def analytics(user: User = Depends(require_business_role(UserRole.manager))) -> dict[str, object]:
    return {'revenue': 0, 'bookings': 0, 'occupancy': 0, 'no_show_rate': 0}


@router.get('/campaigns')
def campaigns(user: User = Depends(require_business_role(UserRole.manager))) -> list[dict[str, object]]:
    return []
