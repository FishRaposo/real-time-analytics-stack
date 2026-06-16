# Roadmap — Real-Time Analytics Stack

Status of milestones. Completed items reflect what is implemented and tested today.

---

## Phase 0 — Ingestion & WebSocket baseline ✅

- Multi-service layout under `services/api/src/`.
- `POST /events` with typed validation.
- `WS /ws/live` full-duplex broadcast.
- Health endpoint.
- In-memory ring buffer + JSONL persistence.

## Phase 1 — Persistence & durability ✅

- SQLAlchemy `Event` model + Alembic migration (`0001_initial_events`).
- DB persistence with a **2-second probe + graceful in-memory fallback** (`db.py`).
- JSONL retained as the append-only replay log.
- `POST /events/batch` batch ingestion.
- `POST /replay` to re-hydrate the buffer from the log (with validation + skip counting).
- Filtered historical queries (`event_name`, `user_id`, time range; `source=buffer|store`).

## Phase 2 — Aggregation, alerts & observability ✅

- Pure rolling-window aggregation engine (1m/5m: count, unique users, by-type, error rate, events/sec) with golden tests.
- Alert-rule engine (error_rate / event_rate / event_count / unique_users) evaluated on ingest; `GET /alerts`, `POST /alerts`.
- Async Celery aggregation/alert worker via `shared_core.tasks` (importable with no broker; beat schedule configured).
- Prometheus `/metrics` via `shared_core.metrics` middleware.

## Phase 3 — Horizontal scale (planned)

- Redis pub/sub to fan WebSocket broadcasts across uvicorn workers.
- Centralize rolling windows in Redis so aggregates are correct across workers.
- Dynamic session tracking mapping connections across nodes.
- WebSocket client commands to filter the live feed by event type / user.

## Phase 4 — Hardening (planned)

- Auth middleware (token/JWT) gating ingest and WebSocket handshakes.
- Per-token rate limiting on `POST /events` (`shared_core.ratelimit`).
- JSONL rotation / retention; configurable buffer + DB retention windows.
- Offload DB writes to the worker under high ingest load.

## Phase 5 — Frontend (planned, separate stage)

- React dashboard: live charts (Recharts), alert console, replay scrubber.
- Consumes the existing API surface (aggregates, alerts, recent, `/ws/live`).
- ClickHouse export path for high-volume historical analytics, if scale demands it.
