# Bookd API

The FastAPI application exposes versioned REST endpoints under `/api/v1`.

- OpenAPI JSON: `/api/v1/openapi.json`
- Swagger UI: `/api/v1/docs`
- ReDoc: `/api/v1/redoc`

All API errors use:

```json
{
  "error": {
    "code": "validation_error",
    "message": "Request validation failed",
    "details": []
  }
}
```

The API uses bearer access tokens and refresh tokens. Booking creation accepts an `idempotency_key`; repeated requests with the same key return the original booking. Held bookings expire after five minutes and PostgreSQL prevents overlapping held, pending, and confirmed bookings for the same specialist.

Perks are configured with `/api/v1/perks/rules`. Rules support `booking_completed`, `review_created`, and `referral_completed` events, JSON conditions such as `points_per_currency`, `early_booking_days`, `early_booking_multiplier`, `off_peak_start`, `off_peak_end`, `off_peak_bonus`, `streak_length`, and `streak_bonus`, plus per-customer and per-business daily point caps. Points are written only after completion, with an idempotent award key; cancellation and no-show transitions append reversal entries.

Celery task entry points are in [`apps/api/app/jobs.py`](../apps/api/app/jobs.py). Run a worker and beat scheduler against Redis when deploying background processing:

```powershell
celery -A app.jobs.celery_app worker --loglevel=INFO
celery -A app.jobs.celery_app beat --loglevel=INFO
```
