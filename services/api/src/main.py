"""FastAPI application for the Real-Time Analytics Stack.

Offline-first: boots and serves with no database (in-memory event store + JSONL
replay log) and no API keys. When a database is reachable, events also persist to
the ``events`` table via the ``db_available`` probe in ``db.py``. Wires
shared_core request-logging + Prometheus metrics middleware and exposes every
endpoint a live dashboard would consume: ingest, batch ingest, rolling
aggregates, filtered historical queries, alert rules, replay, and a ``/ws/live``
WebSocket broadcast.
"""

from __future__ import annotations

import time
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from shared_core.errors import BaseApplicationError, application_error_handler
from shared_core.logging import RequestLoggingMiddleware, setup_logging
from shared_core.metrics import MetricsMiddleware, MetricsRegistry, metrics_endpoint
from shared_core.redis import RedisManager

from . import db as db_module
from .alerts import AlertRule, alert_manager, seed_default_rules
from .config import AppConfig
from .persistence import FileEventStore, InMemoryEventStore
from .schemas import AlertRulePayload, BatchEventPayload, EventPayload, ReplayRequest
from .stream import event_buffer, ws_manager

config = AppConfig()
setup_logging(level=config.LOG_LEVEL, service_name=config.APP_NAME)

# Durable JSONL replay log (always written, regardless of primary store).
file_store = FileEventStore(config.EVENT_LOG_PATH)

# Primary persistence store: in-memory fallback by default, swapped for a
# DB-backed store on startup if a database is reachable. Tests patch this.
store: object = InMemoryEventStore()

# Built lazily so importing the app never requires a DB driver. Tests patch it.
db_manager: object = None
redis_manager = RedisManager(config.REDIS_URL)
metrics_registry = MetricsRegistry(config.APP_NAME)

seed_default_rules(alert_manager)


