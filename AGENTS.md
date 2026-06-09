# AGENTS.md — Real-Time Analytics Stack

## What This Is

An event-ingestion pipeline and real-time metric broadcasting server utilizing FastAPI WebSockets.

## Layout Exception (CRITICAL)

This repository uses a multi-service structure layout:
- **Source root**: `services/api/src/` (NOT `src/`).
- **Tests root**: `services/api/tests/` or `tests/`.
- **Config**: `pyproject.toml` is in the root directory, but references `services/api/src`.

## Commands

Commands must be executed from the repository root:

```bash
make install          # pip install -e ../shared-core && pip install -r services/api/requirements.txt
make dev              # python services/api/src/main.py (FastAPI on :8000)
make test             # pytest
make lint             # ruff check .
make format           # ruff format .
make typecheck        # pyright services/api/src/
make docker-up        # docker compose up -d (Postgres + Redis)
make demo             # python examples/run_demo.py
```

## Module Inventory & Design

- **`services/api/src/main.py`**: API route definitions, WebSocket connection loop (`/ws/live`), and metric mocks.
- **`services/api/src/worker.py`**: Task processing scaffold (Celery consumer).
- **`services/api/src/config.py`**: App configuration inheriting from `shared_core.config.BaseAppConfig`.

## WebSockets Details

- **Route**: `WS /ws/live`
- **Protocol**: Raw JSON frames containing system CPU load, live active user counters, and cumulative transaction counts.
