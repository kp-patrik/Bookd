from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_current_user
from app.api.errors import conflict, unauthorized
from app.api.rate_limit import rate_limit
from app.api.schemas import LoginRequest, OTPRequest, OTPVerifyRequest, RefreshRequest, RegisterRequest, TokenResponse
from app.core.security import create_access_token, create_refresh_token, decode_refresh_token, hash_password, verify_password
from app.db.models import User, UserRole

router = APIRouter(prefix='/auth', tags=['auth'])


def tokens_for(user: User) -> TokenResponse:
    return TokenResponse(access_token=create_access_token(user.id), refresh_token=create_refresh_token(user.id))


@router.post('/register', response_model=TokenResponse, dependencies=[Depends(rate_limit(10))])
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    if db.scalar(select(User).where(User.email == payload.email.lower())):
        raise conflict('An account with this email already exists')
    user = User(email=payload.email.lower(), phone=payload.phone, first_name=payload.first_name, last_name=payload.last_name, password_hash=hash_password(payload.password), role=UserRole.customer)
    db.add(user)
    db.commit()
    db.refresh(user)
    return tokens_for(user)


@router.post('/login', response_model=TokenResponse, dependencies=[Depends(rate_limit(20))])
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    user = db.scalar(select(User).where(User.email == payload.email.lower(), User.deleted_at.is_(None)))
    if user is None or user.password_hash is None or not verify_password(payload.password, user.password_hash):
        raise unauthorized('Email or password is incorrect')
    return tokens_for(user)


@router.post('/otp/request', dependencies=[Depends(rate_limit(10))])
def request_otp(payload: OTPRequest) -> dict[str, str]:
    return {'status': 'accepted', 'message': 'If the number is eligible, a verification code has been sent.'}


@router.post('/otp/verify', response_model=TokenResponse, dependencies=[Depends(rate_limit(10))])
def verify_otp(payload: OTPVerifyRequest, db: Session = Depends(get_db)) -> TokenResponse:
    raise unauthorized('OTP delivery is not configured for this environment')


@router.post('/refresh', response_model=TokenResponse, dependencies=[Depends(rate_limit(30))])
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)) -> TokenResponse:
    try:
        user = db.get(User, decode_refresh_token(payload.refresh_token))
    except ValueError as exc:
        raise unauthorized('The refresh token is invalid or expired') from exc
    if user is None or user.deleted_at is not None:
        raise unauthorized('The refresh token is invalid or expired')
    return tokens_for(user)


@router.post('/logout')
def logout(user: User = Depends(get_current_user)) -> dict[str, str]:
    return {'status': 'ok', 'message': 'The access token will expire normally; refresh tokens should be discarded by the client.'}


@router.post('/apple')
def apple_sign_in() -> None:
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail='Apple sign-in is not configured')


@router.post('/google')
def google_sign_in() -> None:
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail='Google sign-in is not configured')
