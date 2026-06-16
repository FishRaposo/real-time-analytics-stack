"""Tests for the EventBuffer ring buffer and WebSocketManager."""

import asyncio

from services.api.src.stream import EventBuffer, WebSocketManager


def test_buffer_push_and_recent():
    buf = EventBuffer(max_size=10)
    for i in range(5):
        buf.push({"event_name": "e", "user_id": f"u{i}", "timestamp": i})
    assert len(buf.events) == 5
    assert len(buf.get_recent(3)) == 3


def test_buffer_ring_eviction():
    buf = EventBuffer(max_size=3)
    for i in range(10):
        buf.push({"event_name": "e", "user_id": "u", "timestamp": i})
    assert len(buf.events) == 3
    assert buf.events[0]["timestamp"] == 7  # oldest retained


def test_buffer_stamps_ingested_at():
    buf = EventBuffer()
    event = buf.push({"event_name": "e", "user_id": "u", "timestamp": 1})
    assert "ingested_at" in event


def test_buffer_subscribers_notified():
    buf = EventBuffer()
    seen = []
    buf.subscribe(lambda e: seen.append(e["event_name"]))
    buf.push({"event_name": "click", "user_id": "u", "timestamp": 1})
    assert seen == ["click"]


def test_buffer_subscriber_exception_does_not_break_ingest():
    buf = EventBuffer()

    def boom(_):
        raise RuntimeError("boom")

    buf.subscribe(boom)
    # Should not raise.
    buf.push({"event_name": "x", "user_id": "u", "timestamp": 1})
    assert len(buf.events) == 1


def test_buffer_aggregates():
    buf = EventBuffer()
    buf.push({"event_name": "a", "user_id": "u1", "timestamp": 1})
    buf.push({"event_name": "a", "user_id": "u2", "timestamp": 2})
    buf.push({"event_name": "b", "user_id": "u1", "timestamp": 3})
    agg = buf.get_aggregates()
    assert agg["total_events"] == 3
    assert agg["unique_users"] == 2
    assert agg["by_event_type"] == {"a": 2, "b": 1}


def test_buffer_rolling_has_windows():
    buf = EventBuffer()
    buf.push({"event_name": "a", "user_id": "u1", "timestamp": 1})
    rolling = buf.get_rolling()
    assert "1m" in rolling["windows"]
    assert "5m" in rolling["windows"]


def test_buffer_clear():
    buf = EventBuffer()
    buf.push({"event_name": "a", "user_id": "u", "timestamp": 1})
    buf.clear()
    assert buf.events == []


# --------------------------------------------------------------------------- #
# WebSocketManager
# --------------------------------------------------------------------------- #
class _FakeWS:
    def __init__(self, fail=False):
        self.fail = fail
        self.sent = []

    async def send_json(self, message):
        if self.fail:
            raise RuntimeError("dead socket")
        self.sent.append(message)


def test_ws_manager_add_remove():
    async def run():
        mgr = WebSocketManager()
        ws = _FakeWS()
        await mgr.add(ws)
        assert mgr.connection_count == 1
        await mgr.remove(ws)
        assert mgr.connection_count == 0

    asyncio.run(run())


def test_ws_manager_broadcast_prunes_dead():
    async def run():
        mgr = WebSocketManager()
        good = _FakeWS()
        bad = _FakeWS(fail=True)
        await mgr.add(good)
        await mgr.add(bad)
        remaining = await mgr.broadcast({"hello": "world"})
        assert remaining == 1
        assert good.sent == [{"hello": "world"}]
        assert mgr.connection_count == 1

    asyncio.run(run())
