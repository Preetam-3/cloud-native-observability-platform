# Incident runbook: demo observability stack

Scope: local Docker Compose lab. Do not run fault injection in a shared or production environment.

## Baseline

```bash
docker compose up -d --build
python3 scripts/smoke_test.py
```

The smoke test checks HTTP readiness for the seven services and verifies that Prometheus sees a healthy Collector scrape target. This is not an end-to-end telemetry delivery test. Before injecting faults, send several requests to `/api/orders` and confirm that `app_http_requests_total` appears in Prometheus (allow for the SDK export and scrape intervals).

## Collector scrape failure

| Item | Details |
|---|---|
| Alert | `CollectorScrapeDown` (critical) |
| Trigger | `up{job="otel-collector"} == 0` for 30s |
| Impact | Prometheus cannot scrape the Collector; application metrics may become stale |

1. Check Prometheus **Status → Targets** (`http://localhost:9090/targets`) for the scrape error.
2. Run `docker compose ps` and `docker compose logs --tail=100 otel-collector`.
3. Check whether the Collector is running and the configured scrape address is `otel-collector:8889`.
4. Restore the Collector with `docker compose up -d otel-collector` if it was stopped. If configuration is invalid, fix it before restarting.
5. Verify `up{job="otel-collector"}` returns 1 and run the smoke test again. Verify fresh application metrics separately.

To reproduce in the lab:

```bash
docker compose stop otel-collector
# Wait for a failed scrape and the 30s pending period.
# Inspect Prometheus /alerts and Alertmanager before restoring.
docker compose up -d otel-collector
python3 scripts/smoke_test.py
```

`up == 0` means a configured target failed a scrape; missing target configuration is a different failure mode. The alert does not guarantee logs and traces are being delivered.

## Application latency and errors

1. Check `HighLatency` / `HighErrorRate` and the Golden Signals dashboard.
2. In Loki, query `{service="demo-app"} |= "Connection pool exhausted"`.
3. Open a matching trace ID in Tempo and compare the request with its `db.query.orders` child span.
4. In this lab, disable the injected latency and recreate the app:

   ```bash
   SIMULATE_DB_LATENCY=false SIMULATE_MEMORY_LEAK=false docker compose up -d --force-recreate demo-app
   ```

5. Replay clean requests and confirm P95 and 5xx rate return to baseline. The rolling 2-minute query window can take time to clear; Alertmanager delivery has its own grouping delay.

## Evidence checklist

Record the observed alert state, timestamps, relevant PromQL/LogQL queries, trace ID (if available), mitigation command, and recovery evidence. Do not infer log or trace health solely from HTTP readiness. No new incident results are asserted by this runbook.
