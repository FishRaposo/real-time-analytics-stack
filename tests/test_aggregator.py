"""Unit + golden tests for the rolling-window aggregation engine.

The golden snapshots pin the exact aggregate shape so scoring math cannot drift
silently. ``now`` is fixed and all event timestamps are relative to it, keeping
the windows deterministic.
"""

from services.api.src.aggregator import (
    aggregate_window,
    compute_rolling_windows,
    summarize,
)

NOW = 1_000_000.0


def _events():
    """Six events spread across the last 5 minutes, two of them errors."""
    return [
        {"event_name": "page_view", "user_id": "u1", "timestamp": NOW - 10},
        {"event_name": "page_view", "user_id": "u2", "timestamp": NOW - 20},
        {"event_name": "click", "user_id": "u1", "timestamp": NOW - 30},
        {"event_name": "api_error", "user_id": "u3", "timestamp": NOW - 40},
        # Outside the 1m window but inside 5m:
        {"event_name": "checkout", "user_id": "u2", "timestamp": NOW - 120},
        {"event_name": "api_error", "user_id": "u4", "timestamp": NOW - 200},
    ]


def test_aggregate_window_1m_golden():
    window = aggregate_window(_events(), now=NOW, window_seconds=60)
    assert window == {
        "window": "60s",
        "window_seconds": 60,
        "count": 4,
        "unique_users": 3,
        "by_event_type": {"page_view": 2, "click": 1, "api_error": 1},
        "error_count": 1,
        "error_rate": 0.25,
        "events_per_second": round(4 / 60, 6),
    }


def test_aggregate_window_5m_golden():
    window = aggregate_window(_events(), now=NOW, window_seconds=300)
    assert window["count"] == 6
    assert window["unique_users"] == 4
    assert window["error_count"] == 2
    assert window["by_event_type"] == {
        "page_view": 2,
        "click": 1,
        "api_error": 2,
        "checkout": 1,
    }


def test_aggregate_window_excludes_future_and_past():
    events = [
        {"event_name": "x", "user_id": "u", "timestamp": NOW + 100},  # future
        {"event_name": "y", "user_id": "u", "timestamp": NOW - 10_000},  # old
        {"event_name": "z", "user_id": "u", "timestamp": NOW - 5},  # in window
    ]
    window = aggregate_window(events, now=NOW, window_seconds=60)
    assert window["count"] == 1
    assert window["by_event_type"] == {"z": 1}


def test_error_detection_via_properties():
    events = [
        {
            "event_name": "request",
            "user_id": "u",
            "timestamp": NOW,
            "properties": {"status": "error"},
        },
        {
            "event_name": "request",
            "user_id": "u",
            "timestamp": NOW,
            "properties": {"error": True},
        },
        {"event_name": "request", "user_id": "u", "timestamp": NOW},
    ]
    window = aggregate_window(events, now=NOW, window_seconds=60)
    assert window["error_count"] == 2
    assert window["error_rate"] == round(2 / 3, 6)


def test_empty_window():
    window = aggregate_window([], now=NOW, window_seconds=60)
    assert window["count"] == 0
    assert window["error_rate"] == 0.0
    assert window["events_per_second"] == 0.0


def test_compute_rolling_windows_shape():
    result = compute_rolling_windows(_events(), now=NOW)
    assert set(result["windows"].keys()) == {"1m", "5m"}
    assert result["windows"]["1m"]["count"] == 4
    assert result["windows"]["5m"]["count"] == 6
    assert result["all_time"]["total_events"] == 6
    assert result["generated_at"] == NOW


def test_summarize_empty():
    assert summarize([]) == {
        "total_events": 0,
        "unique_users": 0,
        "by_event_type": {},
        "latest_timestamp": 0.0,
    }


def test_summarize_latest_timestamp():
    summary = summarize(_events())
    assert summary["total_events"] == 6
    assert summary["unique_users"] == 4
    assert summary["latest_timestamp"] == NOW - 10
