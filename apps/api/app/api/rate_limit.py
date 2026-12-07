from collections import defaultdict, deque
from time import monotonic

from fastapi import Depends, Request

from app.api.deps import client_key
from app.api.errors import api_error

_requests: dict[str, deque[float]] = defaultdict(deque)

def check_rate_limit(key: str, path: str, limit: int = 120, window_seconds: int = 60) -> None:
    now = monotonic()
    bucket = _requests[f'{key}:{path}']
    while bucket and now - bucket[0] >= window_seconds:
        bucket.popleft()
    if len(bucket) >= limit:
        raise api_error(429, 'rate_limited', 'Too many requests. Please try again shortly.')
    bucket.append(now)


def rate_limit(limit: int = 60, window_seconds: int = 60):
    def dependency(request: Request, key: str = Depends(client_key)) -> None:
        check_rate_limit(key, request.url.path, limit, window_seconds)
    return dependency
