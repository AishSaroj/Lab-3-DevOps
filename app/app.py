"""TaskApp - a small Flask service used as the target application for Lab 3.

It exposes:
  * a web UI (/) used by the Selenium tests
  * a JSON API (/api/items) used by the load tests
  * Prometheus metrics (/metrics) scraped by Prometheus
  * structured JSON logs (stdout + optional file) shipped to ELK
  * feature flags (/api/flags) read from flags.json and env overrides
"""
import json
import logging
import os
import random
import threading
import time
import uuid
from datetime import datetime, timezone

from flask import Flask, Response, g, jsonify, render_template, request
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest

APP_NAME = "taskapp"
APP_VERSION = os.getenv("APP_VERSION", "1.0.0")
APP_ENV = os.getenv("APP_ENV", "dev")
FLAGS_FILE = os.getenv("FLAGS_FILE", os.path.join(os.path.dirname(os.path.abspath(__file__)), "flags.json"))
LOG_FILE = os.getenv("LOG_FILE")  # e.g. /var/log/taskapp/app.log (used by Filebeat)
ADMIN_TOKEN = os.getenv("ADMIN_TOKEN")  # required to change flags at runtime; never hard-coded
INSTANCE = os.getenv("HOSTNAME", "local")


# --------------------------------------------------------------------------- logging
class JsonFormatter(logging.Formatter):
    def format(self, record):
        payload = {
            "@timestamp": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "service": APP_NAME,
            "version": APP_VERSION,
            "env": APP_ENV,
            "instance": INSTANCE,
        }
        payload.update(getattr(record, "fields", {}))
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload)


def build_logger():
    logger = logging.getLogger(APP_NAME)
    logger.setLevel(os.getenv("LOG_LEVEL", "INFO"))
    logger.handlers.clear()
    stream = logging.StreamHandler()
    stream.setFormatter(JsonFormatter())
    logger.addHandler(stream)
    if LOG_FILE:
        os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
        fh = logging.FileHandler(LOG_FILE)
        fh.setFormatter(JsonFormatter())
        logger.addHandler(fh)
    logger.propagate = False
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    return logger


log = build_logger()


def log_event(level, message, **fields):
    log.log(level, message, extra={"fields": fields})


# --------------------------------------------------------------------------- metrics
REQUESTS = Counter("http_requests_total", "Total HTTP requests", ["method", "endpoint", "status"])
LATENCY = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency",
    ["method", "endpoint"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5),
)
IN_FLIGHT = Gauge("http_requests_in_flight", "Requests currently being served")
ITEMS = Gauge("taskapp_items_total", "Number of items stored")
FLAG_GAUGE = Gauge("feature_flag_enabled", "1 if the feature flag is enabled", ["flag"])
APP_INFO = Gauge("taskapp_info", "Application info", ["version", "env"])
APP_INFO.labels(APP_VERSION, APP_ENV).set(1)


# --------------------------------------------------------------------------- feature flags
DEFAULT_FLAGS = {
    "new_ui_banner": False,      # shows the new promotional banner in the UI
    "dark_mode": False,          # switches the UI theme
    "simulate_latency": False,   # adds 50-400 ms random delay to API calls
    "simulate_errors": False,    # 5% of API calls return HTTP 500
}
_flag_overrides = {}
_flag_lock = threading.Lock()


def _env_bool(value):
    return str(value).strip().lower() in ("1", "true", "yes", "on")


def get_flags():
    """Resolution order: defaults < flags.json < FLAG_<NAME> env vars < runtime API overrides."""
    flags = dict(DEFAULT_FLAGS)
    try:
        with open(FLAGS_FILE, encoding="utf-8") as fh:
            flags.update({k: bool(v) for k, v in json.load(fh).items() if k in DEFAULT_FLAGS})
    except (OSError, ValueError):
        pass
    for name in DEFAULT_FLAGS:
        env_val = os.getenv(f"FLAG_{name.upper()}")
        if env_val is not None:
            flags[name] = _env_bool(env_val)
    with _flag_lock:
        flags.update(_flag_overrides)
    for name, enabled in flags.items():
        FLAG_GAUGE.labels(name).set(1 if enabled else 0)
    return flags


# --------------------------------------------------------------------------- app
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024

_items = [{"id": 1, "name": "Write Ansible playbook"}, {"id": 2, "name": "Apply Terraform plan"}]
_items_lock = threading.Lock()
ITEMS.set(len(_items))


