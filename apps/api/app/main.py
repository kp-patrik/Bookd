import asyncio

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.encoders import jsonable_encoder
from fastapi.middleware.cors import CORSMiddleware
import hashlib

from app.api.routes.health import router as health_router
from app.api.routes.auth import router as auth_router
from app.api.routes.discovery import router as discovery_router
from app.api.routes.bookings import router as bookings_router
from app.api.routes.waitlist import router as waitlist_router
from app.api.routes.perks import router as perks_router
from app.api.routes.payments import router as payments_router
from app.api.routes.admin import router as admin_router
from app.api.routes.reviews import router as reviews_router
from app.api.routes.ai import router as ai_router
from app.api.routes.notifications import router as notifications_router
from app.api.routes.me import router as me_router
from app.api.rate_limit import check_rate_limit
from app.observability import configure_logging, request_context
from app.services.cache import redis_client
from sqlalchemy import text
from app.db.session import engine
from app.db.session import SessionLocal
from app.db.models import Business, User
from app.core.security import decode_token
from app.core.config import get_settings

try:
    import sentry_sdk
    from sentry_sdk.integrations.fastapi import FastApiIntegration
except ImportError:
    sentry_sdk = None
    FastApiIntegration = None

configure_logging()
settings = get_settings()

if sentry_sdk and settings.sentry_dsn:
    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        integrations=[FastApiIntegration()],
        traces_sample_rate=settings.sentry_traces_sample_rate,
        environment=settings.environment,
    )

app = FastAPI(title='Bookd API', version='0.1.0', openapi_url='/api/v1/openapi.json', docs_url='/api/v1/docs', redoc_url='/api/v1/redoc')
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.cors_origins.split(',') if origin.strip()],
    allow_credentials=True,
    allow_methods=['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS'],
    allow_headers=['Authorization', 'Content-Type', 'Idempotency-Key', 'X-Business-ID'],
)

app.include_router(health_router)
app.include_router(auth_router, prefix='/api/v1')
app.include_router(discovery_router, prefix='/api/v1')
app.include_router(bookings_router, prefix='/api/v1')
app.include_router(waitlist_router, prefix='/api/v1')
app.include_router(perks_router, prefix='/api/v1')
app.include_router(payments_router, prefix='/api/v1')
app.include_router(admin_router, prefix='/api/v1')
app.include_router(reviews_router, prefix='/api/v1')
app.include_router(ai_router, prefix='/api/v1')
app.include_router(notifications_router, prefix='/api/v1')
app.include_router(me_router, prefix='/api/v1')
app.middleware('http')(request_context)

@app.middleware('http')
async def api_rate_limit_middleware(request: Request, call_next):
    if request.url.path.startswith('/api/v1/') and request.url.path not in {'/api/v1/openapi.json'}:
        client = request.client.host if request.client else 'unknown'
        check_rate_limit(client, request.url.path)
        authorization = request.headers.get('authorization')
        if authorization:
            user_key = hashlib.sha256(authorization.encode()).hexdigest()[:24]
            check_rate_limit(f'user:{user_key}', request.url.path)
        business_key = request.headers.get('x-business-id')
        if business_key:
            check_rate_limit(f'business:{business_key}', request.url.path)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(status_code=422, content=jsonable_encoder({'error': {'code': 'validation_error', 'message': 'Request validation failed', 'details': exc.errors()}}))


@app.exception_handler(HTTPException)
async def http_error_handler(request: Request, exc: HTTPException) -> JSONResponse:
    detail = exc.detail if isinstance(exc.detail, dict) and 'error' in exc.detail else {'error': {'code': 'http_error', 'message': str(exc.detail)}}
    return JSONResponse(status_code=exc.status_code, content=jsonable_encoder(detail), headers=exc.headers)


@app.get('/')
async def root() -> dict[str, str]:
    return {'status': 'ok', 'service': 'Bookd API'}


@app.get('/ready')
def readiness() -> dict[str, str]:
    with engine.connect() as connection:
        connection.execute(text('SELECT 1'))
    redis_client().ping()
    return {'status': 'ready'}


@app.get('/metrics')
def metrics() -> dict[str, object]:
    return {
        'service': 'bookd-api',
        'metrics': {
            'request_id': 'enabled',
            'request_latency_ms': 'response header x-response-time-ms',
            'queue': 'Redis/Celery',
            'cache': 'Redis',
        },
    }


@app.websocket('/api/v1/realtime')
async def realtime(websocket: WebSocket) -> None:
    token = websocket.query_params.get('access_token')
    business_id = websocket.query_params.get('business_id')
    if not token or not business_id:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    try:
        payload = decode_token(token)
        with SessionLocal() as db:
            user = db.get(User, payload['sub'])
            business = db.get(Business, business_id)
            if user is None or business is None or business.owner_id != user.id:
                await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
                return
    except (ValueError, KeyError):
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    await websocket.accept()
    pubsub = redis_client().pubsub()
    pubsub.subscribe(
        f'bookd:business:{business_id}:booking.created',
        f'bookd:business:{business_id}:booking.updated',
        f'bookd:business:{business_id}:booking.cancelled',
    )
    try:
        while True:
            message = await asyncio.to_thread(pubsub.get_message, ignore_subscribe_messages=True, timeout=1)
            if message and message.get('data'):
                await websocket.send_text(str(message['data']))
            try:
                await asyncio.wait_for(websocket.receive_text(), timeout=0.1)
            except asyncio.TimeoutError:
                continue
    except (WebSocketDisconnect, RuntimeError):
        pubsub.close()
