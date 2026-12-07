from datetime import time
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db, require_user
from app.api.errors import not_found
from app.db.models import NotificationPreference, PushDevice, User

router = APIRouter(prefix='/notifications', tags=['notifications'])


class DeviceRequest(BaseModel):
    expo_token: str = Field(min_length=10, max_length=255)
    platform: str = Field(min_length=2, max_length=20)


class PreferenceRequest(BaseModel):
    notification_type: str = Field(min_length=2, max_length=64)
    push_enabled: bool = True
    email_enabled: bool = True
    sms_enabled: bool = False
    quiet_hours_start: time | None = None
    quiet_hours_end: time | None = None


@router.post('/devices', dependencies=[Depends(require_user)])
def register_device(payload: DeviceRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict[str, object]:
    device = db.scalar(select(PushDevice).where(PushDevice.expo_token == payload.expo_token))
    if device is None:
        device = PushDevice(user_id=user.id, **payload.model_dump())
        db.add(device)
    else:
        device.user_id = user.id
        device.platform = payload.platform
        device.active = True
    db.commit()
    db.refresh(device)
    return {'id': device.id, 'status': 'registered'}


@router.delete('/devices/{device_id}', dependencies=[Depends(require_user)])
def remove_device(device_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict[str, str]:
    device = db.scalar(select(PushDevice).where(PushDevice.id == device_id, PushDevice.user_id == user.id))
    if device is None:
        raise not_found('Device not found')
    device.active = False
    db.commit()
    return {'status': 'removed'}


@router.get('/preferences', response_model=None, dependencies=[Depends(require_user)])
def list_preferences(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> list[dict[str, object]]:
    rows = db.scalars(select(NotificationPreference).where(NotificationPreference.user_id == user.id)).all()
    return [{
        'notification_type': row.notification_type,
        'push_enabled': row.push_enabled,
        'email_enabled': row.email_enabled,
        'sms_enabled': row.sms_enabled,
        'quiet_hours_start': row.quiet_hours_start,
        'quiet_hours_end': row.quiet_hours_end,
    } for row in rows]


@router.put('/preferences/{notification_type}', response_model=None, dependencies=[Depends(require_user)])
def update_preference(notification_type: str, payload: PreferenceRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict[str, object]:
    preference = db.scalar(select(NotificationPreference).where(
        NotificationPreference.user_id == user.id,
        NotificationPreference.notification_type == notification_type,
    ))
    if preference is None:
        preference = NotificationPreference(user_id=user.id, notification_type=notification_type)
        db.add(preference)
    for key, value in payload.model_dump(exclude={'notification_type'}).items():
        setattr(preference, key, value)
    db.commit()
    db.refresh(preference)
    return {key: value for key, value in preference.__dict__.items() if not key.startswith('_')}


@router.post('/unsubscribe', dependencies=[Depends(require_user)])
def unsubscribe_marketing(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict[str, str]:
    preference = db.scalar(select(NotificationPreference).where(
        NotificationPreference.user_id == user.id,
        NotificationPreference.notification_type == 'marketing',
    ))
    if preference is None:
        preference = NotificationPreference(user_id=user.id, notification_type='marketing')
        db.add(preference)
    preference.push_enabled = False
    preference.email_enabled = False
    preference.sms_enabled = False
    db.commit()
    return {'status': 'unsubscribed'}
