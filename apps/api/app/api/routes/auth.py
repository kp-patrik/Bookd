from datetime import UTC, datetime, timedelta
import hashlib
import hmac
import secrets
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, status
import httpx
from redis.exceptions import RedisError
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_user
from app.api.errors import api_error, conflict, unauthorized
from app.api.rate_limit import rate_limit
from app.api.schemas import LoginRequest, OTPRequest, OTPVerifyRequest, RefreshRequest, RegisterRequest, TokenResponse
from app.core.config import get_settings
from app.core.security import create_access_token, create_refresh_token, hash_password, hash_token, verify_password
from app.db.models import OTPChallenge, Session as UserSession, User, UserRole
from app.services.cache import redis_client
from app.services.sms import get_sms_provider

router = APIRouter(prefix='/auth', tags=['auth'])
_DUMMY_PASSWORD_HASH = hash_password('bookd-dummy-password')


def _normalize_phone(phone: str) -> str:
    value = ''.join(character for character in phone.strip() if character.isdigit() or character == '+')
    if not value.startswith('+') or not any(value.startswith(prefix) for prefix in get_settings().otp_allowed_countries.split(',')):
        raise conflict('This phone number is not supported')
    return value


def _limit(key: str, limit: int, ttl: int) -> bool:
    try:
        client = redis_client()
        value = client.incr(key)
        if value == 1:
            client.expire(key, ttl)
        return value <= limit
    except RedisError as exc:
        raise api_error(503, 'rate_limit_unavailable', 'Verification is temporarily unavailable. Please try again later.') from exc


def _issue_tokens(db: Session, user: User, family_id: UUID | None = None) -> TokenResponse:
    session = UserSession(user_id=user.id, family_id=family_id or uuid4(), token_hash='pending', expires_at=datetime.now(UTC) + timedelta(days=30))
    db.add(session)
    db.flush()
    access_token = create_access_token(user.id, session.id)
    refresh_token = create_refresh_token(user.id, session.id, session.family_id)
    session.token_hash = hash_token(refresh_token)
    return TokenResponse(access_token=access_token, refresh_token=refresh_token)


def _login_response(db: Session, user: User) -> TokenResponse:
    response = _issue_tokens(db, user)
    db.commit()
    return response


@router.post('/register', response_model=TokenResponse, dependencies=[Depends(rate_limit(10))])
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    if db.scalar(select(User).where(User.email == payload.email.lower())):
        raise conflict('An account with this email already exists')
    user = User(email=payload.email.lower(), phone=payload.phone, first_name=payload.first_name, last_name=payload.last_name, password_hash=hash_password(payload.password), role=UserRole.customer)
    db.add(user)
    db.flush()
    return _login_response(db, user)


@router.post('/login', response_model=TokenResponse, dependencies=[Depends(rate_limit(20))])
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    user = db.scalar(select(User).where(User.email == payload.email.lower(), User.deleted_at.is_(None)))
    password_hash = user.password_hash if user and user.password_hash else _DUMMY_PASSWORD_HASH
    valid = verify_password(payload.password, password_hash)
    if user is None or not valid:
        raise unauthorized('Email or password is incorrect')
    return _login_response(db, user)


@router.post('/otp/request', dependencies=[Depends(rate_limit(10))])
def request_otp(payload: OTPRequest, request: Request, db: Session = Depends(get_db)) -> dict[str, str]:
    phone = _normalize_phone(payload.phone)
    ip = request.client.host if request.client else 'unknown'
    now = datetime.now(UTC)
    if not _limit(f'otp:number:{phone}', 5, 3600) or not _limit(f'otp:ip:{ip}', 20, 3600):
        raise conflict('Too many verification requests. Please try again later.')
    code = f'{secrets.randbelow(1_000_000):06d}'
    recent = db.scalar(select(OTPChallenge).where(OTPChallenge.phone == phone).order_by(OTPChallenge.created_at.desc()).limit(1))
    if recent and now - recent.last_sent_at < timedelta(seconds=60):
        raise conflict('Please wait before requesting another code')
    db.add(OTPChallenge(phone=phone, code_hash=hashlib.sha256(code.encode()).hexdigest(), expires_at=now + timedelta(minutes=5), last_sent_at=now))
    db.commit()
    try:
        get_sms_provider().send_otp(phone, code)
    except (RuntimeError, RedisError, httpx.HTTPError) as exc:
        raise api_error(503, 'sms_unavailable', 'Verification is temporarily unavailable. Please try again later.') from exc
    return {'status': 'accepted', 'message': 'If the number is eligible, a verification code has been sent.'}


