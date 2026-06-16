# Design Decisions — Real-Time Analytics Stack

Key technical choices and their trade-offs, as implemented.

---

## 1. WebSockets over SSE / long-polling

**Decision.** Use WebSockets (`/ws/live`) for the live feed.
**Rationale.** Dashboards want bidirectional messaging (filter/pause from the client) on one low-overhead full-duplex channel; the server pushes a fresh snapshot on each client frame.
**Trade-off.** No built-in reconnection (clients implement retry) and per-process connection state (see fan-out limitation in `failure-modes.md`).

---

## 2. Offline-first with a 2-second DB probe and in-memory fallback

**Decision.** Default to DB persistence, but probe the database on startup with a 2-second connect timeout and fall back to an in-memory store on failure. The DB driver is imported lazily so the app imports with no Postgres driver installed.
**Rationale.** The showcase must run and pass its full test suite with no infrastructure, while still demonstrating the real persistence path when a database is present. This mirrors `llm-cost-latency-monitor`'s `db_available` pattern.
**Trade-off.** Two code paths (DB / in-memory) to keep behaviorally identical — addressed by a shared `EventStore` interface and tests that run the same assertions against every backend.

---

## 3. JSONL replay log kept alongside the database

**Decision.** Always write events to an append-only JSONL log, regardless of the primary store, and use it as the source for `POST /replay`.
**Rationale.** The buffer is in-memory and per-process; after a restart, replaying the JSONL log re-hydrates rolling aggregates without a database. JSONL is also trivially greppable for debugging.
**Trade-off.** Double write on ingest and unbounded log growth (rotation is on the roadmap). The cost is negligible at showcase scale and the durability guarantee is worth it.

---

## 4. Pure, deterministic aggregation engine

**Decision.** Implement rolling windows as pure functions over `(events, now)` in `aggregator.py`, separate from the buffer and the API.
**Rationale.** Determinism enables **golden tests** that pin exact output, so the scoring math can't drift silently. It also lets the API (live buffer) and the Celery worker (persisted store) reuse one implementation.
**Trade-off.** Windows are recomputed on read (O(n)) rather than maintained incrementally. For a buffer capped at 1000 events this is immaterial; an incremental sketch would only matter at far higher cardinality.

---

## 5. Alerts share the aggregation engine

**Decision.** Alert rules evaluate their target metric via the same `aggregate_window` used by `/query/aggregates`.
**Rationale.** An alert that fires on "error_rate > 0.25" must use the *same* error_rate the dashboard shows. Sharing the engine guarantees consistency by construction.
**Trade-off.** Every ingest re-evaluates all rules over the buffer. Acceptable at this scale; the worker path exists to move periodic evaluation off the request thread when needed.

---

## 6. Synchronous ingest, worker for periodic work

**Decision.** Keep `POST /events` synchronous (buffer + persist + alert) and use Celery only for *scheduled* aggregation/alert evaluation.
**Rationale.** Ingest work is cheap and bounded; pushing it onto a broker would add latency and a hard Redis dependency for the common path. The worker handles periodic, store-wide computation that shouldn't block requests.
**Trade-off.** Under extreme ingest load the synchronous DB write could become backpressure; `failure-modes.md` documents offloading writes to the worker as the mitigation.

---

## 7. SQLAlchemy + Alembic over a raw analytics DB (e.g. ClickHouse)

**Decision.** Persist to a relational `events` table via SQLAlchemy with Alembic migrations; Postgres in prod, SQLite in tests.
**Rationale.** Reuses `shared_core.database` (Base, mixins, session management), keeps the offline story simple (SQLite), and covers the filtered-query use case. A columnar store is the right call only at high-volume historical scale.
**Trade-off.** Row-store won't match ClickHouse on billion-row scans; noted in the roadmap as a future migration, not a current need.

---

## 8. Multi-service layout (`services/api/src/`)

**Decision.** Keep the Python API under `services/api/src/` rather than a flat `src/`.
**Rationale.** Reserves room for a sibling `services/web/` frontend and alternative collectors without restructuring. The package import path is `services.api.src.*`.
