from typing import Any

from fastapi import HTTPException, status


def api_error(status_code: int, code: str, message: str, details: Any = None) -> HTTPException:
    return HTTPException(status_code=status_code, detail={'error': {'code': code, 'message': message, 'details': details}})


def bad_request(message: str, details: Any = None) -> HTTPException:
    return api_error(status.HTTP_400_BAD_REQUEST, 'bad_request', message, details)


def unauthorized(message: str = 'Authentication required') -> HTTPException:
    return api_error(status.HTTP_401_UNAUTHORIZED, 'unauthorized', message)


def forbidden(message: str = 'You do not have permission to perform this action') -> HTTPException:
    return api_error(status.HTTP_403_FORBIDDEN, 'forbidden', message)


def not_found(message: str) -> HTTPException:
    return api_error(status.HTTP_404_NOT_FOUND, 'not_found', message)


def conflict(message: str, details: Any = None) -> HTTPException:
    return api_error(status.HTTP_409_CONFLICT, 'conflict', message, details)


def service_unavailable(message: str) -> HTTPException:
    return api_error(status.HTTP_503_SERVICE_UNAVAILABLE, 'service_unavailable', message)


def slot_taken(details: Any = None) -> HTTPException:
    return api_error(status.HTTP_409_CONFLICT, 'slot_taken', 'That time is no longer available', details)
