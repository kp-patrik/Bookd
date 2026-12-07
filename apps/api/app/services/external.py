from __future__ import annotations

import time
from collections.abc import Callable
from functools import wraps
from typing import ParamSpec, TypeVar

P = ParamSpec('P')
R = TypeVar('R')


def retry_with_backoff(attempts: int = 3, base_delay: float = 0.2):
    def decorator(function: Callable[P, R]) -> Callable[P, R]:
        @wraps(function)
        def wrapped(*args: P.args, **kwargs: P.kwargs) -> R:
            last_error: Exception | None = None
            for attempt in range(attempts):
                try:
                    return function(*args, **kwargs)
                except Exception as exc:
                    last_error = exc
                    if attempt + 1 < attempts:
                        time.sleep(base_delay * (2 ** attempt))
            assert last_error is not None
            raise last_error
        return wrapped
    return decorator


class CircuitBreaker:
    def __init__(self, failures: int = 3, cooldown_seconds: float = 30):
        self.failures = failures
        self.cooldown_seconds = cooldown_seconds
        self.failure_count = 0
        self.opened_at: float | None = None

    def call(self, function: Callable[P, R], *args: P.args, **kwargs: P.kwargs) -> R:
        if self.opened_at is not None and time.monotonic() - self.opened_at < self.cooldown_seconds:
            raise RuntimeError('external provider circuit is open')
        try:
            result = function(*args, **kwargs)
            self.failure_count = 0
            self.opened_at = None
            return result
        except Exception:
            self.failure_count += 1
            if self.failure_count >= self.failures:
                self.opened_at = time.monotonic()
            raise
