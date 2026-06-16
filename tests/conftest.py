"""Shared pytest fixtures for the Real-Time Analytics Stack test suite.

Everything runs offline: no database, no Redis, no network, no API keys. The
``client`` fixture isolates the in-memory buffer, the JSONL replay log (temp
file), and the alert manager between tests so cases never bleed into each other.
"""

import importlib

import pytest
from shared_core.testing import MockDatabase, MockRedisClient

from services.api.src import db as db_module
from services.api.src import main as main_module
from services.api.src import models  # noqa: F401 - register Event on Base.metadata
from services.api.src.alerts import AlertManager, seed_default_rules
from services.api.src.persistence import FileEventStore, InMemoryEventStore


@pytest.fixture
def mock_db():
    """In-memory SQLite database with the events schema created."""
    return MockDatabase()


@pytest.fixture
def mock_redis():
    return MockRedisClient()


@pytest.fixture
def tmp_log(tmp_path):
    """A temp JSONL replay log path, isolated per test."""
    return tmp_path / "events.jsonl"


@pytest.fixture(autouse=True)
def isolate_state(tmp_path, monkeypatch):
    """Reset buffer, alert manager, store, and JSONL log before each test."""
    # Fresh in-memory buffer.
    main_module.event_buffer.clear()

    # Fresh alert manager seeded with defaults, patched into main + alerts module.
    manager = AlertManager()
    seed_default_rules(manager)
    monkeypatch.setattr(main_module, "alert_manager", manager)

    # Isolated JSONL replay log + in-memory primary store.
    log_path = tmp_path / "events.jsonl"
    monkeypatch.setattr(main_module, "file_store", FileEventStore(str(log_path)))
    monkeypatch.setattr(main_module, "store", InMemoryEventStore())

    # Force offline (no DB manager) unless a test opts into one.
    monkeypatch.setattr(main_module, "db_manager", None)
    db_module.db_available = False
    yield


@pytest.fixture
def client(monkeypatch):
    """A TestClient that does NOT run the DB-probing lifespan (offline-first).

    The lifespan would otherwise attempt a real Postgres connect on startup;
    here we keep the app fully in-memory by not triggering startup.
    """
    from fastapi.testclient import TestClient

    # Patch check_db to a no-op so the lifespan never probes a real database.
    monkeypatch.setattr(db_module, "check_db", lambda: False)
    with TestClient(main_module.app) as test_client:
        yield test_client


def reload_main():
    """Reimport the main module fresh (used by DB-path tests)."""
    importlib.reload(main_module)
    return main_module
