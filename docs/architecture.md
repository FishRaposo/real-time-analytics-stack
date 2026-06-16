# Architecture — Real-Time Analytics Stack

This document describes the components, data flow, and persistence model of the Real-Time Analytics Stack as implemented.

---

## 1. System Overview

The stack is a single FastAPI service that ingests analytics events, maintains rolling-window aggregates in memory, evaluates alert rules on each ingest, persists durably, and pushes live updates over a WebSocket. It is **offline-first**: every component has a no-infrastructure fallback so the service runs and tests with no database, Redis, keys, or network.

Five responsibilities, all in `services/api/src/`:

1. **Ingestion** (`main.py`, `schemas.py`) — typed, validated `POST /events` + `/events/batch`.
2. **Aggregation** (`aggregator.py`, `stream.py`) — pure rolling-window engine over a ring buffer.
3. **Alerting** (`alerts.py`) — threshold rules over windowed metrics, evaluated on ingest.
4. **Persistence** (`db.py`, `persistence.py`, `models.py`) — DB-or-in-memory primary store + JSONL replay log.
5. **Streaming** (`stream.py`) — WebSocket connection management and broadcast.

---

## 2. Component Diagram

```mermaid
graph TD
    subgraph Clients
        SDK[Telemetry SDK / HTTP] -->|POST /events| API
        Dash[Dashboard UI] <-->|WS /ws/live| WS
    end

    subgraph Service [services/api/src]
        API[main.py<br/>FastAPI routes] --> V[schemas.py<br/>validation]
        API --> Buf[stream.py<br/>EventBuffer ring]
        Buf --> Agg[aggregator.py<br/>rolling windows]
        Buf --> Al[alerts.py<br/>AlertManager]
        WS[stream.py<br/>WebSocketManager]
        Agg --> WS
        API --> Sel[db.py<br/>store selection]
    end

    subgraph Persistence
        Sel -->|DB reachable| DBS[DatabaseEventStore<br/>→ PostgreSQL]
        Sel -->|fallback| MEM[InMemoryEventStore]
        API --> LOG[FileEventStore<br/>JSONL replay log]
    end

    subgraph Async
        WK[worker.py<br/>Celery beat] -.-> Sel
    end

    API -->|/metrics| PM[shared_core.metrics]
```

---

## 3. WebSocket Data Flow

```mermaid
sequenceDiagram
    participant UI as Dashboard
    participant App as main.py (/ws/live)
    participant Mgr as WebSocketManager
    participant Buf as EventBuffer

    UI->>App: Connect WS /ws/live
    App->>Mgr: add(socket)
    App->>Buf: get_rolling()
    App-->>UI: initial snapshot (1m window + all-time)
    loop per client message
        UI->>App: any text frame
        App->>Buf: get_rolling()
        App-->>UI: snapshot JSON
    end
    UI->>App: disconnect
    App->>Mgr: remove(socket)
    Note over Mgr: broadcast() prunes dead sockets on send failure
```

---

## 4. Persistence Model

Two layers with one automatic fallback (see `db.py`):

- **JSONL replay log** (`FileEventStore`) — append-only, always written on ingest. It is the source of truth for `POST /replay`, which clears and re-hydrates the in-memory buffer after a restart.
- **Primary store** — selected at startup by a **2-second connect probe**:
  - DB reachable → `DatabaseEventStore` writes `Event` rows to PostgreSQL (schema via Alembic), enabling indexed historical queries by event type, user, and time range.
  - DB unavailable or driver missing → `InMemoryEventStore`, so tests and the demo run with no database.

```mermaid
flowchart LR
    Start([startup lifespan]) --> Probe{SELECT 1<br/>within 2s?}
    Probe -->|yes| Create[create_tables] --> DB[(PostgreSQL)]
    Probe -->|no / error| Mem[InMemoryEventStore]
    DB --> Serve[serve requests]
    Mem --> Serve
```

The `DatabaseManager` and DB driver are imported lazily inside `db.check_db()`, so importing the app never requires a Postgres driver — essential for offline tests.

---

## 5. Rolling-Window Aggregation

`aggregator.py` is a pure module: given a list of events and a fixed `now`, it deterministically returns the same aggregates. This makes it golden-testable and lets the API and the Celery worker share one implementation.

- `aggregate_window(events, now, window_seconds)` → count, unique users, by-type, error count/rate, events/sec for `[now − window, now]`.
- `compute_rolling_windows(events, now)` → `{1m, 5m}` windows + an all-time `summarize()`.
- Error detection: an event counts as an error if its name contains `error`/`failure`/etc., or its `properties` carry `error: true` / `status: "error"`.

Windows are recomputed on read (O(n) over the bounded buffer) rather than maintained incrementally — simple and correct for a buffer capped at 1000 events; the worker path computes the same windows over the persisted store on a schedule.

---

## 6. Alerting

`alerts.py` defines `AlertRule` (metric, threshold, window, comparison, optional event-type scope) and `AlertManager` (registered rules + bounded fired-alert history). `evaluate_rules()` runs every rule over the current buffer using the same `aggregate_window` engine, so an alert's metric is always consistent with `/query/aggregates`. Rules are evaluated synchronously on each ingest and exposed via `GET /alerts`; `POST /alerts` registers new ones. Two sensible defaults (high error rate, event-rate spike) are seeded at startup.

---

## 7. shared-core Integration

| Concern | shared-core export |
|---------|--------------------|
| Config | `BaseAppConfig` (env/.env parsing) |
| Logging | `setup_logging`, `RequestLoggingMiddleware` (correlation IDs) |
| Errors | `BaseApplicationError`, `application_error_handler`, `ValidationError` |
| Health | `check_health` (DB + Redis probe) |
| Metrics | `MetricsRegistry`, `MetricsMiddleware`, `metrics_endpoint` |
| Worker | `tasks.create_celery_app` |
| Models | `database.Base`, `UUIDMixin`, `TimestampMixin` |

---

## 8. Threading Note

FastAPI runs sync endpoints in a threadpool. The DB store opens a fresh session per call (generator factory), which is thread-safe with PostgreSQL and file-backed SQLite. In-memory SQLite (`:memory:`) is **not** shared across threads, so tests that exercise the DB path through the TestClient use a file-backed SQLite database.
