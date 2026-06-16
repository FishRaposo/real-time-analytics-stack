"""Tests for the database probe + store-selection module (db.py)."""

from services.api.src import db as db_module
from services.api.src.persistence import DatabaseEventStore, InMemoryEventStore


def test_check_db_offline_falls_back(monkeypatch):
    """An unreachable database results in db_available=False (no exception)."""
    # Point at an unreachable Postgres so the probe fails fast.
    monkeypatch.setattr(
        db_module.config,
        "DATABASE_URL",
        "postgresql+psycopg://u:p@127.0.0.1:1/none",
        raising=False,
    )
    db_module.db_manager = None
    db_module.db_available = False
    result = db_module.check_db()
    assert result is False
    assert db_module.db_available is False


def test_build_store_returns_in_memory_when_unavailable():
    db_module.db_available = False
    store = db_module.build_store()
    assert isinstance(store, InMemoryEventStore)


def test_check_db_sqlite_succeeds(monkeypatch, tmp_path):
    """A reachable SQLite database yields db_available=True and a DB store."""
    db_path = tmp_path / "probe.db"
    monkeypatch.setattr(
        db_module.config, "DATABASE_URL", f"sqlite:///{db_path}", raising=False
    )
    db_module.db_manager = None
    db_module.db_available = False

    assert db_module.check_db() is True
    store = db_module.build_store()
    assert isinstance(store, DatabaseEventStore)

    # The probe created the events table; the store can write to it.
    store.append(
        {"event_name": "probe", "user_id": "u", "timestamp": 1.0, "properties": {}}
    )
    assert store.count() == 1

    # Reset module global so other tests stay offline.
    db_module.db_manager = None
    db_module.db_available = False
