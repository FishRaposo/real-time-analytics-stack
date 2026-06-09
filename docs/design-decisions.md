# Key Technical Decisions - Real-Time Analytics Stack

This document details the key technical design choices and trade-offs made in the creation of the Real-Time Analytics Stack.

---

## 1. WebSockets vs Server-Sent Events (SSE)

- **Decision**: Leverage WebSockets (`/ws/live`) for real-time analytics transmission rather than Server-Sent Events (SSE) or long-polling.
- **Rationale**: Real-time dashboards often require bidirectional messaging (e.g., users changing filters or pausing charts via the connection without making new HTTP requests). WebSockets provide a low-overhead, full-duplex socket channel.
- **Trade-offs**: WebSockets do not support automatic reconnection out-of-the-box like SSE does, requiring client-side retry logic.

---

## 2. ASGI Async Concurrency Model (FastAPI + Uvicorn)

- **Decision**: Implement the server on an asynchronous web framework (FastAPI) running on an ASGI server (Uvicorn).
- **Rationale**: Real-time analytics involves holding thousands of WebSocket connections open simultaneously. An async framework handles this using event loops, preventing thread starvation.
- **Trade-offs**: Developers must write non-blocking async loops (`async def`) for socket routes to avoid blocking the single-threaded event loop.

---

## 3. Multi-Service Layout Structure (`services/api/src/`)

- **Decision**: Structure the repository directory layout around a multi-service structure (`services/api/src/`) instead of placing code files directly in the root workspace.
- **Rationale**: Isolates python API microservice code from potential future frontend React packages, static assets, or alternative ingestion services (e.g. Go/Node telemetry collectors).

---

## 4. Simulated Metrics Baseline

- **Decision**: Pre-seed the WebSocket loop with simulated live counters (e.g. `live_users=14`) for the initial scaffold.
- **Rationale**: Allows instant verification of WebSocket client functionality and UI charts under simulated load, before writing complex Redis stream aggregation pipelines.
- **Trade-offs**: Returns static metrics. In next phases, these values will read from Redis hashes populated by `/events` ingestion.
