from pydantic import BaseModel

from .stream import event_buffer


class AggregationResult(BaseModel):
    total_events: int
    unique_users: int
    by_event_type: dict[str, int]
    latest_timestamp: float = 0


def get_aggregates() -> dict:
    return event_buffer.get_aggregates()


def get_recent_events(limit: int = 100) -> list[dict]:
    return event_buffer.get_recent(limit)


def get_events_by_type(event_name: str) -> list[dict]:
    return [e for e in event_buffer.events if e.get("event_name") == event_name]
