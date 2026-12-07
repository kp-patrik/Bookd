from __future__ import annotations

import hashlib
import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import IdempotencyRecord


def request_hash(payload: Any) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()


def get_record(db: Session, scope: str, key: str) -> IdempotencyRecord | None:
    return db.scalar(select(IdempotencyRecord).where(
        IdempotencyRecord.scope == scope,
        IdempotencyRecord.idempotency_key == key,
    ).with_for_update())


def store_record(db: Session, scope: str, key: str, payload: Any, status_code: int, response_body: dict[str, Any]) -> IdempotencyRecord:
    record = IdempotencyRecord(
        scope=scope,
        idempotency_key=key,
        request_hash=request_hash(payload),
        status_code=status_code,
        response_body=response_body,
    )
    db.add(record)
    return record
