"""In-memory event buffer and WebSocket connection management.

``EventBuffer`` is a bounded ring buffer that fans each ingested event out to
subscribers and powers low-latency aggregate reads without touching the
database. ``WebSocketManager`` tracks live ``/ws/live`` connections and
broadcasts snapshots, pruning dead sockets on send failure.
"""

from __future__ import annotations

import time
from typing import Any, Callable

from .aggregator import compute_rolling_windows, summarize


class EventBuffer:
    """In-memory ring buffer with rolling-window aggregation."""

    def __init__(self, max_size: int = 1000):
        self.events: list[dict[str, Any]] = []
        self.max_size = max_size
        self._subscribers: list[Callable[[dict[str, Any]], None]] = []

    def push(self, event: dict[str, Any]) -> dict[str, Any]:
        """Append an event, evict beyond ``max_size``, and notify subscribers."""
        event.setdefault("ingested_at", time.time())
        self.events.append(event)
        if len(self.events) > self.max_size:
            self.events = self.events[-self.max_size :]
        self._notify(event)
        return event

    def get_recent(self, limit: int = 100) -> list[dict[str, Any]]:
        return self.events[-limit:]

    def subscribe(self, callback: Callable[[dict[str, Any]], None]) -> None:
        self._subscribers.append(callback)

    def _notify(self, event: dict[str, Any]) -> None:
        for cb in self._subscribers:
            try:
                cb(event)
            except Exception:
                # Subscribers must never break ingestion.
                pass

    def get_aggregates(self) -> dict[str, Any]:
        """All-time aggregate summary (total, unique users, by-type)."""
        return summarize(self.events)

    def get_rolling(self, now: float | None = None) -> dict[str, Any]:
        """Rolling 1m/5m windows plus an all-time summary."""
        return compute_rolling_windows(
            self.events, now=time.time() if now is None else now
        )

    def clear(self) -> None:
        self.events = []


event_buffer = EventBuffer()


class WebSocketManager:
    """Manages live WebSocket connections for real-time updates."""

    def __init__(self) -> None:
        self.connections: set[Any] = set()

    async def add(self, websocket: Any) -> None:
        self.connections.add(websocket)

    async def remove(self, websocket: Any) -> None:
        self.connections.discard(websocket)

    @property
    def connection_count(self) -> int:
        return len(self.connections)

    async def broadcast(self, message: dict[str, Any]) -> int:
        """Send ``message`` to every connection; drop and count failed sockets."""
        stale: set[Any] = set()
        for ws in self.connections:
            try:
                await ws.send_json(message)
            except Exception:
                stale.add(ws)
        self.connections -= stale
        return len(self.connections)


ws_manager = WebSocketManager()
