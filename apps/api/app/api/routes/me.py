from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.api.errors import conflict, not_found, unauthorized
from app.core.security import verify_password
from app.db.models import AuditLog, Booking, BookingStatus, Business, Consent, DataExport, Payment, PaymentStatus, Session as UserSession, User
from app.services.booking_lifecycle import cancellation_consequence, refund_for_cancellation, transition_booking
from app.services.outbox import enqueue
from app.services.privacy import create_export, hash_export_token

router = APIRouter(prefix='/me', tags=['privacy'])


class RecentAuth(BaseModel):
    password: str = Field(min_length=1, max_length=128)


class DeleteRequest(RecentAuth):
    confirm: bool


class ConsentRequest(BaseModel):
    consent_type: str = Field(min_length=2, max_length=64)
    version: str = Field(min_length=1, max_length=32)
    granted: bool


def _reauthenticate(user: User, password: str) -> None:
    if not user.password_hash or not verify_password(password, user.password_hash):
        raise unauthorized('Recent authentication is required')


@router.post('/export')
def start_export(payload: RecentAuth, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict[str, object]:
    _reauthenticate(user, payload.password)
    export, token = create_export(db, user)
    db.commit()
    from app.jobs import build_data_export
    build_data_export.delay(str(export.id))
    return {
        'export_id': export.id,
        'status': export.status,
        'download_url': f'/api/v1/me/export/download/{token}',
        'expires_at': export.expires_at,
    }


@router.get('/export/{export_id}')
def export_status(export_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict[str, object]:
    export = db.scalar(select(DataExport).where(DataExport.id == export_id, DataExport.user_id == user.id))
    if export is None:
        raise not_found('Export not found')
    return {'export_id': export.id, 'status': export.status, 'ready_at': export.ready_at, 'expires_at': export.expires_at}


@router.get('/export/download/{token}', response_model=None)
def download_export(token: str, db: Session = Depends(get_db)) -> dict[str, object]:
    export = db.scalar(select(DataExport).where(DataExport.token_hash == hash_export_token(token)).with_for_update())
    now = datetime.now(UTC)
    if export is None or export.expires_at <= now or export.used_at is not None:
        raise not_found('Export link is invalid or expired')
    if export.status != 'ready' or export.payload is None:
        raise conflict('Export is not ready yet')
    export.used_at = now
    db.add(AuditLog(
        actor_id=export.user_id,
        action='privacy.export_downloaded',
        entity_type='data_export',
        entity_id=export.id,
        changes={},
    ))
    db.commit()
    return export.payload


@router.delete('')
def delete_account(payload: DeleteRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict[str, object]:
    if not payload.confirm:
        raise conflict('Account deletion was not confirmed')
    _reauthenticate(user, payload.password)
    now = datetime.now(UTC)
    upcoming = db.scalars(select(Booking).where(
        Booking.customer_id == user.id,
        Booking.status.in_([BookingStatus.held, BookingStatus.pending, BookingStatus.confirmed]),
        Booking.deleted_at.is_(None),
    ).with_for_update()).all()
    for booking in upcoming:
        business = db.get(Business, booking.business_id)
        payment = db.scalar(select(Payment).where(
            Payment.booking_id == booking.id,
            Payment.status.in_([PaymentStatus.succeeded, PaymentStatus.partially_refunded]),
        ).with_for_update())
        paid_minor = payment.amount_minor if payment else 0
        if business is not None:
            consequence = cancellation_consequence(business, booking, now, paid_minor)
            refund_for_cancellation(db, booking, consequence, user.id, f'account-deletion:{booking.id}')
        transition_booking(booking, BookingStatus.cancelled)
        enqueue(
            db,
            aggregate_type='booking',
            aggregate_id=booking.id,
            event_type='booking.cancelled',
            event_key=f'account-deletion:{booking.id}',
            payload={'booking_id': str(booking.id), 'business_id': str(booking.business_id), 'customer_id': str(user.id)},
        )
    user.deleted_at = now
    user.deletion_requested_at = now
    db.execute(update(UserSession).where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None)).values(revoked_at=now))
    db.add(AuditLog(
        actor_id=user.id,
        action='privacy.account_deletion_requested',
        entity_type='user',
        entity_id=user.id,
        changes={'cancelled_bookings': len(upcoming), 'anonymization_due': '30 days'},
    ))
    db.commit()
    return {'status': 'deleted', 'cancelled_bookings': len(upcoming), 'anonymization_in_days': 30}


@router.get('/consents')
def list_consents(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> list[dict[str, object]]:
    rows = db.scalars(select(Consent).where(Consent.user_id == user.id).order_by(Consent.created_at.desc())).all()
    return [{'consent_type': row.consent_type, 'version': row.version, 'granted': row.granted, 'granted_at': row.granted_at} for row in rows]


@router.put('/consents/{consent_type}')
def set_consent(consent_type: str, payload: ConsentRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict[str, object]:
    consent = Consent(
        user_id=user.id,
        consent_type=consent_type,
        version=payload.version,
        granted=payload.granted,
    )
    db.add(consent)
    db.add(AuditLog(
        actor_id=user.id,
        action='privacy.consent_updated',
        entity_type='consent',
        entity_id=consent.id,
        changes={'consent_type': consent_type, 'version': payload.version, 'granted': payload.granted},
    ))
    db.commit()
    return {'consent_type': consent_type, 'version': payload.version, 'granted': payload.granted}
