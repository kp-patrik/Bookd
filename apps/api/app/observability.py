import json
import logging
import time
from uuid import uuid4

from fastapi import Request


class JSONFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return json.dumps({
            'level': record.levelname,
            'message': record.getMessage(),
            'logger': record.name,
            'timestamp': int(time.time()),
            **getattr(record, 'context', {}),
        })


def configure_logging() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JSONFormatter())
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(logging.INFO)


async def request_context(request: Request, call_next):
    request_id = request.headers.get('x-request-id', str(uuid4()))
    started = time.perf_counter()
    response = await call_next(request)
    response.headers['x-request-id'] = request_id
    response.headers['x-response-time-ms'] = str(round((time.perf_counter() - started) * 1000, 2))
    return response
