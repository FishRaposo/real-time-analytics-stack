# Real-Time Analytics Stack

**Sub-second event analytics without a batch pipeline.**

Most dashboards run on a five-to-thirty-minute lag. This stack ingests on a REST endpoint, updates rolling windows, evaluates alert rules, persists and pushes to every connected client without blocking ingestion — and runs with no database, no Redis and no keys.

## What you get

- Ring-buffer ingestion with rolling 1m/5m aggregation
- Alert rules evaluated on every event
- WebSocket fan-out to live clients
- PostgreSQL persistence with automatic in-memory fallback
- 87 tests, golden-pinned aggregation output

---
![Python](https://img.shields.io/badge/Python-3.10+-3776ab?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-009688?logo=fastapi&logoColor=white)
![WebSocket](https://img.shields.io/badge/WebSocket-live-brightgreen)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0-d71f00)
![Celery](https://img.shields.io/badge/Celery-worker-37814a?logo=celery&logoColor=white)
![Tests](https://img.shields.io/badge/tests-87%20passing-success)

## A high-throughput event-ingestion API with rolling-window aggregation, alert rules, durable persistence, and a WebSocket live feed — runnable with zero infrastructure.

---

## Why This Exists

Most analytics dashboards run on batch pipelines with 5–30 minute lag. This project explores the other end of the spectrum: **sub-second ingestion with a push model**, so a dashboard sees metrics as they happen rather than when the next cron job fires.

The core engineering challenge is the **fan-out problem**: events arrive on a REST endpoint, must update rolling aggregates, evaluate alert rules, persist durably, and push updates to every connected WebSocket client — all without blocking ingestion. This repo implements that pipeline end-to-end and, critically, **runs and tests with no database, no Redis, no API keys, and no network**: it falls back to an in-memory store + JSONL replay log, then transparently upgrades to PostgreSQL persistence when a database is reachable.

## What It Demonstrates

- **Event ingestion pipeline** — `POST /events` and `POST /events/batch` validate a typed schema, push to an in-memory ring buffer, persist to the active store (DB or in-memory) *and* the JSONL replay log, then evaluate alert rules — all synchronously and cheaply.
- **Rolling-window aggregation** — a pure, deterministic engine (`aggregator.py`) computes 1m / 5m windows: counts, unique users, per-type breakdown, error rate, and events/sec. Golden tests pin the exact output so the math can't drift.
- **Alert rules** — threshold rules over windowed metrics (error rate, event rate, count, unique users) evaluated on every ingest. Spikes surface immediately; rules are user-definable via `POST /alerts`.
- **DB persistence with graceful fallback** — a 2-second startup probe (`db.py`) selects PostgreSQL via SQLAlchemy when reachable, else falls back to an in-memory store. Alembic migrations included. JSONL stays as the append-only replay log.
- **Async aggregation worker** — a Celery app (`shared_core.tasks.create_celery_app`) computes rolling windows and evaluates alerts on a schedule. Importable with no broker running.
- **WebSocket live feed** — `WS /ws/live` registers connections, pushes an initial snapshot, and broadcasts on each client message, pruning dead sockets on send failure.
- **Filtered historical queries** — `GET /query/events/{name}` filters by event type, user, and time range, against the live buffer or the persistence store.
- **Production spine via shared-core** — config, logging + correlation IDs, typed errors, health, Prometheus metrics middleware, Celery, and DB session management all come from the shared library.

## Architecture

```mermaid
graph TD
    Client["HTTP Client / SDK"] -->|"POST /events, /events/batch"| API["FastAPI app<br/>services/api/src/main.py"]
    Dashboard["WebSocket Client<br/>(Live Dashboard)"] <-->|"WS /ws/live"| WSMgr["WebSocketManager<br/>stream.py"]

    API --> Buffer["EventBuffer (ring)<br/>stream.py"]
    API --> Schema["Event-schema validation<br/>schemas.py"]
    Buffer --> Agg["Rolling-window aggregator<br/>aggregator.py"]
    Buffer --> Alerts["Alert-rule engine<br/>alerts.py"]
    Agg --> WSMgr

    API --> Store{"Active store<br/>db.py probe"}
    Store -->|"DB reachable"| PG["DatabaseEventStore → PostgreSQL<br/>models.py / persistence.py"]
    Store -->|"offline fallback"| Mem["InMemoryEventStore"]
    API --> JSONL["FileEventStore (JSONL)<br/>persistence.py — replay log"]

    Worker["Celery aggregation worker<br/>worker.py"] -.->|"reads store"| Store
    API -->|"/metrics"| Prom["Prometheus middleware<br/>shared_core.metrics"]
```

### Request flow — event ingestion

1. `POST /events` validated against `EventPayload` (rejects blank fields, negative timestamps, and PII keys).
2. `EventBuffer.push()` appends to the ring buffer (max 1000), stamps `ingested_at`, notifies subscribers.
3. The active **store** persists the event (PostgreSQL row when a DB is reachable, else in-memory); the **JSONL log** always records it for replay.
4. `AlertManager.evaluate()` runs all rules over the current buffer; firing alerts are recorded.
5. Response returned immediately.

### Request flow — WebSocket streaming

1. Client connects to `WS /ws/live`; `ws_manager.add()` registers it.
2. Server pushes an initial snapshot so the dashboard renders without polling.
3. On each client message, a fresh snapshot (rolling 1m window + all-time summary + connection count) is pushed.
4. On disconnect, `ws_manager.remove()` cleans up; dead sockets are pruned during broadcast.

### Persistence model — two layers, one fallback

| Layer | Backend | Role |
|-------|---------|------|
| Replay log | `FileEventStore` (JSONL) | Append-only durability; powers `POST /replay` to re-hydrate the buffer after a restart. Always written. |
| Primary store | `DatabaseEventStore` (PostgreSQL) **or** `InMemoryEventStore` | Filtered historical queries. Selected by a 2s startup probe — DB when reachable, in-memory otherwise. |

## Tech Stack

| Component | Technology | Justification |
|-----------|-----------|---------------|
| **API Framework** | FastAPI 0.100+ | Native async for co-hosting HTTP and WebSocket on one event loop |
| **WebSocket** | FastAPI/Starlette WS | Built-in full-duplex protocol handling |
| **Aggregation** | Pure Python (`aggregator.py`) | Deterministic, golden-testable, shared by API and worker |
| **Persistence** | SQLAlchemy 2.0 + Alembic | DB-agnostic ORM; Postgres in prod, SQLite in tests; versioned schema |
| **Replay log** | JSONL file store | Durable event replay with no database dependency |
| **Worker** | Celery via shared-core | Scheduled aggregation / alert evaluation; importable with no broker |
| **Metrics** | prometheus-client | `/metrics` request counters + latency histograms |
| **Logging** | Loguru via shared-core | Structured, correlation-ID-tagged logs |
| **Shared Library** | shared-core | Config, DB, redis, errors, health, metrics, tasks |

## Directory Layout

```text
real-time-analytics-stack/
├── services/api/src/
│   ├── main.py          # FastAPI app: every endpoint + WebSocket + lifespan DB probe
│   ├── schemas.py       # Pydantic request models + event-schema validation
│   ├── stream.py        # EventBuffer (ring) + WebSocketManager
│   ├── aggregator.py    # Rolling-window aggregation engine (pure)
│   ├── alerts.py        # Alert rules + AlertManager
│   ├── persistence.py   # FileEventStore (JSONL) + InMemory + Database stores
│   ├── models.py        # SQLAlchemy Event model
│   ├── db.py            # DB probe + store selection (graceful fallback)
│   ├── query.py         # Query helpers (buffer + filters)
│   ├── worker.py        # Celery aggregation/alert worker
│   └── config.py        # AppConfig (shared_core.BaseAppConfig)
├── alembic/             # Migrations (0001_initial_events)
├── docs/                # architecture, design-decisions, failure-modes, roadmap,
│                        # security, EXECUTION_PLAN
├── examples/run_demo.py # Runnable end-to-end demo (offline, exit 0)
├── tests/               # 87 tests: unit, integration, API, WS, worker, golden
└── docker-compose.yml   # PostgreSQL + Redis
```

## Local Setup

```bash
## Create a venv and install shared-core + this project
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ../shared-core
pip install -r requirements.txt

## (Optional) start PostgreSQL + Redis for real persistence + worker
make docker-up

## Run the API (works with or without the DB — falls back to in-memory)
make dev          # http://localhost:8000  (docs at /docs)
```

No `.env`, database, or keys are required to run or test — the service degrades gracefully to an in-memory store + JSONL log.

## Demo

```bash
make demo         # python examples/run_demo.py
```

Drives the app in-process (no server, no network): ingests a batch of events including errors, reads rolling 1m/5m aggregates, registers and fires an alert rule, runs a filtered historical query, opens `/ws/live` for a live snapshot, and replays the JSONL log. Exits 0.

```
--- Rolling aggregates (1m / 5m / all-time) ---
  1m count:        7
  1m unique users: 4
  1m error rate:   28.57%
--- Registering an alert rule (error_rate > 0.1) ---
    [critical] High error rate: error_rate=0.285714 gt threshold 0.25 over 60s window
--- WebSocket live snapshot (/ws/live) ---
  events_received: 7
```

## API Reference

| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/events` | Ingest one event |
| `POST` | `/events/batch` | Ingest a batch (1–1000 events) |
| `GET`  | `/query/aggregates` | Rolling 1m/5m windows + all-time summary |
| `GET`  | `/query/recent?limit=` | Last N events from the ring buffer |
| `GET`  | `/query/events/{name}` | Filtered query (by `user_id`, `start`, `end`, `source=buffer\|store`) |
| `GET`  | `/alerts` | Registered rules + recent + currently-active alerts |
| `POST` | `/alerts` | Register an alert rule |
| `POST` | `/replay` | Re-hydrate the buffer from the JSONL log |
| `WS`   | `/ws/live` | Live dashboard feed (snapshot on connect + per message) |
| `GET`  | `/metrics` | Prometheus request metrics |
| `GET`  | `/health` | DB + Redis health (degraded offline, not failed) |

### `POST /events`

```json
{ "event_name": "button_click", "user_id": "usr_94f8", "properties": {"button": "signup"}, "timestamp": 1686241031.5 }
```
→ `{ "status": "event_ingested", "event": "button_click" }`

### `POST /alerts`

```json
{ "name": "Error spike", "metric": "error_rate", "threshold": 0.25, "window_seconds": 60, "comparison": "gt" }
```
Metrics: `error_rate`, `event_rate`, `event_count`, `unique_users`. `event_name` optionally scopes the rule.

### `WS /ws/live` server push

```json
{ "events_received": 1420, "unique_users": 8, "events_last_1m": 96,
  "events_per_second": 1.6, "error_rate_1m": 0.02, "by_event_type": {...},
  "connections": 3, "timestamp": 1686241035.2 }
```

## Tests

```bash
make test         # pytest -q   → 87 passed
```

Coverage spans every core module and the full HTTP/WS surface, all offline:

- **Unit** — buffer ring eviction & subscribers, aggregation windows, alert-rule firing, schema validation, every persistence backend (JSONL / in-memory / SQLite), the DB probe + fallback.
- **Golden/regression** — `test_aggregator.py` pins exact 1m/5m aggregate output so scoring math can't drift; `test_alerts.py` pins alert payloads.
- **Integration** — full ingest → aggregate → alert → filter → replay flow, plus a DB-persistence path wired through the app over SQLite.
- **API** — every endpoint, success + error (422 validation, empty batch, bad metric, limit bounds).
- **WebSocket** — initial snapshot, reflect ingested events, push-on-message, connection count (Starlette TestClient ws).
- **Worker** — Celery app imports with no broker; aggregation + alert tasks compute correctly.

## Known Limitations

- **Single-worker WebSocket fan-out** — `WebSocketManager` uses an in-process `set`. Horizontal scaling needs Redis pub/sub to fan broadcasts across uvicorn workers (planned).
- **Buffer is per-process** — rolling aggregates read the in-process ring buffer; multi-worker deployments would compute per-worker windows until aggregation is centralized in Redis/DB.
- **No authentication** — events post without tokens; auth + rate limiting are documented in `docs/security.md` as the next hardening step.
- **JSONL grows unbounded** — the replay log appends indefinitely; rotation/retention is on the roadmap (the DB store is the scalable path).
- **No frontend yet** — the API intentionally exposes everything a dashboard needs (search, aggregates, alerts, live events, replay); the React UI is a later stage.

## Roadmap

- [x] **Phase 0** — Ingestion, ring buffer, JSONL persistence, WebSocket streaming, query endpoints
- [x] **Phase 1** — DB persistence (SQLAlchemy + Alembic) with graceful in-memory fallback, batch ingest, replay
- [x] **Phase 2** — Rolling-window aggregation, alert rules, async aggregation worker, Prometheus metrics
- [ ] **Phase 3** — Redis pub/sub for multi-worker WebSocket fan-out + centralized windows
- [ ] **Phase 4** — Auth middleware, per-token rate limiting, JSONL rotation/retention
- [ ] **Phase 5** — React dashboard (live charts, alert console, replay scrubber)

See [docs/roadmap.md](docs/roadmap.md) for the detailed breakdown and [docs/EXECUTION_PLAN.md](docs/EXECUTION_PLAN.md) for what was built in this iteration.

## Related Projects

- **[llm-cost-latency-monitor](../llm-cost-latency-monitor/)** — shares the telemetry-ingestion + DB-fallback pattern; this project generalizes it to any event type.
- **hermes-agent-framework** — agent runs can emit events to this stack for live observability.

## License

MIT
---

Built by [Vinícius Raposo](https://fishraposo.github.io) — more work, and contact for fixed-price engagements.
