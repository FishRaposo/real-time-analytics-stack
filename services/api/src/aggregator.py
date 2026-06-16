"""Rolling-window aggregation engine.

Computes time-windowed analytics over a sequence of events: counts, unique
users, and per-event-type breakdowns for 1-minute and 5-minute windows, plus an
all-time summary. Pure and deterministic — given the same events and ``now`` it
always returns the same result — which makes it directly golden-testable and lets
the Celery aggregation worker and the API share one implementation.
"""

from __future__ import annotations

from typing import Any, Iterable

# Standard rolling windows exposed to the dashboard, in seconds.
WINDOWS: dict[str, int] = {"1m": 60, "5m": 300}


def _event_time(event: dict[str, Any]) -> float:
    """Best-effort event time: prefer ``timestamp``, fall back to ``ingested_at``."""
    return float(event.get("timestamp") or event.get("ingested_at") or 0.0)


def aggregate_window(
    events: Iterable[dict[str, Any]],
    *,
    now: float,
    window_seconds: int,
) -> dict[str, Any]:
    """Aggregate events whose timestamp falls within ``[now - window, now]``."""
    cutoff = now - window_seconds
    windowed = [e for e in events if cutoff <= _event_time(e) <= now]

    by_type: dict[str, int] = {}
    users: set[str] = set()
    error_count = 0
    for e in windowed:
        name = e.get("event_name", "unknown")
        by_type[name] = by_type.get(name, 0) + 1
        users.add(e.get("user_id", "unknown"))
        if _is_error(e):
            error_count += 1

    count = len(windowed)
    return {
        "window": f"{window_seconds}s",
        "window_seconds": window_seconds,
        "count": count,
        "unique_users": len(users),
        "by_event_type": by_type,
        "error_count": error_count,
        "error_rate": round(error_count / count, 6) if count else 0.0,
        "events_per_second": round(count / window_seconds, 6),
    }


def _is_error(event: dict[str, Any]) -> bool:
    """An event is an error if its name signals one or it carries an error flag."""
    name = str(event.get("event_name", "")).lower()
    if "error" in name or name in {"exception", "failure", "failed"}:
        return True
    props = event.get("properties") or {}
    return bool(props.get("error")) or props.get("status") == "error"


def compute_rolling_windows(
    events: Iterable[dict[str, Any]],
    *,
    now: float,
    windows: dict[str, int] | None = None,
) -> dict[str, Any]:
    """Compute all configured rolling windows plus an all-time summary."""
    events = list(events)
    window_defs = windows or WINDOWS
    result: dict[str, Any] = {
        "generated_at": now,
        "windows": {
            label: aggregate_window(events, now=now, window_seconds=secs)
            for label, secs in window_defs.items()
        },
        "all_time": summarize(events),
    }
    return result


def summarize(events: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """All-time aggregate summary over the supplied events."""
    events = list(events)
    total = len(events)
    if total == 0:
        return {
            "total_events": 0,
            "unique_users": 0,
            "by_event_type": {},
            "latest_timestamp": 0.0,
        }
    by_type: dict[str, int] = {}
    users: set[str] = set()
    latest = 0.0
    for e in events:
        name = e.get("event_name", "unknown")
        by_type[name] = by_type.get(name, 0) + 1
        users.add(e.get("user_id", "unknown"))
        latest = max(latest, _event_time(e))
    return {
        "total_events": total,
        "unique_users": len(users),
        "by_event_type": by_type,
        "latest_timestamp": latest,
    }
