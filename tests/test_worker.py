"""Worker tests: the Celery app imports with no broker and tasks compute correctly.

The aggregation/alert tasks are exercised as plain callables (``.run``/``__wrapped__``)
so no broker or worker process is required.
"""

import time

from services.api.src import worker


def test_celery_app_importable_without_broker():
    # Importing the module already built the app; assert it exists and is named.
    assert worker.celery_app is not None
    assert worker.celery_app.main == worker.config.APP_NAME


def test_beat_schedule_configured():
    schedule = worker.celery_app.conf.beat_schedule
    assert "aggregate-rolling-windows" in schedule


def test_load_events_uses_configured_log_path(monkeypatch, tmp_path):
    # _load_events must build FileEventStore with config.EVENT_LOG_PATH, not the
    # hardcoded default, so an overridden EVENT_LOG_PATH is honored offline.
    import json

    log_path = tmp_path / "custom.jsonl"
    event = {"event_name": "a", "user_id": "u1", "timestamp": 1.0}
    log_path.write_text(json.dumps(event) + "\n", encoding="utf-8")

    monkeypatch.setattr(worker.config, "EVENT_LOG_PATH", str(log_path))
    monkeypatch.setattr(worker, "db_available", False, raising=False)

    from services.api.src import db as db_module

    monkeypatch.setattr(db_module, "check_db", lambda: False)
    monkeypatch.setattr(db_module, "db_available", False)

    events = worker._load_events()
    assert events == [event]


def test_aggregate_task_logic(monkeypatch):
    now = time.time()
    events = [
        {"event_name": "a", "user_id": "u1", "timestamp": now},
        {"event_name": "b", "user_id": "u2", "timestamp": now},
        {"event_name": "a", "user_id": "u1", "timestamp": now},
    ]
    monkeypatch.setattr(worker, "_load_events", lambda limit=5000: events)
    result = worker.aggregate_rolling_windows.run(now=now)
    assert result["windows"]["1m"]["count"] == 3
    assert result["all_time"]["unique_users"] == 2


def test_evaluate_alerts_task(monkeypatch):
    now = time.time()
    events = [
        {"event_name": "api_error", "user_id": "u1", "timestamp": now},
        {"event_name": "api_error", "user_id": "u2", "timestamp": now},
        {"event_name": "ok", "user_id": "u3", "timestamp": now},
    ]
    monkeypatch.setattr(worker, "_load_events", lambda limit=5000: events)
    rules = [
        {
            "name": "errors",
            "metric": "error_rate",
            "threshold": 0.5,
            "window_seconds": 60,
        }
    ]
    result = worker.evaluate_alerts.run(rules=rules)
    assert result["count"] == 1
    assert result["alerts"][0]["metric"] == "error_rate"


def test_evaluate_alerts_no_rules(monkeypatch):
    monkeypatch.setattr(worker, "_load_events", lambda limit=5000: [])
    result = worker.evaluate_alerts.run(rules=[])
    assert result == {"alerts": [], "count": 0}


def test_evaluate_alerts_skips_bad_rule(monkeypatch):
    # A rule with an unknown metric must be skipped, not abort the whole task,
    # so a sibling valid rule still evaluates and fires.
    now = time.time()
    events = [
        {"event_name": "api_error", "user_id": "u1", "timestamp": now},
        {"event_name": "api_error", "user_id": "u2", "timestamp": now},
        {"event_name": "ok", "user_id": "u3", "timestamp": now},
    ]
    monkeypatch.setattr(worker, "_load_events", lambda limit=5000: events)
    rules = [
        {"name": "bad", "metric": "bogus_metric", "threshold": 0.1},
        {
            "name": "errors",
            "metric": "error_rate",
            "threshold": 0.5,
            "window_seconds": 60,
        },
    ]
    result = worker.evaluate_alerts.run(rules=rules)
    assert result["count"] == 1
    assert result["alerts"][0]["rule_name"] == "errors"
