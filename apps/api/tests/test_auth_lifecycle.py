from hashlib import sha256
from uuid import uuid4

from fastapi.testclient import TestClient

from app.api.routes.auth import _issue_tokens
from app.core.security import _encode, decode_token, hash_password
from app.db.models import OTPChallenge, Staff, User, UserRole
from app.main import app


def _auth_header(db, user: User) -> tuple[TestClient, dict[str, str]]:
    response = _issue_tokens(db, user)
    db.commit()
    return TestClient(app), {'Authorization': f'Bearer {response.access_token}'}


def test_admin_requires_authentication() -> None:
    response = TestClient(app).get('/api/v1/business-admin/calendar')

    assert response.status_code == 401


def test_staff_cannot_use_owner_perk_actions(db, business_factory, user_factory):
    user = user_factory(role=UserRole.staff)
    business = business_factory()
    db.add(Staff(business_id=business.id, user_id=user.id, display_name='Staff member'))
    db.commit()
    client, headers = _auth_header(db, user)

    response = client.post(
        '/api/v1/perks/rules',
        headers=headers,
        json={'business_id': str(business.id), 'name': 'Rule', 'event_type': 'booking_completed', 'points': 10},
    )

    assert response.status_code == 403


def test_refresh_replay_revokes_token_family(db, user_factory):
    user = user_factory(password_hash=hash_password('correct horse battery staple'))
    response = _issue_tokens(db, user)
    db.commit()
    client = TestClient(app)

    rotated = client.post('/api/v1/auth/refresh', json={'refresh_token': response.refresh_token})
    assert rotated.status_code == 200
    replay = client.post('/api/v1/auth/refresh', json={'refresh_token': response.refresh_token})
    assert replay.status_code == 401
    family_replay = client.post('/api/v1/auth/refresh', json={'refresh_token': rotated.json()['refresh_token']})
    assert family_replay.status_code == 401


def test_tampered_and_expired_jwt_are_rejected(db, user_factory):
    user = user_factory()
    response = _issue_tokens(db, user)
    db.commit()
    tampered = response.access_token[:-1] + ('a' if response.access_token[-1] != 'a' else 'b')

    try:
        decode_token(tampered)
    except ValueError:
        pass
    else:
        raise AssertionError('tampered token was accepted')

    expired = _encode({'sub': str(user.id), 'kind': 'access', 'iss': 'bookd-api', 'aud': 'bookd-client', 'exp': 1})
    try:
        decode_token(expired)
    except ValueError:
        pass
    else:
        raise AssertionError('expired token was accepted')


def test_otp_bruteforce_is_limited(db):
    phone = f'+316{uuid4().int % 10_000_000:07d}'
    from datetime import UTC, datetime, timedelta
    now = datetime.now(UTC)
    db.add(OTPChallenge(phone=phone, code_hash=sha256(b'123456').hexdigest(), expires_at=now + timedelta(minutes=5), last_sent_at=now))
    db.commit()
    client = TestClient(app)

    statuses = [client.post('/api/v1/auth/otp/verify', json={'phone': phone, 'code': '000000'}).status_code for _ in range(6)]

    assert statuses[:5] == [401] * 5
    assert statuses[5] in {401, 429}
