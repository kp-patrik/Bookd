import base64
import hashlib
import hmac
import json
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from app.core.config import get_settings


def hash_token(token: str) -> str:
    return hmac.new(get_settings().jwt_secret.encode(), token.encode(), hashlib.sha256).hexdigest()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f'{base64.urlsafe_b64encode(salt).decode()}:{base64.urlsafe_b64encode(digest).decode()}'


def verify_password(password: str, stored: str) -> bool:
    salt_encoded, digest_encoded = stored.split(':', 1)
    salt = base64.urlsafe_b64decode(salt_encoded.encode())
    expected = base64.urlsafe_b64decode(digest_encoded.encode())
    actual = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return hmac.compare_digest(actual, expected)


def _encode(payload: dict[str, object]) -> str:
    body = base64.urlsafe_b64encode(json.dumps(payload, separators=(',', ':')).encode()).decode().rstrip('=')
    signature = hmac.new(get_settings().jwt_secret.encode(), body.encode(), hashlib.sha256).digest()
    return f'{body}.{base64.urlsafe_b64encode(signature).decode().rstrip("=")}'


def _decode(token: str) -> dict[str, object]:
    try:
        body, signature = token.split('.', 1)
        expected = hmac.new(get_settings().jwt_secret.encode(), body.encode(), hashlib.sha256).digest()
        supplied = base64.urlsafe_b64decode(signature + '=' * (-len(signature) % 4))
        canonical_signature = base64.urlsafe_b64encode(supplied).decode().rstrip('=')
        if canonical_signature != signature or not hmac.compare_digest(expected, supplied):
            raise ValueError
        payload = json.loads(base64.urlsafe_b64decode(body + '=' * (-len(body) % 4)))
        if int(payload['exp']) <= int(datetime.now(UTC).timestamp()):
            raise ValueError
        settings = get_settings()
        if payload.get('iss') != settings.jwt_issuer or payload.get('aud') != settings.jwt_audience:
            raise ValueError
        return payload
    except (KeyError, ValueError, TypeError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError('invalid token') from exc


def create_access_token(user_id: UUID, session_id: UUID | None = None) -> str:
    now = datetime.now(UTC)
    payload: dict[str, object] = {'sub': str(user_id), 'kind': 'access', 'iss': get_settings().jwt_issuer, 'aud': get_settings().jwt_audience, 'jti': str(UUID(int=secrets.randbits(128))), 'exp': int((now + timedelta(minutes=get_settings().access_token_minutes)).timestamp())}
    if session_id:
        payload['sid'] = str(session_id)
    return _encode(payload)


def create_refresh_token(user_id: UUID, session_id: UUID, family_id: UUID) -> str:
    now = datetime.now(UTC)
    return _encode({'sub': str(user_id), 'kind': 'refresh', 'iss': get_settings().jwt_issuer, 'aud': get_settings().jwt_audience, 'jti': str(UUID(int=secrets.randbits(128))), 'sid': str(session_id), 'family_id': str(family_id), 'exp': int((now + timedelta(days=30)).timestamp())})


def decode_token(token: str) -> dict[str, object]:
    payload = _decode(token)
    if payload.get('kind') != 'access':
        raise ValueError('not an access token')
    return payload


def decode_refresh_token(token: str) -> dict[str, object]:
    payload = _decode(token)
    if payload.get('kind') != 'refresh':
        raise ValueError('not a refresh token')
    if not payload.get('sid') or not payload.get('family_id'):
        raise ValueError('refresh token session is missing')
    return payload
