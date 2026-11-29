# Experiment 5 – Monitoring with Prometheus and Grafana

**Goal:** collect metrics from the app and the host, define alert rules, and show the "golden signals" (traffic, errors, latency, saturation) on a Grafana dashboard.

```
TaskApp :5000/metrics ──┐
                        ├──► Prometheus :9090 (scrape every 5s, recording + alert rules) ──► Grafana :3000
node-exporter :9100 ────┘
```

## Instrumentation in the app (`app/app.py`, `prometheus_client`)
| Metric | Type | Labels |
|---|---|---|
| `http_requests_total` | Counter | method, endpoint, status |
| `http_request_duration_seconds` | Histogram | method, endpoint |
| `http_requests_in_flight` | Gauge | – |
| `taskapp_items_total` | Gauge | – |
| `feature_flag_enabled` | Gauge | flag |
| `taskapp_info` | Gauge | version, env |

## Configuration
- `prometheus/prometheus.yml`: scrape jobs `prometheus`, `taskapp`, `node`
- `prometheus/alert-rules.yml`: recording rules (request rate, error ratio, p95) and alerts `TaskAppDown`, `HighErrorRate` (>2%), `HighLatencyP95` (>300 ms), `HostHighCPU`
- `grafana/provisioning/`: datasource and dashboard provider, so everything is set up with no manual clicks
- `grafana/dashboards/taskapp-overview.json`: 13 panels covering up/down, RPS, error rate, p50/p95/p99, status codes, feature flags, in-flight requests, host CPU/memory, and process RSS

## Run it
```powershell
cd 05-monitoring
docker compose up -d --build
# Prometheus  http://localhost:9090  -> Status > Targets (all UP), Alerts, Graph
# Grafana     http://localhost:3000  (admin / admin) -> Dashboards > Lab 3 > TaskApp - Service Overview

# generate load (see 06-testing) so the graphs move:
docker run --rm -v "${PWD}\..\06-testing\locust:/mnt/locust" locustio/locust:2.32.4 `
  -f /mnt/locust/locustfile.py --headless -u 30 -r 5 -t 3m --host http://host.docker.internal:5000

# trigger alerts with feature flags (chaos injection):
$h = @{ "X-Admin-Token" = "change-me-lab-token" }
Invoke-RestMethod -Method Put http://localhost:5000/api/flags/simulate_latency -Headers $h -ContentType application/json -Body '{"enabled":true}'
Invoke-RestMethod -Method Put http://localhost:5000/api/flags/simulate_errors  -Headers $h -ContentType application/json -Body '{"enabled":true}'
# after ~1-2 min under load, HighLatencyP95 and HighErrorRate go Pending -> Firing
docker stop taskapp-mon    # TaskAppDown fires after 30s; then: docker start taskapp-mon
```

Useful PromQL for the Graph tab:
```
sum by (endpoint) (rate(http_requests_total[1m]))
histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket[1m])))
taskapp:error_ratio:5m
```

## Screenshots to capture
1. Prometheus **Targets** page (3 targets UP)
2. Prometheus **Graph** with a PromQL query
3. Prometheus **Alerts**: rules listed, then HighLatencyP95 *Firing*
4. Grafana dashboard under normal load
5. Grafana dashboard with latency/errors turned on (shows the spike)
