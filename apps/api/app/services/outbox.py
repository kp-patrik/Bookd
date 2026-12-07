from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import OutboxEvent


def enqueue(
    db: Session,
    *,
    aggregate_type: str,
    aggregate_id: UUID,
    event_type: str,
    event_key: str,
    payload: dict[str, Any],
) -> OutboxEvent:
    event = OutboxEvent(
        aggregate_type=aggregate_type,
        aggregate_id=aggregate_id,
        event_type=event_type,
        event_key=event_key,
        payload=payload,
    )
    db.add(event)
    return event


def claim_batch(db: Session, limit: int = 100) -> list[OutboxEvent]:
    return list(db.scalars(
        select(OutboxEvent)
        .where(
            OutboxEvent.published_at.is_(None),
            OutboxEvent.available_at <= datetime.now(UTC),
        )
        .order_by(OutboxEvent.created_at)
        .limit(limit)
        .with_for_update(skip_locked=True),
    ))


def mark_published(event: OutboxEvent) -> None:
    event.published_at = datetime.now(UTC)


def reschedule(event: OutboxEvent) -> None:
    event.attempts = (event.attempts or 0) + 1
    if event.attempts >= 10:
        event.dead_lettered_at = datetime.now(UTC)
        return
    event.available_at = datetime.now(UTC) + timedelta(seconds=min(300, 2 ** min(event.attempts, 8)))