@router.post('/otp/verify', response_model=TokenResponse, dependencies=[Depends(rate_limit(10))])
def verify_otp(payload: OTPVerifyRequest, db: Session = Depends(get_db)) -> TokenResponse:
    phone = _normalize_phone(payload.phone)
    challenge = db.scalar(select(OTPChallenge).where(OTPChallenge.phone == phone, OTPChallenge.verified_at.is_(None)).order_by(OTPChallenge.created_at.desc()).with_for_update().limit(1))
    now = datetime.now(UTC)
    if challenge is None or challenge.expires_at <= now or challenge.attempts >= 5:
        raise unauthorized('The verification code is invalid or expired')
    challenge.attempts += 1
    if not hmac.compare_digest(challenge.code_hash, hashlib.sha256(payload.code.encode()).hexdigest()):
        db.commit()
        raise unauthorized('The verification code is invalid or expired')
    challenge.verified_at = now
    user = db.scalar(select(User).where(User.phone == phone, User.deleted_at.is_(None)))
    if user is None:
        user = User(phone=phone, first_name='Phone', last_name='User', role=UserRole.customer)
        db.add(user)
        db.flush()
    return _login_response(db, user)


@router.post('/refresh', response_model=TokenResponse, dependencies=[Depends(rate_limit(30))])
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)) -> TokenResponse:
    try:
        from app.core.security import decode_refresh_token
        token_payload = decode_refresh_token(payload.refresh_token)
        session_id = UUID(str(token_payload['sid']))
        family_id = UUID(str(token_payload['family_id']))
    except (ValueError, KeyError):
        raise unauthorized('The refresh token is invalid or expired')
    session = db.scalar(select(UserSession).where(UserSession.id == session_id).with_for_update())
    if session is None or session.family_id != family_id or session.expires_at <= datetime.now(UTC):
        raise unauthorized('The refresh token is invalid or expired')
    if session.revoked_at is not None or not hmac.compare_digest(session.token_hash, hash_token(payload.refresh_token)):
        db.execute(update(UserSession).where(UserSession.family_id == session.family_id, UserSession.revoked_at.is_(None)).values(revoked_at=datetime.now(UTC)))
        db.commit()
        raise unauthorized('The refresh token is invalid or expired')
    user = db.get(User, session.user_id)
    if user is None or user.deleted_at is not None:
        raise unauthorized('The refresh token is invalid or expired')
    response = _issue_tokens(db, user, session.family_id)
    session.revoked_at = datetime.now(UTC)
    db.commit()
    return response


@router.post('/logout')
def logout(payload: RefreshRequest, user: User = Depends(require_user), db: Session = Depends(get_db)) -> dict[str, str]:
    try:
        from app.core.security import decode_refresh_token
        session_id = UUID(str(decode_refresh_token(payload.refresh_token)['sid']))
    except (ValueError, KeyError):
        raise unauthorized('The refresh token is invalid or expired')
    session = db.scalar(select(UserSession).where(UserSession.id == session_id, UserSession.user_id == user.id).with_for_update())
    if session:
        session.revoked_at = datetime.now(UTC)
        db.commit()
    return {'status': 'ok'}


@router.post('/logout-all')
def logout_all(user: User = Depends(require_user), db: Session = Depends(get_db)) -> dict[str, str]:
    db.execute(update(UserSession).where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None)).values(revoked_at=datetime.now(UTC)))
    db.commit()
    return {'status': 'ok'}


@router.post('/apple')
def apple_sign_in() -> None:
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail='Apple sign-in is not configured')


@router.post('/google')
def google_sign_in() -> None:
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail='Google sign-in is not configured')
