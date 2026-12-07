# Release checklist

## Quality gates

- [ ] Mobile cold start is measured on a release build and remains below 2 seconds on the target device.
- [ ] Common API endpoints meet p95 under 300 ms in a seeded staging environment.
- [ ] Booking list remains readable after an app restart without connectivity.
- [ ] Retry behavior is bounded and does not duplicate writes.
- [ ] Images use remote caching, lazy loading, and appropriately sized assets.
- [ ] Screen-reader labels, focus order, large text, color-independent status indicators, and reduced motion are verified on mobile and dashboard.
- [ ] English and Romanian strings are complete for the changed flows.
- [ ] Sentry is configured only with an environment-specific DSN; secrets are never committed.
- [ ] PostgreSQL backups and point-in-time recovery are enabled in staging/production.
- [ ] Security review findings are resolved or explicitly accepted.

## Evidence to record

Record device, OS, build identifier, API base URL, dataset size, concurrency, p50/p95/p99 latency, throughput, error rate, cache hit rate, queue depth, and database/Redis utilization. Do not describe a capacity target as met without these measurements.

## Rollback

1. Stop the new API deployment while keeping the previous image available.
2. Verify worker and beat are still consuming the outbox.
3. Roll back only additive-compatible application code first.
4. Roll back a migration only through a reviewed, explicit down migration; never delete production data as an emergency shortcut.
