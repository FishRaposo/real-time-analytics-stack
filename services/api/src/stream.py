import asyncio
import json
import time
from typing import Any

from loguru import logger


class EventBuffer:
    """In-memory event buffer with batching for downstream processing."""

    def __init__(self, max_size: int = 1000):
        self.events: list[dict[str, Any]] = []
        self.max_size = max_size
        self._subscribers: list = []

    def push(self, event: dict[str, Any]) -> None:
        event.setdefault("ingested_at", time.time())
        self.events.append(event)
        if len(self.events) > self.max_size:
            self.events = self.events[-self.max_size:]
        self._notify(event)

    def get_recent(self, limit: int = 100) -> list[dict[str, Any]]:
        return self.events[-limit:]

    def subscribe(self, callback):
        self._subscribers.append(callback)

    def _notify(self, event: dict[str, Any]) -> None:
        for cb in self._subscribers:
            try:
                cb(event)
            except Exception:
                pass

    def get_aggregates(self) -> dict[str, Any]:
        total = len(self.events)
        if total == 0:
            return {"total_events": 0, "unique_users": 0, "by_event_type": {}}
        user_ids = {e.get("user_id", "unknown") for e in self.events}
        by_type: dict[str, int] = {}
        for e in self.events:
            name = e.get("event_name", "unknown")
            by_type[name] = by_type.get(name, 0) + 1
        return {
            "total_events": total,
            "unique_users": len(user_ids),
            "by_event_type": by_type,
            "latest_timestamp": self.events[-1].get("timestamp", 0) if self.events else 0,
        }


event_buffer = EventBuffer()


class WebSocketManager:
    """Manages live WebSocket connections for real-time updates."""

    def __init__(self):
        self.connections: set[Any] = set()

    async def add(self, websocket):
        self.connections.add(websocket)

    async def remove(self, websocket):
        self.connections.discard(websocket)

    async def broadcast(self, message: dict):
        stale: set = set()
        for ws in self.connections:
            try:
                await ws.send_json(message)
            except Exception:
                stale.add(ws)
        self.connections -= stale


ws_manager = WebSocketManager()
