# Real-Time Analytics Stack

![Python](https://img.shields.io/badge/Python-3.10+-3776ab?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-009688?logo=fastapi&logoColor=white)
![WebSocket](https://img.shields.io/badge/WebSocket-live-brightgreen)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169e1?logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-7-dc382d?logo=redis&logoColor=white)

## A high-throughput event ingestion API with an in-memory aggregation buffer, JSONL persistence, and WebSocket live-streaming for real-time dashboard updates.

---

## Why This Exists

Most analytics dashboards are built on batch pipelines with 5–30 minute lag. This project explores the other end of the spectrum: sub-second event ingestion with a persistent WebSocket push model, so dashboards see metrics as they happen — not when the next cron job runs.

The core engineering challenge is the fan-out problem: events arrive on the REST endpoint, must update aggregates atomically, persist to disk, and push updates to every connected WebSocket client without blocking ingestion. This project implements that pipeline with an in-memory `EventBuffer`, a `WebSocketManager` for connection lifecycle, and a `FileEventStore` for JSONL durability.

## What It Demonstrates

- **Event ingestion pipeline** — `POST /events` pushes to `EventBuffer.push()`, which appends to the ring buffer (max 1000 events), notifies subscribers, and appends to `FileEventStore`
- **In-memory ring buffer with aggregation** — `EventBuffer.get_aggregates()` computes total events, unique users, and per-event-type breakdown in O(n) over the buffer without a database query
- **WebSocket connection management** — `WebSocketManager` tracks all active connections in a `set`, broadcasts aggregate snapshots on each client ping, and auto-removes stale connections on send failure
- **JSONL file persistence** — `FileEventStore.append()` writes newline-delimited JSON for durable event replay without requiring a running database
- **Multi-service layout** — `services/api/src/` pattern for future co-location with a React frontend service in `services/web/`
- **Query endpoints** — `/query/aggregates`, `/query/recent`, `/query/events/{name}` for ad-hoc analytics queries

## Architecture

```mermaid
graph TD
    Client["HTTP Client"] -->|"POST /events"| API["FastAPI\nservices/api/src/main.py"]
    Dashboard["WebSocket Client\n(Live Dashboard)"] <-->|"WS /ws/live"| WSMgr["WebSocketManager\nstream.py"]
    API --> Buffer["EventBuffer\nstream.py"]
    API --> Store["FileEventStore\npersistence.py"]
    Buffer -->|"push + notify"| WSMgr
    API -->|"GET /query/*"| Buffer
    API --> DB["PostgreSQL\nshared-core"]
    API --> Redis["Redis\nshared-core"]
```

### Request Flow — Event Ingestion

1. `POST /events` received with `{event_name, user_id, properties, timestamp}`
2. `EventBuffer.push()` appends event, trims to max 1000 entries, calls `_notify()` for subscribers
3. `FileEventStore.append()` writes the event as a JSONL line to `data/events.jsonl`
4. Response `{"status": "event_ingested"}` returned immediately (non-blocking)

### Request Flow — WebSocket Streaming

1. Client connects to `WS /ws/live`
2. `ws_manager.add(websocket)` registers the connection
3. On each message received from client, `event_buffer.get_aggregates()` is computed
4. Aggregate snapshot `{live_users, events_received, unique_users, timestamp}` pushed back
5. On disconnect, `ws_manager.remove()` cleans up the connection

## Tech Stack

| Component | Technology | Justification |
|-----------|-----------|---------------|
| **API Framework** | FastAPI 0.100+ | Native async support for WebSocket and HTTP co-hosting |
| **WebSocket** | FastAPI WebSocket + `uvicorn[standard]` | Built-in WebSocket protocol handling |
| **Event Buffer** | In-memory Python list (ring buffer) | Zero-latency reads; persistence handled separately |
| **Persistence** | JSONL file store | Durable event replay without database dependency |
| **Database** | PostgreSQL 16 | Long-term event storage (planned migration from JSONL) |
| **Cache** | Redis 7 | Pub/sub for cross-worker WebSocket fan-out (planned) |
| **Logging** | Loguru via shared-core | Structured service-tagged logs |
| **Shared Library** | [shared-core](../shared-core/) | Config, database, redis, errors |

## Directory Layout

```text
real-time-analytics-stack/
├── services/
│   └── api/                  # Python API Service
│       └── src/
│           ├── main.py       # FastAPI ingestion API + WebSocket server
│           ├── stream.py     # EventBuffer + WebSocketManager
│           ├── persistence.py # FileEventStore (JSONL)
│           ├── worker.py     # Celery background worker scaffold
│           ├── config.py     # AppConfig (pydantic-settings)
│           └── errors.py     # Error mapping
├── docs/                     # Architecture, design decisions, failure modes
├── examples/                 # Runnable demo script
├── tests/                    # Pytest test suite
├── Makefile                  # Developer shortcuts
└── docker-compose.yml        # PostgreSQL + Redis containers
```

## Local Setup

```bash
# Clone and enter the project
cd real-time-analytics-stack

# Copy environment template
cp .env.example .env

# Start PostgreSQL and Redis
make docker-up

# Install shared-core and dependencies
make install

# Run the API server
make dev
# Server starts at http://localhost:8000
```

### Prerequisites

- Python 3.10+
- Docker and Docker Compose
- `shared-core` cloned as a sibling directory

## Demo

```bash
make demo
```

Runs `examples/run_demo.py`, which:

1. Sends 10 synthetic events to `POST /events` with varied event names and user IDs
2. Queries `GET /query/aggregates` to show the live aggregation result
3. Queries `GET /query/recent?limit=5` to display the last 5 events
4. Shows the per-event-type breakdown from `GET /query/events/page_view`

**Sample output:**
```
Sending 10 events...
  ✓ page_view (user_a1b2)
  ✓ button_click (user_c3d4)
  ...
Aggregates: {'total_events': 10, 'unique_users': 5, 'by_event_type': {'page_view': 4, 'button_click': 6}}
```

## API Reference

### `POST /events`

Ingest a user event into the pipeline.

**Request:**
```json
{
  "event_name": "button_click",
  "user_id": "usr_94f83b2a",
  "properties": {"button": "signup"},
  "timestamp": 1686241031.5
}
```

**Response:**
```json
{"status": "event_ingested", "event": "button_click"}
```

### `WS /ws/live`

Persistent WebSocket connection for live dashboard updates. Send any message to trigger a snapshot push.

**Server push payload:**
```json
{
  "live_users": 14,
  "events_received": 1420,
  "unique_users": 8,
  "timestamp": 1686241035.2
}
```

### `GET /query/aggregates`

Returns current buffer aggregates: total events, unique users, per-type breakdown.

### `GET /query/recent?limit=100`

Returns the last N events from the ring buffer.

### `GET /query/events/{event_name}`

Returns all events matching the given event name (scanned from last 1000 events).

### `GET /health`

```json
{
  "status": "healthy",
  "service": "real-time-analytics-stack",
  "dependencies": {"database": "online", "redis": "online"}
}
```

## Tests

```bash
make test
```

Test coverage includes:
- `EventBuffer.push()` ring buffer eviction at max capacity
- `EventBuffer.get_aggregates()` unique user counting and per-type breakdown
- `FileEventStore` JSONL append and replay
- `WebSocketManager` connection add/remove lifecycle
- API endpoint integration tests (`POST /events`, `GET /query/*`, `/health`)

## Known Limitations

- **In-memory only** — `EventBuffer` is a Python list; a server restart loses all buffered events. The `FileEventStore` persists to disk but is not auto-replayed on startup.
- **Single-worker WebSocket fan-out** — `WebSocketManager` uses an in-process `set`. Multiple uvicorn workers would each maintain separate connection sets; Redis pub/sub fan-out is required for horizontal scaling.
- **No authentication** — events can be posted from any client without token validation. Auth middleware is planned.
- **JSONL file grows unbounded** — `FileEventStore` appends indefinitely; rotation or PostgreSQL migration is required for production.

## Roadmap

- [x] **Phase 0** — Event ingestion, ring buffer, JSONL persistence, WebSocket streaming, query endpoints
- [ ] **Phase 1** — PostgreSQL migration, event replay on startup, configurable retention
- [ ] **Phase 2** — Redis pub/sub for multi-worker WebSocket fan-out
- [ ] **Phase 3** — React frontend with real-time chart updates (Recharts + Zustand)
- [ ] **Phase 4** — Auth middleware, rate limiting, Prometheus metrics export

See [docs/roadmap.md](docs/roadmap.md) for detailed milestone breakdowns.

## Related Projects

- **[llm-cost-latency-monitor](../llm-cost-latency-monitor/)** — shares the telemetry ingestion pattern; this project generalizes it to any event type
- **[hermes-agent-framework](../hermes-agent-framework/)** — agent runs can emit events to this stack for live observability

## License

MIT
