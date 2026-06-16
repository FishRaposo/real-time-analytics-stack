"""Durable event persistence backends.

Three stores share a small, uniform interface so the API and query layers work
against any of them:

* :class:`FileEventStore`   — append-only JSONL log, the durable replay source.
* :class:`InMemoryEventStore` — list-backed store; the offline-first default that
  lets tests and the demo run with NO database.
* :class:`DatabaseEventStore` — SQLAlchemy-backed store for filtered historical
  queries; selected automatically when a database is reachable (see ``db.py``).

The JSONL log is always written regardless of which primary store is active, so
``POST /replay`` can re-hydrate the in-memory buffer after a restart.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional, Protocol

from loguru import logger


class EventStore(Protocol):
    """Common interface implemented by all persistence backends."""

    def append(self, event: dict[str, Any]) -> None: ...

    def query(
        self,
        *,
        event_name: Optional[str] = None,
        user_id: Optional[str] = None,
        start: Optional[float] = None,
        end: Optional[float] = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]: ...

    def count(self) -> int: ...


def _matches(
    event: dict[str, Any],
    *,
    event_name: Optional[str],
    user_id: Optional[str],
    start: Optional[float],
    end: Optional[float],
) -> bool:
    """Apply the historical-query filters to a single event dict."""
    if event_name is not None and event.get("event_name") != event_name:
        return False
    if user_id is not None and event.get("user_id") != user_id:
        return False
    ts = event.get("timestamp", 0.0)
    if start is not None and ts < start:
        return False
    if end is not None and ts > end:
        return False
    return True


class FileEventStore:
    """Persists events to a JSONL file for durability and replay."""

    def __init__(self, path: str = "data/events.jsonl"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, event: dict[str, Any]) -> None:
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(event) + "\n")

    def read_all(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        events: list[dict[str, Any]] = []
        with open(self.path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    events.append(json.loads(line))
                except json.JSONDecodeError:
                    logger.warning("Skipping malformed JSONL line in replay log")
        return events

    def query(
        self,
        *,
        event_name: Optional[str] = None,
        user_id: Optional[str] = None,
        start: Optional[float] = None,
        end: Optional[float] = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        matches = [
            e
            for e in self.read_all()
            if _matches(
                e,
                event_name=event_name,
                user_id=user_id,
                start=start,
                end=end,
            )
        ]
        return matches[-limit:]

    def count(self) -> int:
        if not self.path.exists():
            return 0
        count = 0
        with open(self.path, "r", encoding="utf-8") as f:
            for _ in f:
                count += 1
        return count


class InMemoryEventStore:
    """List-backed event store; the offline-first default with no database."""

    def __init__(self) -> None:
        self.events: list[dict[str, Any]] = []

    def append(self, event: dict[str, Any]) -> None:
        self.events.append(dict(event))

    def query(
        self,
        *,
        event_name: Optional[str] = None,
        user_id: Optional[str] = None,
        start: Optional[float] = None,
        end: Optional[float] = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        matches = [
            e
            for e in self.events
            if _matches(
                e,
                event_name=event_name,
                user_id=user_id,
                start=start,
                end=end,
            )
        ]
        return matches[-limit:]

    def count(self) -> int:
        return len(self.events)


class DatabaseEventStore:
    """SQLAlchemy-backed event store using a session factory.

    ``session_factory`` is the generator-style factory returned by
    ``DatabaseManager.get_session`` / ``MockDatabase.get_session``.
    """

    def __init__(self, session_factory):
        self.session_factory = session_factory

    def _session(self):
        return next(self.session_factory())

    def append(self, event: dict[str, Any]) -> None:
        from .models import Event

        session = self._session()
        try:
            row = Event(
                event_name=event.get("event_name", "unknown"),
                user_id=event.get("user_id", "unknown"),
                event_timestamp=float(event.get("timestamp", 0.0)),
                properties=event.get("properties", {}),
            )
            session.add(row)
            session.commit()
        except Exception as exc:  # pragma: no cover - defensive
            session.rollback()
            logger.error(f"Failed to persist event: {exc}")
            raise
        finally:
            session.close()

    def query(
        self,
        *,
        event_name: Optional[str] = None,
        user_id: Optional[str] = None,
        start: Optional[float] = None,
        end: Optional[float] = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        from .models import Event

        session = self._session()
        try:
            q = session.query(Event)
            if event_name is not None:
                q = q.filter(Event.event_name == event_name)
            if user_id is not None:
                q = q.filter(Event.user_id == user_id)
            if start is not None:
                q = q.filter(Event.event_timestamp >= start)
            if end is not None:
                q = q.filter(Event.event_timestamp <= end)
            # Push the limit into SQL: take the most recent ``limit`` rows, then
            # reverse to restore ascending (oldest-first) order. This avoids
            # loading every matching row into memory just to slice it.
            q = q.order_by(Event.event_timestamp.desc()).limit(limit)
            rows = list(reversed(q.all()))
        finally:
            session.close()
        return [r.to_event() for r in rows]

    def count(self) -> int:
        from .models import Event

        session = self._session()
        try:
            return session.query(Event).count()
        finally:
            session.close()
