from datetime import UTC, datetime, timedelta

from app.api.routes.auth import _issue_tokens
from app.core.security import hash_password
from app.db.models import Session as UserSession
from app.services.privacy import anonymize_due_users, build_export, create_export


def test_export_contains_only_the_requesting_users_data(db, user_factory, booking_factory):
    user = user_factory(password_hash=hash_password('correct horse battery staple'))
    other = user_factory()
    booking = booking_factory(customer=user)
    other_booking = booking_factory(customer=other)

    export, token = create_export(db, user)
    build_export(db, export.id)

    assert token
    assert export.payload is not None
    assert [item['id'] for item in export.payload['bookings']] == [str(booking.id)]
    assert str(other_booking.id) not in {item['id'] for item in export.payload['bookings']}


def test_anonymization_revokes_sessions_and_clears_personal_data(db, user_factory):
    user = user_factory(email='privacy@example.com', phone='+31612345678', password_hash=hash_password('password'))
    token = _issue_tokens(db, user)
    user.deleted_at = datetime.now(UTC) - timedelta(days=31)
    user.deletion_requested_at = datetime.now(UTC) - timedelta(days=31)
    db.commit()

    assert anonymize_due_users(db) == 1
    db.commit()
    db.refresh(user)

    assert user.first_name == 'Deleted'
    assert user.email.endswith('@invalid.bookd')
    assert user.phone is None
    assert db.query(UserSession).filter(UserSession.user_id == user.id, UserSession.revoked_at.is_(None)).count() == 0
    assert token.access_token
