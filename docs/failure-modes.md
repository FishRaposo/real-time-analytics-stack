# Failure Modes & Mitigation — Real-Time Analytics Stack

Anticipated failures, how they surface, and how the implementation responds.

---

## 1. Database unavailable at startup

- **Cause.** No database running, wrong `DATABASE_URL`, missing driver, or network partition.
- **Impact (mitigated).** None to availability. `db.check_db()` runs a `SELECT 1` with a **2-second connect timeout**; on failure it logs a warning and the service uses `InMemoryEventStore`. The JSONL log still records every event.
- **Detection.** `GET /health` reports `database: offline`, `status: degraded`; startup logs `"Database unavailable — falling back to in-memory event store"`.
- **Recovery.** Restart with the DB reachable; the startup probe selects `DatabaseEventStore` and `create_tables()` ensures the schema exists.
- **Tested.** `test_db.py::test_check_db_offline_falls_back`, `test_api.py::test_health_offline_degraded`.

---

## 2. WebSocket connection leaks / dead sockets

- **Cause.** Clients vanish (power/network loss) without a clean close frame.
- **Impact.** Leaked sockets consume file descriptors and memory.
- **Mitigation.** The route catches `WebSocketDisconnect` and always `remove()`s in a `finally`. `WebSocketManager.broadcast()` additionally prunes any socket whose `send_json` raises, so a dead connection is dropped on the next broadcast.
- **Future fix.** Enable uvicorn-level WebSocket ping/pong keep-alive to reap silent-dead sockets on a timeout.
- **Tested.** `test_stream.py::test_ws_manager_broadcast_prunes_dead`.

---

## 3. Malformed events on ingest or replay

- **Cause.** A client posts an invalid payload, or the JSONL log contains a corrupt line.
- **Impact (mitigated).** Bad API payloads are rejected with HTTP 422 before touching the buffer. `FileEventStore.read_all()` skips unparseable JSONL lines (logged), and `POST /replay` validates each record, counting `skipped` rather than aborting.
- **Detection.** 422 responses; replay response includes `{"replayed": N, "skipped": M}`.
- **Tested.** `test_persistence.py::test_file_store_skips_malformed_lines`, `test_schemas.py`, `test_api.py::test_post_event_validation_error`.

---

## 4. Ingestion backpressure / thread blockage

- **Cause.** A spike in `POST /events` while the synchronous DB write is slow.
- **Impact.** Ingest latency rises; the threadpool can saturate.
- **Mitigation today.** Ingest work is minimal (buffer push + one insert + alert eval over a bounded buffer). The JSONL append is a small sequential write.
- **Future fix.** Offload DB writes to the Celery worker via a Redis queue, leaving the request path to buffer + enqueue only; add an ingest rate limiter (`shared_core.ratelimit`).
- **Detection.** Rising `http_request_duration_seconds` on `/events` in `/metrics`.

---

## 5. Slow WebSocket consumers (client backpressure)

- **Cause.** The server pushes faster than a slow client drains.
- **Impact.** Output buffers grow → memory pressure.
- **Mitigation today.** Snapshots are pushed *per client message* (pull-style), not on a fixed high-frequency timer, so a slow client naturally throttles itself.
- **Future fix.** Drop stale frames or coalesce to at-most-once-per-second per connection under load.

---

## 6. Multi-worker aggregate divergence

- **Cause.** Running multiple uvicorn workers; each keeps its own in-process `EventBuffer` and `WebSocketManager`.
- **Impact.** Rolling aggregates and broadcasts reflect only the events that hit *that* worker.
- **Mitigation today.** Single-worker deployment for accurate aggregates; the JSONL log + DB remain globally consistent.
- **Future fix.** Centralize windows in Redis and fan out broadcasts via Redis pub/sub (roadmap Phase 3).

---

## 7. Redis offline (worker / future pub-sub)

- **Cause.** Redis container down or unreachable.
- **Impact.** The Celery worker can't run; `/health` reports `redis: offline`. The API itself does **not** depend on Redis for ingest, query, alerts, or WebSocket — those continue to work.
- **Detection.** `GET /health` → `redis: offline`.
- **Mitigation.** API stays fully functional offline; the worker is optional for the live path.
