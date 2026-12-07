# AI and scalability

## AI feature flags

AI endpoints live under `/api/v1/ai`:

- `GET /booking-parse?q=...` returns structured service, date, time, and location hints and always sets `requires_confirmation: true`.
- `GET /businesses/{business_id}/review-summary` summarizes recent reviews.
- `GET /business-insight` returns a plain-language operational insight for authenticated business users.

The default is `AI_ENABLED=false`. The deterministic parser and summary fallback do not send data externally and remain available when a provider is disabled or unavailable. The current adapter only accepts normalized booking text and review aggregates; it does not send account identity, phone, email, payment data, or booking notes to a provider. Provider integration should be implemented behind `ai_provider` with an explicit data-minimization contract and timeout/circuit-breaker fallback.

## Scaling plan

Bookd remains a stateless modular monolith:

- API containers hold no sessions, uploads, or durable job state.
- PostgreSQL is the source of truth; Redis is used for short-lived cache and queues.
- Discovery profile/service responses use short TTL Redis keys.
- Booking writes invalidate affected availability keys.
- The database exclusion constraint and row locks remain authoritative for booking integrity.
- Public discovery and review-summary data can be served with short HTTP cache headers/ETags at the edge.
- API containers can scale horizontally behind a managed load balancer.

Recommended production infrastructure is a managed PostgreSQL service with point-in-time recovery and a pooler, managed Redis, object storage plus CDN for media, and a container platform such as ECS/Fargate, Azure Container Apps, or Cloud Run. Read replicas and monthly partitioning of `bookings` and `perk_ledger` are planned only after query/volume measurements justify them.

The local portable stack is defined in [`docker-compose.yml`](../docker-compose.yml) and includes the API, PostgreSQL, and Redis. The API image is defined in [`apps/api/Dockerfile`](../apps/api/Dockerfile).
