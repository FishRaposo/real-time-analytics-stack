"""API endpoint tests: every endpoint, success + error paths.

All offline — the ``client`` fixture (see conftest) runs the app with no
database, no Redis, and an isolated in-memory store + JSONL log.
"""

import time


def _event(name="click", user="u1", ts=None):
    return {
        "event_name": name,
        "user_id": user,
        "timestamp": ts if ts is not None else time.time(),
    }


# --------------------------------------------------------------------------- #
# POST /events
# --------------------------------------------------------------------------- #
def test_post_event_success(client):
    resp = client.post("/events", json=_event("page_view", "u1"))
    assert resp.status_code == 200
    assert resp.json() == {"status": "event_ingested", "event": "page_view"}


def test_post_event_validation_error(client):
    resp = client.post("/events", json={"event_name": "", "user_id": ""})
    assert resp.status_code == 422  # pydantic request-model rejection


def test_post_event_blocks_pii(client):
    resp = client.post(
        "/events",
        json={
            "event_name": "login",
            "user_id": "u",
            "properties": {"password": "secret"},
        },
    )
    assert resp.status_code == 422


# --------------------------------------------------------------------------- #
# POST /events/batch
# --------------------------------------------------------------------------- #
def test_post_batch_success(client):
    resp = client.post(
        "/events/batch",
        json={"events": [_event("a", "u1"), _event("b", "u2"), _event("a", "u1")]},
    )
    assert resp.status_code == 200
    assert resp.json() == {"status": "batch_ingested", "count": 3}


def test_post_batch_empty_rejected(client):
    resp = client.post("/events/batch", json={"events": []})
    assert resp.status_code == 422


# --------------------------------------------------------------------------- #
# GET /query/aggregates
# --------------------------------------------------------------------------- #
def test_query_aggregates(client):
    client.post("/events", json=_event("a", "u1"))
    client.post("/events", json=_event("a", "u2"))
    resp = client.get("/query/aggregates")
    assert resp.status_code == 200
    body = resp.json()
    assert "windows" in body and "1m" in body["windows"]
    assert body["all_time"]["total_events"] == 2
    assert body["all_time"]["unique_users"] == 2


# --------------------------------------------------------------------------- #
# GET /query/recent
# --------------------------------------------------------------------------- #
def test_query_recent(client):
    for i in range(5):
        client.post("/events", json=_event("e", f"u{i}"))
    resp = client.get("/query/recent?limit=3")
    assert resp.status_code == 200
    assert len(resp.json()["events"]) == 3


def test_query_recent_limit_validation(client):
    resp = client.get("/query/recent?limit=0")
    assert resp.status_code == 422


# --------------------------------------------------------------------------- #
# GET /query/events/{event_name}
# --------------------------------------------------------------------------- #
def test_query_by_type_buffer(client):
    client.post("/events", json=_event("page_view", "u1", ts=100))
    client.post("/events", json=_event("page_view", "u2", ts=200))
    client.post("/events", json=_event("click", "u1", ts=150))
    resp = client.get("/query/events/page_view")
    assert resp.status_code == 200
    body = resp.json()
    assert body["count"] == 2
    assert body["event_name"] == "page_view"


def test_query_by_type_with_filters(client):
    client.post("/events", json=_event("page_view", "u1", ts=100))
    client.post("/events", json=_event("page_view", "u1", ts=300))
    client.post("/events", json=_event("page_view", "u2", ts=200))
    # Filter by user and time range.
    resp = client.get("/query/events/page_view?user_id=u1&start=150&end=400")
    assert resp.status_code == 200
    assert resp.json()["count"] == 1


def test_query_by_type_from_store(client):
    client.post("/events", json=_event("checkout", "u1", ts=100))
    resp = client.get("/query/events/checkout?source=store")
    assert resp.status_code == 200
    assert resp.json()["count"] == 1


# --------------------------------------------------------------------------- #
# Alerts
# --------------------------------------------------------------------------- #
def test_get_alerts_returns_rules(client):
    resp = client.get("/alerts")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["rules"]) >= 2  # seeded defaults
    assert "recent_alerts" in body
    assert "active" in body


def test_create_alert_rule(client):
    resp = client.post(
        "/alerts",
        json={
            "name": "spike",
            "metric": "event_count",
            "threshold": 2,
            "window_seconds": 60,
        },
    )
    assert resp.status_code == 200
    rule = resp.json()["rule"]
    assert rule["name"] == "spike"
    assert "id" in rule


def test_create_alert_rule_invalid_metric(client):
    resp = client.post("/alerts", json={"name": "x", "metric": "nope", "threshold": 1})
    assert resp.status_code == 422


def test_alert_fires_on_error_spike(client):
    # Default rule: error_rate > 0.25 over 60s. Push mostly errors.
    now = time.time()
    for _ in range(4):
        client.post("/events", json=_event("api_error", "u1", ts=now))
    client.post("/events", json=_event("ok", "u2", ts=now))
    resp = client.get("/alerts")
    active = resp.json()["active"]
    assert any(a["metric"] == "error_rate" for a in active)


def test_get_alerts_polling_does_not_inflate_recent_alerts(client):
    # Trigger a firing condition via ingest, which records history once. Then
    # poll GET /alerts repeatedly; the read path must NOT append duplicates, so
    # recent_alerts stays at whatever ingest recorded.
    now = time.time()
    for _ in range(4):
        client.post("/events", json=_event("api_error", "u1", ts=now))
    client.post("/events", json=_event("ok", "u2", ts=now))

    baseline = len(client.get("/alerts").json()["recent_alerts"])
    for _ in range(5):
        body = client.get("/alerts").json()
        assert any(a["metric"] == "error_rate" for a in body["active"])
    # Polling the read endpoint did not grow history.
    assert len(client.get("/alerts").json()["recent_alerts"]) == baseline


# --------------------------------------------------------------------------- #
# POST /replay
# --------------------------------------------------------------------------- #
def test_replay_rehydrates_buffer(client):
    now = time.time()
    for i in range(3):
        client.post("/events", json=_event("e", f"u{i}", ts=now))
    # Replay should clear and rebuild the buffer from the JSONL log.
    resp = client.post("/replay", json={})
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "replayed"
    assert body["replayed"] == 3
    assert body["skipped"] == 0


def test_replay_with_limit(client):
    now = time.time()
    for i in range(5):
        client.post("/events", json=_event("e", f"u{i}", ts=now))
    resp = client.post("/replay", json={"limit": 2})
    assert resp.json()["replayed"] == 2


def test_replay_empty_log(client):
    resp = client.post("/replay", json={})
    assert resp.status_code == 200
    assert resp.json()["replayed"] == 0


# --------------------------------------------------------------------------- #
# Observability
# --------------------------------------------------------------------------- #
def test_metrics_endpoint(client):
    client.post("/events", json=_event("e", "u"))
    resp = client.get("/metrics")
    assert resp.status_code == 200
    assert "http_requests_total" in resp.text


def test_health_offline_degraded(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "degraded"
    assert body["dependencies"]["database"] == "offline"
    assert body["service"] == "real-time-analytics-stack"
