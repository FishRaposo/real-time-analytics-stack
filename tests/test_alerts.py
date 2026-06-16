"""Unit + golden tests for the alert-rule engine."""

import pytest

from services.api.src.alerts import (
    AlertManager,
    AlertRule,
    evaluate_rule,
    evaluate_rules,
    seed_default_rules,
)

NOW = 2_000_000.0


def _events(n_errors=0, n_ok=0, event_name="request"):
    events = []
    for _ in range(n_errors):
        events.append({"event_name": "api_error", "user_id": "u", "timestamp": NOW - 1})
    for i in range(n_ok):
        events.append(
            {"event_name": event_name, "user_id": f"u{i}", "timestamp": NOW - 1}
        )
    return events


def test_error_rate_rule_fires():
    rule = AlertRule(
        name="errors", metric="error_rate", threshold=0.2, window_seconds=60
    )
    events = _events(n_errors=3, n_ok=7)  # 30% error rate
    alert = evaluate_rule(rule, events, now=NOW)
    assert alert is not None
    assert alert["severity"] == "critical"
    assert alert["value"] == 0.3
    assert "error_rate" in alert["message"]


def test_error_rate_rule_does_not_fire_below_threshold():
    rule = AlertRule(
        name="errors", metric="error_rate", threshold=0.5, window_seconds=60
    )
    events = _events(n_errors=1, n_ok=9)  # 10%
    assert evaluate_rule(rule, events, now=NOW) is None


def test_event_count_rule():
    rule = AlertRule(
        name="volume", metric="event_count", threshold=5, window_seconds=60
    )
    assert evaluate_rule(rule, _events(n_ok=6), now=NOW) is not None
    assert evaluate_rule(rule, _events(n_ok=3), now=NOW) is None


def test_unique_users_rule():
    rule = AlertRule(
        name="users", metric="unique_users", threshold=2, window_seconds=60
    )
    alert = evaluate_rule(rule, _events(n_ok=5), now=NOW)
    assert alert is not None
    assert alert["value"] == 5.0


def test_event_rate_rule_lt_comparison():
    # Fewer than 1 event/sec over a 1s window when there are 0 events.
    rule = AlertRule(
        name="quiet",
        metric="event_rate",
        threshold=1.0,
        window_seconds=1,
        comparison="lt",
    )
    alert = evaluate_rule(rule, [], now=NOW)
    assert alert is not None
    assert alert["comparison"] == "lt"


def test_rule_scoped_to_event_name():
    rule = AlertRule(
        name="scoped",
        metric="event_count",
        threshold=1,
        window_seconds=60,
        event_name="checkout",
    )
    events = [
        {"event_name": "page_view", "user_id": "u", "timestamp": NOW},
        {"event_name": "page_view", "user_id": "u", "timestamp": NOW},
        {"event_name": "checkout", "user_id": "u", "timestamp": NOW},
        {"event_name": "checkout", "user_id": "u", "timestamp": NOW},
    ]
    alert = evaluate_rule(rule, events, now=NOW)
    assert alert is not None
    assert alert["value"] == 2.0  # only the two checkouts counted


def test_evaluate_rules_collects_all_firing():
    rules = [
        AlertRule(name="a", metric="event_count", threshold=1, window_seconds=60),
        AlertRule(name="b", metric="event_count", threshold=100, window_seconds=60),
    ]
    alerts = evaluate_rules(rules, _events(n_ok=5), now=NOW)
    assert len(alerts) == 1
    assert alerts[0]["rule_name"] == "a"


def test_alert_manager_records_history():
    manager = AlertManager()
    manager.add_rule(
        AlertRule(name="vol", metric="event_count", threshold=1, window_seconds=60)
    )
    fired = manager.evaluate(_events(n_ok=5), now=NOW)
    assert len(fired) == 1
    assert len(manager.recent_alerts()) == 1
    # Re-evaluating appends again.
    manager.evaluate(_events(n_ok=5), now=NOW)
    assert len(manager.recent_alerts()) == 2


def test_alert_manager_history_capped():
    manager = AlertManager(max_history=3)
    manager.add_rule(
        AlertRule(name="vol", metric="event_count", threshold=1, window_seconds=60)
    )
    for _ in range(5):
        manager.evaluate(_events(n_ok=2), now=NOW)
    assert len(manager.history) == 3


def test_seed_default_rules_idempotent():
    manager = AlertManager()
    seed_default_rules(manager)
    count = len(manager.rules)
    seed_default_rules(manager)
    assert len(manager.rules) == count


def test_unknown_metric_raises():
    rule = AlertRule(name="bad", metric="nope", threshold=1, window_seconds=60)
    with pytest.raises(ValueError):
        evaluate_rule(rule, _events(n_ok=1), now=NOW)


def test_alert_manager_peek_does_not_record_history():
    """peek() evaluates rules read-only; repeated calls must not grow history."""
    manager = AlertManager()
    manager.add_rule(
        AlertRule(name="vol", metric="event_count", threshold=1, window_seconds=60)
    )
    fired = manager.peek(_events(n_ok=5), now=NOW)
    assert len(fired) == 1  # rule fires
    assert manager.recent_alerts() == []  # but nothing was recorded
    # Polling repeatedly never inflates history.
    manager.peek(_events(n_ok=5), now=NOW)
    manager.peek(_events(n_ok=5), now=NOW)
    assert manager.history == []
