from collections.abc import Iterable

from fastapi.routing import APIRoute

from app.api.deps import require_user
from app.api.public_routes import PUBLIC_ROUTES
from app.main import app


def _dependency_callables(dependencies: Iterable[object]) -> set[object]:
    found: set[object] = set()
    pending = list(dependencies)
    while pending:
        dependency = pending.pop()
        call = getattr(dependency, 'call', None)
        if call is None or call in found:
            continue
        found.add(call)
        pending.extend(getattr(dependency, 'dependencies', []))
    return found


def test_every_non_public_http_route_has_auth_dependency() -> None:
    missing: list[str] = []
    for route in app.routes:
        if not isinstance(route, APIRoute):
            continue
        for method in route.methods or set():
            key = (method, route.path)
            if key in PUBLIC_ROUTES:
                continue
            if require_user not in _dependency_callables([route.dependant]):
                missing.append(f'{method} {route.path}')
    assert not missing, f'Routes without auth dependency: {missing}'
