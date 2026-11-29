import json
import sys

DS = {"type": "prometheus", "uid": "prometheus"}
panels = []
pid = 0


def panel(title, kind, exprs, x, y, w, h, unit=None, legend=None, extra=None):
    global pid
    pid += 1
    targets = []
    for i, e in enumerate(exprs):
        expr, leg = e if isinstance(e, tuple) else (e, legend)
        t = {"datasource": DS, "expr": expr, "refId": chr(65 + i)}
        if leg:
            t["legendFormat"] = leg
        targets.append(t)
    p = {
        "id": pid, "title": title, "type": kind, "datasource": DS,
        "gridPos": {"x": x, "y": y, "w": w, "h": h},
        "targets": targets,
        "fieldConfig": {"defaults": {}, "overrides": []},
        "options": {},
    }
    if unit:
        p["fieldConfig"]["defaults"]["unit"] = unit
    if extra:
        for k, v in extra.items():
            if k == "defaults":
                p["fieldConfig"]["defaults"].update(v)
            else:
                p[k] = v
    panels.append(p)


thr = lambda steps: {"thresholds": {"mode": "absolute", "steps": steps}}
stat_opts = {"options": {"reduceOptions": {"calcs": ["lastNotNull"]}, "colorMode": "background", "graphMode": "area"}}

# Row 1 - golden signals as stats
panel("Target up", "stat", ['up{job="taskapp"}'], 0, 0, 4, 4, extra={
    **stat_opts,
    "defaults": {**thr([{"color": "red", "value": None}, {"color": "green", "value": 1}]),
                 "mappings": [{"type": "value", "options": {"0": {"text": "DOWN"}, "1": {"text": "UP"}}}]}})
panel("Requests / sec", "stat", ["sum(rate(http_requests_total[1m]))"], 4, 0, 5, 4, unit="reqps", extra=stat_opts)
panel("Error rate (5xx)", "stat",
      ['(sum(rate(http_requests_total{status=~"5.."}[1m])) or vector(0)) / clamp_min(sum(rate(http_requests_total[1m])), 1e-9)'],
      9, 0, 5, 4, unit="percentunit", extra={**stat_opts, "defaults": thr(
          [{"color": "green", "value": None}, {"color": "orange", "value": 0.01}, {"color": "red", "value": 0.02}])})
panel("p95 latency", "stat",
      ["histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket[1m])))"],
      14, 0, 5, 4, unit="s", extra={**stat_opts, "defaults": thr(
          [{"color": "green", "value": None}, {"color": "orange", "value": 0.2}, {"color": "red", "value": 0.3}])})
panel("Items stored", "stat", ["taskapp_items_total"], 19, 0, 5, 4, extra={**stat_opts, "defaults": thr([{"color": "blue", "value": None}])})

# Row 2 - traffic & latency
panel("Request rate by endpoint", "timeseries",
      ["sum by (endpoint) (rate(http_requests_total[1m]))"], 0, 4, 12, 8, unit="reqps", legend="{{endpoint}}")
panel("Latency percentiles", "timeseries", [
    ("histogram_quantile(0.50, sum by (le) (rate(http_request_duration_seconds_bucket[1m])))", "p50"),
    ("histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket[1m])))", "p95"),
    ("histogram_quantile(0.99, sum by (le) (rate(http_request_duration_seconds_bucket[1m])))", "p99"),
], 12, 4, 12, 8, unit="s")

# Row 3 - status codes & flags
panel("Responses by status code", "timeseries",
      ["sum by (status) (rate(http_requests_total[1m]))"], 0, 12, 12, 8, unit="reqps", legend="{{status}}",
      extra={"defaults": {"custom": {"stacking": {"mode": "normal"}, "fillOpacity": 30}}})
panel("Feature flags", "stat", ["feature_flag_enabled"], 12, 12, 6, 8, legend="{{flag}}", extra={
    "options": {"reduceOptions": {"calcs": ["lastNotNull"]}, "colorMode": "background", "textMode": "value_and_name"},
    "defaults": {**thr([{"color": "gray", "value": None}, {"color": "green", "value": 1}]),
                 "mappings": [{"type": "value", "options": {"0": {"text": "OFF"}, "1": {"text": "ON"}}}]}})
panel("In-flight requests", "timeseries", ["http_requests_in_flight"], 18, 12, 6, 8, legend="in flight")

# Row 4 - host
panel("Host CPU usage", "timeseries",
      ['100 - (avg(rate(node_cpu_seconds_total{mode="idle"}[1m])) * 100)'], 0, 20, 8, 7, unit="percent", legend="cpu %")
panel("Host memory used", "timeseries",
      ["(1 - node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes) * 100"], 8, 20, 8, 7, unit="percent",
      legend="mem %")
panel("App process memory", "timeseries",
      ['process_resident_memory_bytes{job="taskapp"}'], 16, 20, 8, 7, unit="bytes", legend="RSS")

dashboard = {
    "uid": "taskapp-overview",
    "title": "TaskApp - Service Overview",
    "tags": ["lab3", "taskapp", "golden-signals"],
    "timezone": "browser",
    "schemaVersion": 39,
    "version": 1,
    "refresh": "5s",
    "time": {"from": "now-15m", "to": "now"},
    "panels": panels,
    "templating": {"list": []},
    "annotations": {"list": []},
}
with open(sys.argv[1], "w", encoding="utf-8") as fh:
    json.dump(dashboard, fh, indent=2)
print(f"wrote {len(panels)} panels")

