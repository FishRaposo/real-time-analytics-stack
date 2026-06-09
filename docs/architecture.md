# Architectural Design - Real-Time Analytics Stack

This document details the architectural layout, components, and live dataflow of the Real-Time Analytics Stack.

---

## 1. System Overview

The Real-Time Analytics Stack is designed for high-frequency event ingestion and low-latency broadcasting:
1. **Ingestion API**: Rest endpoint (`POST /events`) designed to accept high-concurrency event telemetry.
2. **WebSocket Broadcast Layer**: Persistent, open connection routes (`WS /ws/live`) serving full-duplex communication channels.
3. **Analytics Engine (Future)**: Real-time counter metrics compiler.

---

## 2. Component Diagram

```mermaid
graph TD
    subgraph Client Application
        Track[Telemetry SDK] -->|1. POST /events| APIServer
        Dash[Real-time UI] -->|2. WS /ws/live| APIServer
    end

    subgraph Analytics Service services/api/src/
        APIServer[main.py FastAPI] --> Ingest[EventPayload validation]
        APIServer --> WSLoop[WebSocket Session Manager]
    end

    subgraph Infrastructure
        APIServer --> DB[PostgreSQL]
        APIServer --> Redis[Redis Broker / PubSub]
    end
```

---

## 3. WebSocket Dataflow Sequence

```mermaid
sequenceDiagram
    participant UI as Dashboard UI Client
    participant App as API Server (main.py)
    participant Redis as Redis (Pub/Sub)

    UI->>App: Connect WS /ws/live
    App->>App: Accept & Register Connection
    loop Telemetry Stream
        UI->>App: Send text/ping frame
        App->>Redis: Query live counters / cpu
        Redis-->>App: Metric values
        App-->>UI: Send JSON frame (live_users, events_received, cpu)
    end
    UI->>App: Close/Disconnect (WebSocketDisconnect)
    App->>App: Deregister & Cleanup connection resources
```

---

## 4. Component Breakdown

### 4.1 Event Ingestion Engine (`main.py`)
- **`EventPayload`**: Pydantic validation schema ensuring incoming request formats (including user identifiers and timestamp metrics) conform to required types.
- **`post_event`**: Processes incoming HTTP posts. In production, this pushes messages to Redis or Kafka to prevent blocking the HTTP worker thread.

### 4.2 Live WebSocket Server (`main.py`)
- **`live_dashboard_ws`**: Manages persistent ASGI websocket lifecycles. It accepts socket handshakes, listens for client packets, and streams real-time JSON frames containing live counters. Handles connection cleanup on client disconnect.

### 4.3 Redis Pub/Sub Interface (`shared-core`)
- **`RedisManager`**: Used to cache real-time event counts and act as a pub/sub broker to distribute message events across active WebSocket worker threads.
