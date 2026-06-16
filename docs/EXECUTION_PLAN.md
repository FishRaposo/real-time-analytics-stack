# Execution Plan — Real-Time Analytics Stack

What was built to take this project from a ~65% scaffold to a fully-implemented,
tested, documented state, and how to verify it. Offline-first throughout: no
database, Redis, API keys, or network required to run or test.

---

## 1. Starting point

The scaffold had: a single `POST /events` route, a basic `EventBuffer` +
`WebSocketManager`, a `FileEventStore` (JSONL), a Celery template task, an
all-time aggregates helper, and two endpoint tests. No DB persistence, no rolling
windows, no alerts, no batch/replay/filtered queries, no metrics, and docs that
described a planned (not implemented) system.

## 2. What was implemented

### Core modules (stubs → real)

| Module | Change |
|--------|--------|
| `schemas.py` (new) | Typed `EventPayload`/`BatchEventPayload`/`AlertRulePayload`/`ReplayRequest`; PII blocklist; `validate_event()` for the replay path. |
| `models.py` (new) | SQLAlchemy `Event` model via `shared_core.database` Base + mixins. |
| `persistence.py` | Added `InMemoryEventStore` and `DatabaseEventStore` alongside the kept `FileEventStore`; unified `EventStore` interface with filtered `query()`; JSONL reader now skips corrupt lines. |
| `db.py` (new) | 2-second connect probe → DB-or-in-memory store selection; lazy driver import. |
| `aggregator.py` (new) | Pure rolling-window engine (1m/5m + all-time); deterministic, golden-testable. |
| `alerts.py` (new) | `AlertRule` + `AlertManager`; rules over windowed metrics; seeded defaults. |
| `stream.py` | Hardened `EventBuffer` (returns event, `get_rolling`, `clear`); `WebSocketManager` prunes dead sockets and reports counts. |
| `query.py` | Buffer queries + `filter_buffer()` (event type / user / time range). |
| `worker.py` | Real Celery app via `shared_core.tasks.create_celery_app`; aggregation + alert tasks; beat schedule; importable with no broker. |
| `main.py` | All endpoints wired; lifespan DB probe; `MetricsMiddleware` + `RequestLoggingMiddleware`; offline-degraded `/health`. |
| `config.py` | Added `EVENT_LOG_PATH`, `BUFFER_MAX_SIZE`, `AGGREGATION_INTERVAL_SECONDS`. |

### shared-core adopted

`config.BaseAppConfig`, `logging.setup_logging` + `RequestLoggingMiddleware`,
`errors` (handler + `ValidationError`), `health.check_health`,
`metrics.MetricsRegistry/Middleware/endpoint`, `tasks.create_celery_app`,
`database.Base/UUIDMixin/TimestampMixin`, and `testing.MockDatabase/MockRedisClient`.

### Endpoints rounded out

`POST /events`, `POST /events/batch`, `GET /query/aggregates` (rolling),
`GET /query/recent`, `GET /query/events/{name}` (filtered, buffer|store),
`GET /alerts`, `POST /alerts`, `POST /replay`, `WS /ws/live`, `GET /metrics`,
`GET /health`.

### Persistence & migrations

Alembic added (`alembic.ini`, `alembic/env.py`, `script.py.mako`,
`versions/0001_initial_events.py`) targeting the `events` table.

### Tests (2 → 87)

- `test_aggregator.py` — golden 1m/5m windows, error detection, empty/boundary.
- `test_alerts.py` — every metric, comparisons, scoping, history cap.
- `test_schemas.py` — validation success/failure, PII blocklist.
- `test_persistence.py` — JSONL, in-memory, SQLite (`DatabaseEventStore`).
- `test_stream.py` — ring eviction, subscribers, WS add/remove/broadcast-prune.
- `test_api.py` — every endpoint, success + error (422, bounds, bad metric).
- `test_websocket.py` — snapshot, reflect ingest, push-on-message, conn count.
- `test_worker.py` — Celery imports with no broker; task logic.
- `test_integration.py` — full ingest→aggregate→alert→filter→replay flow + DB path over SQLite.
- `test_db.py` — probe fallback + SQLite success.
- `test_core.py` — import smoke + route inventory.

## 3. Verification

```bash
python -m venv .venv && .venv\Scripts\activate
pip install -e ../shared-core[dev,docparse] numpy
pip install -r requirements.txt prometheus-client
ruff format services/api/src tests examples alembic
ruff check  services/api/src tests examples alembic   # All checks passed!
pytest -q                                              # 87 passed
python examples/run_demo.py                            # exit 0
```

## 4. Remaining gaps (intentional / future)

- Redis pub/sub multi-worker fan-out and centralized windows (Phase 3).
- Auth, rate limiting, JSONL rotation (Phase 4).
- React dashboard (Phase 5, separate stage) — API already exposes everything it needs.
