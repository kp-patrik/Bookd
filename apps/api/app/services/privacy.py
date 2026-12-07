from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db.models import (
    AuditLog,
    Booking,
    Consent,
    DataExport,
    PerkLedger,
    Session as UserSession,
    User,
)


def hash_export_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_export(db: Session, user: User, now: datetime | None = None) -> tuple[DataExport, str]:
    now = now or datetime.now(UTC)
    token = secrets.token_urlsafe(32)
    export = DataExport(
        user_id=user.id,
        token_hash=hash_export_token(token),
        expires_at=now + timedelta(hours=24),
    )
    db.add(export)
    db.add(AuditLog(
        actor_id=user.id,
        action='privacy.export_requested',
        entity_type='user',
        entity_id=user.id,
        changes={'export_id': str(export.id)},
    ))
    db.flush()
    return export, token


def build_export(db: Session, export_id: UUID, now: datetime | None = None) -> DataExport | None:
    now = now or datetime.now(UTC)
    export = db.scalar(select(DataExport).where(DataExport.id == export_id).with_for_update())
    if export is None or export.status != 'pending':
        return export
    user = db.get(User, export.user_id)
    if user is None:
        export.status = 'failed'
        export.failed_at = now
        return export
    bookings = db.scalars(select(Booking).where(Booking.customer_id == user.id)).all()
    ledger = db.scalars(select(PerkLedger).where(PerkLedger.customer_id == user.id)).all()
    consents = db.scalars(select(Consent).where(Consent.user_id == user.id)).all()
    export.payload = {
        'profile': {
            'id': str(user.id),
            'email': user.email,
            'phone': user.phone,
            'first_name': user.first_name,
            'last_name': user.last_name,
            'timezone': user.timezone,
        },
        'bookings': [
            {
                'id': str(item.id),
                'business_id': str(item.business_id),
                'location_id': str(item.location_id),
                'status': item.status.value,
                'starts_at': item.starts_at.isoformat(),
                'ends_at': item.ends_at.isoformat(),
            }
            for item in bookings
        ],
        'perks': [
            {
                'id': str(item.id),
                'points': item.points,
                'reason': item.reason,
                'created_at': item.created_at.isoformat(),
            }
            for item in ledger
        ],
        'consents': [
            {
                'type': item.consent_type,
                'version': item.version,
                'granted': item.granted,
                'granted_at': item.granted_at.isoformat(),
            }
            for item in consents
        ],
    }
    export.status = 'ready'
    export.ready_at = now
    db.add(AuditLog(
        actor_id=user.id,
        action='privacy.export_ready',
        entity_type='data_export',
        entity_id=export.id,
        changes={'user_id': str(user.id)},
    ))
    return export


def anonymize_due_users(db: Session, now: datetime | None = None) -> int:
    now = now or datetime.now(UTC)
    users = db.scalars(select(User).where(
        User.deleted_at.is_not(None),
        User.deletion_requested_at <= now - timedelta(days=30),
        User.anonymized_at.is_(None),
    ).with_for_update(skip_locked=True)).all()
    for user in users:
        user.email = f'deleted-{user.id}@invalid.bookd'
        user.phone = None
        user.password_hash = None
        user.first_name = 'Deleted'
        user.last_name = 'User'
        user.metadata_json = {}
        user.anonymized_at = now
        db.execute(update(UserSession).where(UserSession.user_id == user.id).values(revoked_at=now))
        db.add(AuditLog(
            actor_id=None,
            action='privacy.account_anonymized',
            entity_type='user',
            entity_id=user.id,
            changes={'anonymized_at': now.isoformat()},
        ))
    db.flush()
    return len(users)
