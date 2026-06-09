# Project Roadmap - Real-Time Analytics Stack

This document outlines the milestones and developmental timeline for the Real-Time Analytics Stack.

---

## Milestone 1: Event Ingestion & WebSocket Baseline (Completed)
- **Multi-Service Directory**: Initialize codebase under `services/api/src/`.
- **FastAPI Event Route**: Endpoint (`POST /events`) validating incoming JSON schemas.
- **WebSocket Broadcast Route**: Open full-duplex socket (`WS /ws/live`) broadcasting simulated metric frames.
- **Health Indicators**: Check dependency status.

---

## Milestone 2: Redis Streams & Visual React Dashboard (Planned)
- **Redis Stream Aggregations**: Buffer event counts using Redis streams. Use a Celery worker to compile rolling 1-minute statistics (events/sec, active users) and write results to Redis hashes.
- **Interactive React Frontend**: Create a dashboard displaying animated graphs and dials (using TailwindCSS and Recharts) updating dynamically via WebSocket feeds.
- **Dynamic Session Tracking**: Track active WebSocket connections, mapping them to coordinate multi-worker broadcasts.
- **WebSocket Filter Querying**: Support client command messages to filter stats by event type or user category.

---

## Milestone 3: ClickHouse Persistence & Scale (Future)
- **ClickHouse Analytics Database**: Export raw event streams to ClickHouse for efficient high-volume historical analytics.
- **WebSocket Load Balancing**: Configure Nginx/HAProxy load balancing with sticky sessions to route WebSocket connections across multiple API nodes.
- **Historical Query Interface**: Add REST endpoints to query historical metrics (e.g. daily/weekly event aggregation) to load historical charts on dashboard startup.
- **JWT Authorization**: Gate WebSocket connections with JWT authentication tokens.
