# Implementation Plan - Real-Time Analytics Mini Stack

This document details the step-by-step technical implementation plan and development milestones for **Real-Time Analytics Mini Stack**.

---

## 1. Project Goal
A high-performance analytics system that streams event payloads over Websockets, parses records dynamically, indexes events in ClickHouse, and displays analytics chart dashboards.

---

## 2. Architecture & Component Map

The repository is structured as a standalone project conforming to operator workspace standards. The core module responsibilities are mapped below:

### 2.1 File Map & Responsibilities
* **`services/api/src/stream.py`**: Websocket listener client routing metrics events.
* **`services/api/src/ingestion.py`**: Batch buffer writing event data into ClickHouse tables.
* **`services/api/src/query.py`**: Serves REST endpoints for aggregate analytics calculations.
* **`services/api/src/main.py`**: FastAPI entry point running event metrics websocket servers.

### 2.2 Shared Core Dependencies
This service imports standard layers from `shared-core` (sibling dependency library):
* `shared_core.config.BaseAppConfig`: Settings parsing, reading configs from `.env`.
* `shared_core.database.DatabaseManager`: SQL database engine instantiation and session factories.
* `shared_core.redis.RedisManager`: Caching connections and health checks.
* `shared_core.logging.setup_logging`: Structured log formats and correlation ID tracing.
* `shared_core.errors.BaseApplicationError`: Exception mapping and global handlers.

---

## 3. Database Schema & Data Models

### 3.1 Data Schema
ClickHouse: `events` (event_id UUID, event_name String, timestamp DateTime, payload String, user_id String, latency_ms UInt32).
Redis: Event rate-limiting counter and queue buffering state.

### 3.2 Redis Storage & Caching Patterns
* Caching: Utilizing `@cache` decorator with prefix keys.
* Concurrency: Lock critical tasks using `RedisLock` context managers.

---

## 4. Step-by-Step Implementation Sequence

The project development checklist is ordered into six milestones:

- `[ ]` **Milestone 1 (Design): Design event schemas, batch writer buffer sizes, and ClickHouse tables.**
- `[ ]` **Milestone 2 (Skeleton): Setup websocket server routing and configure ClickHouse client connection.**
- `[ ]` **Milestone 3 (Core Loop): Implement event websocket routing stream and batch-buffered ingest routines.**
- `[ ]` **Milestone 4 (Reliability): Implement memory-buffered queue backpressure management during database flush timeouts.**
- `[ ]` **Milestone 5 (Showcase): Stream combat telemetry logs from the Game Systems Sandbox and display live charts.**
- `[ ]` **Milestone 6 (Publish): Document WebSocket boundaries, batch-writer buffer options, and ClickHouse indexes.**

---

## 5. Standard Makefile & Developer Commands

```bash
make install          # Set up virtual environment and local editable package
make dev              # Boot the microservice API server locally
make test             # Run local pytest / jest test suites
make lint             # Execute Ruff checks / ESLint verifications
make format           # Standardize style formatting
make typecheck        # Verify static types (Pyright / TypeScript)
make docker-up        # Spawn isolated local PostgreSQL and Redis service containers
make docker-down      # Teardown the isolated local containers stack
make demo             # Execute the runnable demo workflow
make clean            # Remove caches and temporary files
```

---

## 6. Verification & Testing Plan

### 6.1 Automated Tests
* **Core Logic Verification**: Tests for batching boundaries, data serialization, WebSocket connections, and ClickHouse query aggregations.
* **Type Safety & Style**: Run `make typecheck` and `make lint` as a pipeline validation hook.
* **Mock Environments**: Utilize `MockDatabase` and `MockRedisClient` inside `tests/conftest.py` to assert correct lifecycle transactions without depending on live network services.

### 6.2 Manual Verification
* Deploy local PostgreSQL and Redis containers with `make docker-up`.
* Execute the runnable script demo `make demo` and review Loguru stdout records.
