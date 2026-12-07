# Phase 8 performance report

## Measured in this workspace

| Check | Result | Evidence |
|---|---:|---|
| Workspace TypeScript check | Passed | `npm run typecheck` |
| Dashboard production build | Passed, 0.747 s Vite build | `npm run build --workspace apps/dashboard` |
| Dashboard lint | Passed | `npm run lint --workspace apps/dashboard` |
| Booking-flow E2E | Passed, 1.4 s test run | `npm run test:e2e --workspace apps/dashboard` |
| API readiness and OpenAPI smoke test | Passed | FastAPI TestClient |
| API Python compilation | Passed | `python -m compileall -q app alembic` |

## Not yet measured

The following require a release build, seeded staging data, and representative hardware/network conditions:

- Mobile cold start under two seconds.
- 60 fps transitions on low-end Android and iOS devices.
- API p95 under 300 ms for discovery, availability, and booking.
- Image transfer/cache hit rate.
- 1,500 concurrent users and 50 booking attempts per second.

The Locust scenario in [`loadtests/locustfile.py`](../loadtests/locustfile.py) is the measurement entry point. Record p50/p95/p99 latency, throughput, error rate, booking-conflict correctness, queue depth, cache hit rate, and PostgreSQL/Redis utilization before declaring capacity targets met.

## Implemented safeguards

- Bookings use TanStack Query with bounded exponential retry.
- Successful booking-list responses are persisted in AsyncStorage for restart/offline reads.
- Offline and retry states are visible to users.
- `OptimizedImage` provides lazy presentation, cover sizing, loading feedback, and accessible labels.
- Reduced-motion support remains provided by the existing theme provider.
