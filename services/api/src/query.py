"""Query helpers for the analytics API.

Live queries (``/query/aggregates``, ``/query/recent``, ``/query/events``) read
from the in-memory ``EventBuffer`` for zero-latency reads. Historical filtered
queries (``/query/events`` with filters) read from the active persistence store
so they can scan beyond the bounded buffer.
"""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel

from .stream import event_buffer


class AggregationResult(BaseModel):
    """Stable response shape for ``GET /query/aggregates`` (all-time)."""

    total_events: int
    unique_users: int
    by_event_type: dict[str, int]
    latest_timestamp: float = 0.0


def get_aggregates() -> dict[str, Any]:
    """All-time aggregates from the live buffer."""
    return event_buffer.get_aggregates()


def get_rolling() -> dict[str, Any]:
    """Rolling 1m/5m windows from the live buffer."""
    return event_buffer.get_rolling()


def get_recent_events(limit: int = 100) -> list[dict[str, Any]]:
    return event_buffer.get_recent(limit)


def filter_buffer(
    *,
    event_name: Optional[str] = None,
    user_id: Optional[str] = None,
    start: Optional[float] = None,
    end: Optional[float] = None,
    limit: int = 1000,
) -> list[dict[str, Any]]:
    """Apply historical-style filters against the in-memory buffer."""
    results = []
    for e in event_buffer.events:
        if event_name is not None and e.get("event_name") != event_name:
            continue
        if user_id is not None and e.get("user_id") != user_id:
            continue
        ts = e.get("timestamp", 0.0)
        if start is not None and ts < start:
            continue
        if end is not None and ts > end:
            continue
        results.append(e)
    return results[-limit:]


def get_events_by_type(event_name: str) -> list[dict[str, Any]]:
    return [e for e in event_buffer.events if e.get("event_name") == event_name]
