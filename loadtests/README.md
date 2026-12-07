# Load tests

The Locust scenario covers browsing, natural-language parsing, readiness, protected reads, and concurrent booking attempts. It is intentionally a small Phase 1 smoke workload; it does not claim capacity until it is run against a seeded environment.

```powershell
pip install locust
locust -f loadtests/locustfile.py --headless -u 20 -r 5 -t 2m
```

Record p50/p95/p99 latency, error rate, throughput, and database/Redis resource usage. The target workload for the full Phase 8 run is 1,500 concurrent users, 300 requests per second peak, and 50 booking attempts per second.
