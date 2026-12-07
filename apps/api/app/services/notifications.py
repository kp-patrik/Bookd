from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Protocol

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Notification, NotificationDelivery, NotificationPreference, PushDevice


class PushProvider(Protocol):
    def send(self, token: str, title: str, body: str, data: dict[str, object]) -> str: ...


class ExpoPushProvider:
    def send(self, token: str, title: str, body: str, data: dict[str, object]) -> str:
        response = httpx.post(
            'https://exp.host/--/api/v2/push/send',
            json={'to': token, 'title': title, 'body': body, 'data': data},
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
        if payload.get('data', {}).get('status') == 'error':
            message = payload['data'].get('message', 'Expo push failed')
            if payload['data'].get('details', {}).get('error') == 'DeviceNotRegistered':
                raise InvalidPushTokenError(message)
            raise RuntimeError(message)
        return str(payload.get('data', {}).get('id', 'accepted'))


class ConsolePushProvider:
    def send(self, token: str, title: str, body: str, data: dict[str, object]) -> str:
        return f'console:{token}:{title}'


class InvalidPushTokenError(RuntimeError):
    pass


def provider() -> PushProvider:
    from app.core.config import get_settings
    return ExpoPushProvider() if get_settings().environment == 'production' else ConsolePushProvider()


def quiet_hours(preference: NotificationPreference | None, now: datetime) -> bool:
    if preference is None or preference.quiet_hours_start is None or preference.quiet_hours_end is None:
        return False
    current = now.timetz().replace(tzinfo=None)
    start, end = preference.quiet_hours_start, preference.quiet_hours_end
    return start <= current < end if start <= end else current >= start or current < end


def deliver_notification(db: Session, notification: Notification, now: datetime | None = None) -> int:
    now = now or datetime.now(UTC)
    preference = db.scalar(select(NotificationPreference).where(
        NotificationPreference.user_id == notification.user_id,
        NotificationPreference.notification_type == notification.notification_type,
    ))
    if preference and (not preference.push_enabled or quiet_hours(preference, now)):
        return 0
    devices = db.scalars(select(PushDevice).where(
        PushDevice.user_id == notification.user_id,
        PushDevice.active.is_(True),
    )).all()
    sent = 0
    for device in devices:
        delivery = db.scalar(select(NotificationDelivery).where(
            NotificationDelivery.notification_id == notification.id,
            NotificationDelivery.device_id == device.id,
            NotificationDelivery.channel == 'push',
        ))
        if delivery is None:
            delivery = NotificationDelivery(notification_id=notification.id, device_id=device.id, channel='push')
            db.add(delivery)
            db.flush()
        if delivery.status == 'sent' or (delivery.next_attempt_at is not None and delivery.next_attempt_at > now):
            continue
        try:
            delivery.attempts += 1
            delivery.provider_id = provider().send(device.expo_token, notification.title, notification.body, notification.data)
            delivery.status = 'sent'
            delivery.sent_at = now
            sent += 1
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code in {400, 404}:
                device.active = False
                delivery.status = 'invalid'
            else:
                delivery.status = 'failed'
                delivery.last_error = str(exc)
                delivery.next_attempt_at = now + timedelta(seconds=min(3600, 2 ** min(delivery.attempts, 10)))
        except InvalidPushTokenError as exc:
            device.active = False
            delivery.status = 'invalid'
            delivery.last_error = str(exc)
        except Exception as exc:
            delivery.status = 'failed'
            delivery.last_error = str(exc)
            delivery.next_attempt_at = now + timedelta(seconds=min(3600, 2 ** min(delivery.attempts, 10)))
    if sent:
        notification.sent_at = now
    return sent