@app.before_request
def _start_timer():
    g.start = time.perf_counter()
    g.request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    IN_FLIGHT.inc()


@app.after_request
def _record(response):
    endpoint = request.url_rule.rule if request.url_rule else "unmatched"
    elapsed = time.perf_counter() - g.get("start", time.perf_counter())
    if endpoint != "/metrics":
        REQUESTS.labels(request.method, endpoint, str(response.status_code)).inc()
        LATENCY.labels(request.method, endpoint).observe(elapsed)
        level = logging.ERROR if response.status_code >= 500 else (
            logging.WARNING if response.status_code >= 400 else logging.INFO)
        log_event(level, "request completed",
                  request_id=g.get("request_id"), method=request.method, path=request.path,
                  endpoint=endpoint, status=response.status_code,
                  duration_ms=round(elapsed * 1000, 2),
                  client_ip=request.headers.get("X-Forwarded-For", request.remote_addr),
                  user_agent=request.headers.get("User-Agent", ""))
    response.headers["X-Request-ID"] = g.get("request_id", "")
    # basic security headers
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'"
    return response


@app.teardown_request
def _done(_exc):
    IN_FLIGHT.dec()


def _chaos(flags):
    if flags["simulate_latency"]:
        # random is fine here: it only injects test latency, nothing security-related
        time.sleep(random.uniform(0.05, 0.4))  # nosec B311
    if flags["simulate_errors"] and random.random() < 0.05:  # nosec B311
        log_event(logging.ERROR, "simulated failure injected by feature flag")
        return jsonify(error="simulated failure"), 500
    return None


@app.get("/")
def index():
    flags = get_flags()
    with _items_lock:
        items = list(_items)
    return render_template("index.html", items=items, flags=flags, version=APP_VERSION, instance=INSTANCE)


@app.get("/health")
def health():
    return jsonify(status="ok", service=APP_NAME, version=APP_VERSION, instance=INSTANCE)


@app.get("/api/items")
def list_items():
    flags = get_flags()
    failure = _chaos(flags)
    if failure:
        return failure
    with _items_lock:
        return jsonify(items=list(_items), count=len(_items))


@app.post("/api/items")
def add_item():
    flags = get_flags()
    failure = _chaos(flags)
    if failure:
        return failure
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    if not name or len(name) > 100:
        log_event(logging.WARNING, "validation failed", reason="name must be 1-100 chars")
        return jsonify(error="name must be 1-100 characters"), 400
    with _items_lock:
        item = {"id": max((i["id"] for i in _items), default=0) + 1, "name": name}
        _items.append(item)
        if len(_items) > 500:  # keep memory bounded during load tests
            del _items[2:-250]
        ITEMS.set(len(_items))
    log_event(logging.INFO, "item created", item_id=item["id"])
    return jsonify(item), 201


@app.delete("/api/items/<int:item_id>")
def delete_item(item_id):
    with _items_lock:
        before = len(_items)
        _items[:] = [i for i in _items if i["id"] != item_id]
        ITEMS.set(len(_items))
        found = len(_items) != before
    return (jsonify(deleted=item_id), 200) if found else (jsonify(error="not found"), 404)


@app.get("/api/flags")
def list_flags():
    return jsonify(get_flags())


@app.put("/api/flags/<name>")
def set_flag(name):
    if not ADMIN_TOKEN or request.headers.get("X-Admin-Token") != ADMIN_TOKEN:
        log_event(logging.WARNING, "unauthorised flag change attempt", flag=name)
        return jsonify(error="unauthorised"), 401
    if name not in DEFAULT_FLAGS:
        return jsonify(error="unknown flag"), 404
    data = request.get_json(silent=True) or {}
    if not isinstance(data.get("enabled"), bool):
        return jsonify(error="body must be {\"enabled\": true|false}"), 400
    with _flag_lock:
        _flag_overrides[name] = data["enabled"]
    log_event(logging.INFO, "feature flag changed", flag=name, enabled=data["enabled"])
    return jsonify(get_flags())


@app.get("/metrics")
def metrics():
    get_flags()  # refresh flag gauges
    return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)


if __name__ == "__main__":
    log_event(logging.INFO, "starting taskapp", port=5000)
    # dev server only; containers use gunicorn. Bind address configurable, defaults to localhost.
    app.run(host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "5000")))
