import json
from typing import Any

from redis import Redis

from app.core.config import get_settings


def redis_client() -> Redis:
    return Redis.from_url(get_settings().redis_url, decode_responses=True)


def get_json(key: str) -> Any | None:
    try:
        value = redis_client().get(key)
        return json.loads(value) if value else None
    except Exception:
        return None


def set_json(key: str, value: Any, ttl: int | None = None) -> None:
    try:
        redis_client().setex(key, ttl or get_settings().cache_ttl_seconds, json.dumps(value, default=str))
    except Exception:
        return


def delete_prefix(prefix: str) -> None:
    try:
        client = redis_client()
        keys = list(client.scan_iter(match=f'{prefix}*', count=100))
        if keys:
            client.delete(*keys)
    except Exception:
        return
