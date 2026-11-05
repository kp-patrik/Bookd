from collections.abc import Generator

from enum import IntEnum
from uuid import UUID

from fastapi import Depends, Header, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decode_token
from app.db.models import Business, Session as UserSession, Staff, User, UserRole
from app.db.session import SessionLocal
from app.api.errors import forbidden, unauthorized


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def require_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    if not authorization or not authorization.startswith('Bearer '):
        raise unauthorized('A bearer access token is required')
    try:
        payload = decode_token(authorization[7:])
    except ValueError as exc:
        raise unauthorized('The access token is invalid or expired') from exc
    session_id = payload.get('sid')
    session = db.get(UserSession, session_id) if session_id else None
    user = db.get(User, payload['sub'])
    if user is None or user.deleted_at is not None or session is None or session.revoked_at is not None:
        raise unauthorized('The access token is invalid or expired')
    return user


get_current_user = require_user


class RoleRank(IntEnum):
    staff = 1
    manager = 2
    owner = 3


def _rank(role: UserRole) -> RoleRank:
    return {'staff': RoleRank.staff, 'manager': RoleRank.manager, 'owner': RoleRank.owner}[role.value]


def business_ids_for_user(db: Session, user: User) -> list[UUID]:
    owner_ids = db.scalars(select(Business.id).where(Business.owner_id == user.id, Business.deleted_at.is_(None))).all()
    staff_ids = db.scalars(select(Staff.business_id).where(Staff.user_id == user.id, Staff.active.is_(True), Staff.deleted_at.is_(None))).all()
    return list(dict.fromkeys([*owner_ids, *staff_ids]))


def require_business_role(min_role: UserRole):
    def dependency(user: User = Depends(require_user), db: Session = Depends(get_db)) -> User:
        if not business_ids_for_user(db, user):
            raise unauthorized('You do not have access to a business')
        if _rank(user.role) < _rank(min_role):
            raise forbidden('You do not have permission to perform this action')
        return user

    return dependency


def require_owner_of(resource: object):
    def dependency(user: User = Depends(require_user)) -> User:
        owner_id = getattr(resource, 'owner_id', None)
        if owner_id != user.id:
            raise unauthorized('You do not own this resource')
        return user

    return dependency


def client_key(request: Request) -> str:
    return request.client.host if request.client else 'unknown'
