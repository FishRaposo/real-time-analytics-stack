"""End-to-end integration tests for the main ingest -> query -> alert flow,
plus the DB-persistence path wired through the app with SQLite."""

import time

from services.api.src import main as main_module
from services.api.src.persistence import DatabaseEventStore


def _event(name="click", user="u1", ts=None):
    return {
        "event_name": name,
        "user_id": user,
        "timestamp": ts if ts is not None else time.time(),
    }


def test_full_flow_ingest_query_alert_replay(client):
    """A single pass through ingest, aggregate, alert, filter, and replay."""
    now = time.time()
    # Ingest a mix including errors.
    client.post(
        "/events/batch",
        json={
            "events": [
                _event("page_view", "u1", now),
                _event("page_view", "u2", now),
                _event("api_error", "u1", now),
                _event("api_error", "u3", now),
            ]
        },
    )

    # Aggregates reflect ingestion.
    agg = client.get("/query/aggregates").json()
    assert agg["all_time"]["total_events"] == 4
    assert agg["windows"]["1m"]["error_rate"] == 0.5

    # Default error-rate alert (>0.25) should be active.
    active = client.get("/alerts").json()["active"]
    assert any(a["metric"] == "error_rate" for a in active)

    # Filtered query.
    pv = client.get("/query/events/page_view").json()
    assert pv["count"] == 2

    # Replay rebuilds the buffer from the JSONL log.
    replay = client.post("/replay", json={}).json()
    assert replay["replayed"] == 4


def test_db_persistence_path(monkeypatch, tmp_path):
    """Wire a file-backed SQLite store into the app and verify events persist.

    A file-backed SQLite DB (not ``:memory:``) is used so the table is visible
    across the threadpool threads Starlette runs sync endpoints in.
    """
    from fastapi.testclient import TestClient
    from shared_core.database import Base
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from services.api.src import models  # noqa: F401

    db_path = tmp_path / "events.db"
    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine)

    def session_factory():
        session = SessionLocal()
        try:
            yield session
        finally:
            session.close()

    db_store = DatabaseEventStore(session_factory)

    class _Manager:
        pass

    manager = _Manager()
    manager.SessionLocal = SessionLocal

    monkeypatch.setattr(main_module, "store", db_store)
    monkeypatch.setattr(main_module, "db_manager", manager)
    monkeypatch.setattr(main_module.db_module, "check_db", lambda: False)

    now = time.time()
    with TestClient(main_module.app) as client:
        client.post("/events", json=_event("signup", "u1", now))
        client.post("/events", json=_event("signup", "u2", now))

        # Persisted rows are queryable from the store via source=store.
        resp = client.get("/query/events/signup?source=store")
        assert resp.json()["count"] == 2

    # Directly assert persistence in the database.
    assert db_store.count() == 2


def test_health_online_with_db(monkeypatch, mock_db, mock_redis):
    """Health reports healthy when both DB and Redis are reachable."""
    from fastapi.testclient import TestClient

    monkeypatch.setattr(main_module, "db_manager", mock_db)
    monkeypatch.setattr(main_module, "redis_manager", mock_redis)
    monkeypatch.setattr(main_module.db_module, "check_db", lambda: False)

    with TestClient(main_module.app) as client:
        body = client.get("/health").json()
        assert body["status"] == "healthy"
        assert body["dependencies"]["database"] == "online"
        assert body["dependencies"]["redis"] == "online"
