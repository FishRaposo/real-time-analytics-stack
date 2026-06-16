"""WebSocket /ws/live tests using the Starlette TestClient ws support."""

import time


def _event(name="click", user="u1", ts=None):
    return {
        "event_name": name,
        "user_id": user,
        "timestamp": ts if ts is not None else time.time(),
    }


def test_ws_initial_snapshot(client):
    with client.websocket_connect("/ws/live") as ws:
        snapshot = ws.receive_json()
        assert "events_received" in snapshot
        assert "unique_users" in snapshot
        assert "events_per_second" in snapshot
        assert "timestamp" in snapshot


def test_ws_snapshot_reflects_ingested_events(client):
    now = time.time()
    client.post("/events", json=_event("page_view", "u1", ts=now))
    client.post("/events", json=_event("page_view", "u2", ts=now))

    with client.websocket_connect("/ws/live") as ws:
        snapshot = ws.receive_json()
        assert snapshot["events_received"] == 2
        assert snapshot["unique_users"] == 2


def test_ws_push_on_client_message(client):
    with client.websocket_connect("/ws/live") as ws:
        ws.receive_json()  # initial snapshot
        ws.send_text("ping")
        snapshot = ws.receive_json()
        assert "events_received" in snapshot


def test_ws_reports_connection_count(client):
    with client.websocket_connect("/ws/live") as ws:
        snapshot = ws.receive_json()
        assert snapshot["connections"] >= 1
