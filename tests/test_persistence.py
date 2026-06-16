"""Tests for persistence backends: JSONL, in-memory, and SQLite (DatabaseEventStore)."""

from services.api.src.persistence import (
    DatabaseEventStore,
    FileEventStore,
    InMemoryEventStore,
)


def _event(name="click", user="u1", ts=100.0):
    return {"event_name": name, "user_id": user, "properties": {}, "timestamp": ts}


# --------------------------------------------------------------------------- #
# FileEventStore (JSONL)
# --------------------------------------------------------------------------- #
def test_file_store_append_and_read(tmp_path):
    store = FileEventStore(str(tmp_path / "e.jsonl"))
    store.append(_event(ts=1))
    store.append(_event(ts=2))
    assert store.count() == 2
    assert len(store.read_all()) == 2


def test_file_store_skips_malformed_lines(tmp_path):
    path = tmp_path / "e.jsonl"
    path.write_text(
        '{"event_name": "ok", "user_id": "u"}\nNOT JSON\n', encoding="utf-8"
    )
    store = FileEventStore(str(path))
    events = store.read_all()
    assert len(events) == 1
    assert events[0]["event_name"] == "ok"


def test_file_store_query_filters(tmp_path):
    store = FileEventStore(str(tmp_path / "e.jsonl"))
    store.append(_event(name="a", user="u1", ts=10))
    store.append(_event(name="b", user="u2", ts=20))
    store.append(_event(name="a", user="u1", ts=30))
    assert len(store.query(event_name="a")) == 2
    assert len(store.query(user_id="u2")) == 1
    assert len(store.query(start=15, end=25)) == 1


# --------------------------------------------------------------------------- #
# InMemoryEventStore
# --------------------------------------------------------------------------- #
def test_in_memory_store_query():
    store = InMemoryEventStore()
    store.append(_event(name="a", user="u1", ts=10))
    store.append(_event(name="b", user="u2", ts=20))
    assert store.count() == 2
    assert len(store.query(event_name="a")) == 1
    assert len(store.query(start=15)) == 1
    assert store.query(limit=1) == store.query()[-1:]


# --------------------------------------------------------------------------- #
# DatabaseEventStore (SQLite via MockDatabase)
# --------------------------------------------------------------------------- #
def test_db_store_append_and_query(mock_db):
    store = DatabaseEventStore(mock_db.get_session)
    store.append(_event(name="a", user="u1", ts=10))
    store.append(_event(name="b", user="u2", ts=20))
    store.append(_event(name="a", user="u1", ts=30))

    assert store.count() == 3
    assert len(store.query(event_name="a")) == 2
    assert len(store.query(user_id="u2")) == 1
    assert len(store.query(start=15, end=25)) == 1


def test_db_store_roundtrips_properties(mock_db):
    store = DatabaseEventStore(mock_db.get_session)
    store.append(
        {
            "event_name": "purchase",
            "user_id": "u1",
            "timestamp": 5.0,
            "properties": {"amount": 42, "currency": "USD"},
        }
    )
    rows = store.query(event_name="purchase")
    assert rows[0]["properties"] == {"amount": 42, "currency": "USD"}


def test_db_store_ordered_by_timestamp(mock_db):
    store = DatabaseEventStore(mock_db.get_session)
    store.append(_event(ts=30))
    store.append(_event(ts=10))
    store.append(_event(ts=20))
    timestamps = [e["timestamp"] for e in store.query()]
    assert timestamps == [10, 20, 30]


def test_db_store_limit_returns_most_recent_ascending(mock_db):
    # limit is pushed to SQL: return the most recent ``limit`` rows, still in
    # ascending (oldest-first) order — not the oldest rows.
    store = DatabaseEventStore(mock_db.get_session)
    for ts in (10, 20, 30, 40, 50):
        store.append(_event(ts=ts))
    timestamps = [e["timestamp"] for e in store.query(limit=2)]
    assert timestamps == [40, 50]
