# Failure Modes & Mitigation - Real-Time Analytics Stack

This document details anticipated failure modes, detection strategies, and mitigation pathways for the Real-Time Analytics Stack.

---

## 1. WebSocket Connection Leaks & File Descriptor Exhaustion

- **Cause**: Clients disconnect abruptly (e.g. client device loses power or network connection drops) without sending a clean close frame. If the server does not detect this, it leaves socket connections open.
- **Impact**: Open sockets consume file descriptors and RAM. Eventually, the server hits limits (`EMFILE: too many open files`), preventing new HTTP or WebSocket connections.
- **Detection**:
  - `netstat` or `lsof` showing thousands of connections in `ESTABLISHED` states to host port 8000.
  - New connections are rejected with network timeout errors.
- **Mitigation**: Implement strict try-except blocks catching `WebSocketDisconnect` to deregister connections immediately when connections sever.
- **Future Fix**: Enable WebSocket keep-alive (ping/pong) frames at the ASGI server (Uvicorn) level to automatically close dead sockets after a timeout period (e.g., 60 seconds).

---

## 2. Ingestion Backpressure & Thread Blockage

- **Cause**: High concurrency spike in telemetry ingest (`POST /events`) blocks FastAPI worker processes, especially if writes block on database transactions.
- **Impact**: Event ingestion slows down, HTTP requests time out, and incoming WebSockets fail to connect.
- **Detection**:
  - High response latency on `POST /events`.
  - Increasing CPU load and queue depth metrics in Docker.
- **Mitigation**: Keep the ingestion route logic minimal. In next phases, offload DB writes to Celery workers using Redis as an asynchronous buffer queue.
- **Future Fix**: Introduce an ingestion rate limiter and deploy separate ASGI worker processes for the WebSocket broadcasting routes and the event ingestion routes.

---

## 3. Stale Dashboard Metrics (Redis Disconnect)

- **Cause**: Sibling Redis container goes offline or becomes unreachable due to port conflicts.
- **Impact**: WebSocket broadcasts return stale or zero counts, as the server cannot retrieve updated event metrics.
- **Detection**:
  - `/health` reports Redis as offline.
  - WebSocket loops log connection timeout exceptions.
- **Mitigation**: Catch Redis client connection exceptions inside the WebSocket loop and return the last cached metric frame instead of crashing.
- **Future Fix**: Implement a fallback mechanism that reads metrics from a local SQLite or PostgreSQL database if Redis is offline.

---

## 4. Client Backpressure (Slow WebSocket Consumers)

- **Cause**: The server pushes high-frequency metric updates to a WebSocket client that has a slow network connection, causing packets to back up in the server output buffer.
- **Impact**: Server RAM usage increases due to buffered packets, leading to OOM crashes.
- **Detection**: Server memory utilization grows rapidly during high event volumes.
- **Mitigation**: Limit update broadcast frequencies (e.g., broadcast no more than once per second per client).
- **Future Fix**: Implement client-side frame acknowledgement or drop older telemetry frames in the server buffer if the client queue exceeds size limits.
