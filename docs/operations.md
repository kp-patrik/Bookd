# Operations

## Environments

Use separate PostgreSQL, Redis, signing keys, provider credentials, and object-storage buckets for development, staging, and production. Migrations are additive first: deploy new columns/indexes, dual-read/write where needed, backfill, then remove old structures in a later release.

## Queue and outbox

Write transactions insert an `outbox_events` row with the domain write. The Celery `publish_outbox` task claims pending rows with `SKIP LOCKED`, publishes them through Redis, marks successes, and retries failures with bounded exponential backoff. Notifications, reminders, waitlist matching, perk calculation, analytics rollups, and provider webhooks belong in worker tasks.

## Reliability

External-provider calls should use the `retry_with_backoff` and `CircuitBreaker` primitives in [`apps/api/app/services/external.py`](../apps/api/app/services/external.py). Provider failure must not roll back a booking; the outbox event remains available for retry.

## Observability

- Every response includes `x-request-id` and `x-response-time-ms`.
- Logs are JSON formatted.
- `/ready` checks PostgreSQL and Redis.
- `/metrics` exposes the initial metrics contract; production should replace this with Prometheus/OpenTelemetry exporters and Sentry.
- Alert on p95 latency, 5xx rate, queue depth, database saturation, cache hit rate, and booking conflict rate.

## Load-test proof

Run [`loadtests/locustfile.py`](../loadtests/locustfile.py) against a seeded environment. Record p95 latency, error rate, throughput, queue depth, and PostgreSQL/Redis usage. Do not claim the capacity targets are met until the 20-user smoke test and the full 1,500-user scenario have been run and reported.
