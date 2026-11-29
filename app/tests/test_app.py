import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app as app_module  # noqa: E402


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setattr(app_module, "ADMIN_TOKEN", "test-token")
    app_module._flag_overrides.clear()
    app_module.app.config["TESTING"] = True
    return app_module.app.test_client()


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.get_json()["status"] == "ok"


def test_index_renders(client):
    r = client.get("/")
    assert r.status_code == 200
    assert b"TaskApp" in r.data
    assert r.headers["X-Content-Type-Options"] == "nosniff"


def test_create_and_list_items(client):
    r = client.post("/api/items", json={"name": "test item"})
    assert r.status_code == 201
    names = [i["name"] for i in client.get("/api/items").get_json()["items"]]
    assert "test item" in names


def test_validation(client):
    assert client.post("/api/items", json={"name": ""}).status_code == 400
    assert client.post("/api/items", json={"name": "x" * 101}).status_code == 400


def test_flag_change_requires_token(client):
    r = client.put("/api/flags/new_ui_banner", json={"enabled": True})
    assert r.status_code == 401


def test_flag_toggle_shows_banner(client):
    assert b"new-banner" not in client.get("/").data
    r = client.put("/api/flags/new_ui_banner", json={"enabled": True},
                   headers={"X-Admin-Token": "test-token"})
    assert r.status_code == 200 and r.get_json()["new_ui_banner"] is True
    assert b"new-banner" in client.get("/").data


def test_env_flag_override(client, monkeypatch):
    monkeypatch.setenv("FLAG_DARK_MODE", "true")
    assert client.get("/api/flags").get_json()["dark_mode"] is True


def test_metrics_exposed(client):
    client.get("/health")
    body = client.get("/metrics").data.decode()
    assert "http_requests_total" in body
    assert "feature_flag_enabled" in body
