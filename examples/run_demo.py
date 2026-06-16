"""End-to-end demo of the Real-Time Analytics Stack (offline, no API keys/DB).

Drives the FastAPI app in-process via the Starlette TestClient: ingests a batch
of synthetic events (including some error events), reads rolling 1m/5m
aggregates, registers and evaluates an alert rule, exercises a filtered
historical query, opens the ``/ws/live`` WebSocket for a live snapshot, and
replays the JSONL log — all with no database and no network.
"""

from __future__ import annotations

import os
import sys
import tempfile
import time

# Use an isolated JSONL replay log so the demo is repeatable and does not append
# to the committed data file on every run.
_tmp = tempfile.gettempdir()
os.environ.setdefault("EVENT_LOG_PATH", os.path.join(_tmp, "rtas_demo_events.jsonl"))
# Point at a throwaway file-backed SQLite DB so the demo also exercises the
# default DB-persistence path (file-backed SQLite shares state across sessions).
_db_path = os.path.join(_tmp, "rtas_demo.db")
if os.path.exists(_db_path):
    os.remove(_db_path)
if os.path.exists(os.environ["EVENT_LOG_PATH"]):
    os.remove(os.environ["EVENT_LOG_PATH"])
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_db_path}")

# Import the API as a package (``services.api.src``) so its relative imports
# resolve; the project root is added to sys.path for offline, in-tree running.
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient  # noqa: E402

from services.api.src.main import app  # noqa: E402
from services.api.src.stream import event_buffer  # noqa: E402


def main() -> int:
    event_buffer.clear()
    now = time.time()

    with TestClient(app) as client:
        print("--- Ingesting synthetic events (offline / no DB) ---")
        batch = {
            "events": [
                {"event_name": "page_view", "user_id": "user_a", "timestamp": now},
                {"event_name": "page_view", "user_id": "user_b", "timestamp": now},
                {"event_name": "button_click", "user_id": "user_a", "timestamp": now},
                {"event_name": "checkout", "user_id": "user_c", "timestamp": now},
                {"event_name": "api_error", "user_id": "user_b", "timestamp": now},
                {"event_name": "api_error", "user_id": "user_c", "timestamp": now},
            ]
        }
        resp = client.post("/events/batch", json=batch)
        print("  batch:", resp.json())

        resp = client.post(
            "/events",
            json={"event_name": "page_view", "user_id": "user_d", "timestamp": now},
        )
        print("  single:", resp.json())

        print("\n--- Rolling aggregates (1m / 5m / all-time) ---")
        agg = client.get("/query/aggregates").json()
        one_min = agg["windows"]["1m"]
        print(f"  1m count:        {one_min['count']}")
        print(f"  1m unique users: {one_min['unique_users']}")
        print(f"  1m error rate:   {one_min['error_rate']:.2%}")
        print(f"  1m events/sec:   {one_min['events_per_second']}")
        print(f"  all-time total:  {agg['all_time']['total_events']}")
        print(f"  by event type:   {agg['all_time']['by_event_type']}")

        print("\n--- Registering an alert rule (error_rate > 0.1) ---")
        rule = client.post(
            "/alerts",
            json={
                "name": "Demo error spike",
                "metric": "error_rate",
                "threshold": 0.1,
                "window_seconds": 60,
            },
        ).json()
        print("  created:", rule["rule"]["name"], rule["rule"]["id"][:8])

        alerts = client.get("/alerts").json()
        print(f"  active alerts now: {len(alerts['active'])}")
        for a in alerts["active"]:
            print(f"    [{a['severity']}] {a['message']}")

        print("\n--- Filtered historical query (page_view) ---")
        pv = client.get("/query/events/page_view").json()
        print(f"  page_view count: {pv['count']}")

        print("\n--- WebSocket live snapshot (/ws/live) ---")
        with client.websocket_connect("/ws/live") as ws:
            snapshot = ws.receive_json()
            print(f"  events_received: {snapshot['events_received']}")
            print(f"  unique_users:    {snapshot['unique_users']}")
            print(f"  events_per_sec:  {snapshot['events_per_second']}")

        print("\n--- Replay from JSONL log ---")
        replayed = client.post("/replay", json={}).json()
        print("  replay:", replayed)

        print("\n--- Health ---")
        print("  health:", client.get("/health").json())

    print("\nDemo complete.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