def _ingest(event: dict) -> dict:
    """Core ingest path: buffer, persist (primary + JSONL), and check alerts."""
    event_buffer.push(event)
    store.append(event)  # type: ignore[attr-defined]
    if store is not file_store:
        file_store.append(event)
    alert_manager.evaluate(event_buffer.events)
    return event


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Probe the database on startup and select the persistence backend."""
    global store, db_manager
    db_module.check_db()
    if db_module.db_available:
        db_manager = db_module.db_manager
        store = db_module.build_store()
    yield


app = FastAPI(
    title=config.APP_NAME,
    version="1.0.0",
    description=(
        "Real-time event ingestion, rolling-window aggregation, alert rules, "
        "WebSocket live-streaming, and filtered historical queries."
    ),
    lifespan=lifespan,
)

app.add_exception_handler(BaseApplicationError, application_error_handler)
app.add_middleware(MetricsMiddleware, registry=metrics_registry)
app.add_middleware(RequestLoggingMiddleware)


# --------------------------------------------------------------------------- #
# Ingestion
# --------------------------------------------------------------------------- #
@app.post("/events")
def post_event(payload: EventPayload):
    """Ingest a single analytics event."""
    event = _ingest(payload.to_event())
    return {"status": "event_ingested", "event": event["event_name"]}


@app.post("/events/batch")
def post_events_batch(payload: BatchEventPayload):
    """Ingest a batch of analytics events in one request."""
    for item in payload.events:
        _ingest(item.to_event())
    return {"status": "batch_ingested", "count": len(payload.events)}


# --------------------------------------------------------------------------- #
# Query
# --------------------------------------------------------------------------- #
@app.get("/query/aggregates")
def query_aggregates():
    """Rolling 1m/5m windows plus an all-time summary."""
    return event_buffer.get_rolling()


@app.get("/query/recent")
def query_recent(limit: int = Query(default=100, ge=1, le=1000)):
    """Return the last N events from the live ring buffer."""
    return {"events": event_buffer.get_recent(limit)}


@app.get("/query/events/{event_name}")
def query_by_type(
    event_name: str,
    user_id: Optional[str] = Query(default=None),
    start: Optional[float] = Query(
        default=None, description="Epoch seconds (inclusive)"
    ),
    end: Optional[float] = Query(default=None, description="Epoch seconds (inclusive)"),
    limit: int = Query(default=1000, ge=1, le=10000),
    source: str = Query(default="buffer", description="buffer or store"),
):
    """Filtered historical query for a single event type.

    ``source=buffer`` (default) scans the in-memory ring buffer for live reads;
    ``source=store`` scans the active persistence store (DB or JSONL) for full
    history beyond the buffer window.
    """
    if source == "store":
        events = store.query(  # type: ignore[attr-defined]
            event_name=event_name,
            user_id=user_id,
            start=start,
            end=end,
            limit=limit,
        )
    else:
        from .query import filter_buffer

        events = filter_buffer(
            event_name=event_name,
            user_id=user_id,
            start=start,
            end=end,
            limit=limit,
        )
    return {"event_name": event_name, "count": len(events), "events": events}


# --------------------------------------------------------------------------- #
# Alerts
# --------------------------------------------------------------------------- #
@app.get("/alerts")
def get_alerts(limit: int = Query(default=100, ge=1, le=500)):
    """Return registered alert rules plus recently fired alerts."""
    return {
        "rules": alert_manager.list_rules(),
        "recent_alerts": alert_manager.recent_alerts(limit),
        # Read-only peek: polling this endpoint must not record history.
        "active": alert_manager.peek(event_buffer.events),
    }


@app.post("/alerts")
def create_alert(payload: AlertRulePayload):
    """Register a new alert rule."""
    rule = alert_manager.add_rule(
        AlertRule(
            name=payload.name,
            metric=payload.metric,
            threshold=payload.threshold,
            window_seconds=payload.window_seconds,
            event_name=payload.event_name,
            comparison=payload.comparison,
        )
    )
    return {"status": "rule_created", "rule": rule.to_dict()}


# --------------------------------------------------------------------------- #
# Replay
# --------------------------------------------------------------------------- #
@app.post("/replay")
def replay(payload: ReplayRequest | None = None):
    """Re-hydrate the in-memory buffer from the durable JSONL replay log."""
    from .schemas import validate_event

    payload = payload or ReplayRequest()
    events = file_store.read_all()
    if payload.limit is not None:
        events = events[-payload.limit :]

    event_buffer.clear()
    replayed = 0
    skipped = 0
    for raw in events:
        try:
            event = validate_event(raw)
        except BaseApplicationError:
            skipped += 1
            continue
        event_buffer.push(event)
        replayed += 1
    return {"status": "replayed", "replayed": replayed, "skipped": skipped}


# --------------------------------------------------------------------------- #
# WebSocket live broadcast
# --------------------------------------------------------------------------- #
@app.websocket("/ws/live")
async def live_dashboard_ws(websocket: WebSocket):
    """Live dashboard channel. Any client message triggers a snapshot push."""
    await websocket.accept()
    await ws_manager.add(websocket)
    try:
        # Send an initial snapshot immediately so clients render without polling.
        await websocket.send_json(_live_snapshot())
        while True:
            await websocket.receive_text()
            await websocket.send_json(_live_snapshot())
    except WebSocketDisconnect:
        pass
    finally:
        await ws_manager.remove(websocket)


def _live_snapshot() -> dict:
    """Compute the live dashboard payload pushed over the WebSocket."""
    rolling = event_buffer.get_rolling()
    one_minute = rolling["windows"]["1m"]
    summary = rolling["all_time"]
    return {
        "events_received": summary["total_events"],
        "unique_users": summary["unique_users"],
        "events_last_1m": one_minute["count"],
        "events_per_second": one_minute["events_per_second"],
        "error_rate_1m": one_minute["error_rate"],
        "by_event_type": summary["by_event_type"],
        "connections": ws_manager.connection_count,
        "timestamp": time.time(),
    }


# --------------------------------------------------------------------------- #
# Observability
# --------------------------------------------------------------------------- #
@app.get("/metrics")
async def get_metrics():
    """Expose HTTP request metrics in Prometheus text format."""
    handler = metrics_endpoint(metrics_registry)
    return await handler()


@app.get("/health")
def health_check():
    """Service health, probing database and Redis connectivity.

    In offline mode (no database manager) reports the database as offline and
    the service as degraded rather than failing — it still serves from the
    in-memory store + JSONL log.
    """
    if db_manager is None:
        try:
            redis_healthy = redis_manager.ping()
        except Exception:
            redis_healthy = False
        return {
            "status": "degraded",
            "service": config.APP_NAME,
            "dependencies": {
                "database": "offline",
                "redis": "online" if redis_healthy else "offline",
            },
        }
    from shared_core.health import check_health

    return check_health(db_manager, redis_manager, config.APP_NAME)


def main():  # pragma: no cover - manual entrypoint
    """Run the development server."""
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)


if __name__ == "__main__":  # pragma: no cover
    main()
