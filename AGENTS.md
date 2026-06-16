# AGENTS.md — Real-Time Analytics Stack

## What This Is

An offline-first event-ingestion service: typed ingest, rolling-window
aggregation, alert rules, durable persistence (PostgreSQL with in-memory
fallback + JSONL replay log), an async Celery aggregation worker, and a
WebSocket live feed. Runs and tests with NO database, Redis, API keys, or
network.

## Layout Exception (CRITICAL)

Multi-service layout:
- **Source root**: `services/api/src/` (NOT `src/`).
- **Package import path**: `services.api.src.*` (run pytest / the demo from the repo root).
- **Tests root**: `tests/`.
- **Config**: `pyproject.toml` / `requirements.txt` in the repo root.

## Commands (run from repo root)

```bash
make install     # pip install -e ../shared-core && pip install -r requirements.txt
make dev         # python services/api/src/main.py  (FastAPI on :8000, docs at /docs)
make worker      # celery -A services.api.src.worker.celery_app worker --beat
make test        # pytest -q   (87 tests, all offline)
make lint        # ruff check services/api/src tests examples alembic
make format      # ruff format services/api/src tests examples alembic
make typecheck   # pyright services/api/src
make migrate     # alembic upgrade head   (needs a reachable DATABASE_URL)
make docker-up   # docker compose up -d   (Postgres + Redis)
make demo        # python examples/run_demo.py   (exit 0)
```

## Module Inventory

- **`main.py`** — FastAPI app, all routes, lifespan DB probe, metrics + logging middleware.
- **`schemas.py`** — Pydantic request models + `validate_event()` (PII blocklist).
- **`stream.py`** — `EventBuffer` (ring) + `WebSocketManager`.
- **`aggregator.py`** — pure rolling-window engine (1m/5m + all-time). Golden-tested.
- **`alerts.py`** — `AlertRule` + `AlertManager`, evaluated on ingest.
- **`persistence.py`** — `FileEventStore` (JSONL replay) + `InMemoryEventStore` + `DatabaseEventStore`.
- **`models.py`** — SQLAlchemy `Event` model.
- **`db.py`** — 2s DB probe + store selection (graceful fallback).
- **`query.py`** — buffer queries + filters.
- **`worker.py`** — Celery aggregation/alert tasks (importable with no broker).
- **`config.py`** — `AppConfig(BaseAppConfig)`.

## Endpoints

`POST /events`, `POST /events/batch`, `GET /query/aggregates`,
`GET /query/recent`, `GET /query/events/{name}`, `GET /alerts`, `POST /alerts`,
`POST /replay`, `WS /ws/live`, `GET /metrics`, `GET /health`.

## Conventions

- Offline-first is non-negotiable: never require a DB/Redis/keys to run or test.
- Keep the aggregation engine pure and deterministic; add a golden test when its output changes.
- The JSONL log is the replay source of truth; always write it on ingest.
- Import the DB driver lazily so the app imports with no Postgres driver.
