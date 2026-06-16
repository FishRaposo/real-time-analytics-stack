"""Alert rule definitions and evaluation.

An :class:`AlertRule` describes a threshold over a windowed metric (event rate,
error rate, raw count, or unique users). :func:`evaluate_rules` runs every rule
against the current event buffer and returns any firing alerts. Rules are
evaluated on ingest (cheap, per-event) and by the aggregation worker, so a spike
in error rate or event volume surfaces an alert without a database round-trip.

Pure functions over plain dicts keep this deterministic and golden-testable.
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Iterable, Optional

from .aggregator import aggregate_window

# Metrics a rule may threshold against.
_METRIC_KEYS = {"event_rate", "error_rate", "event_count", "unique_users"}


@dataclass
class AlertRule:
    """A single threshold rule evaluated against a rolling window."""

    name: str
    metric: str
    threshold: float
    window_seconds: int = 60
    event_name: Optional[str] = None
    comparison: str = "gt"
    id: str = field(default_factory=lambda: str(uuid.uuid4()))

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "metric": self.metric,
            "threshold": self.threshold,
            "window_seconds": self.window_seconds,
            "event_name": self.event_name,
            "comparison": self.comparison,
        }


def _metric_value(rule: AlertRule, window: dict[str, Any]) -> float:
    """Extract the rule's target metric from an aggregated window dict."""
    if rule.metric == "event_rate":
        return float(window["events_per_second"])
    if rule.metric == "error_rate":
        return float(window["error_rate"])
    if rule.metric == "event_count":
        return float(window["count"])
    if rule.metric == "unique_users":
        return float(window["unique_users"])
    raise ValueError(f"Unknown metric: {rule.metric}")  # pragma: no cover


def _fires(value: float, threshold: float, comparison: str) -> bool:
    return value > threshold if comparison == "gt" else value < threshold


def evaluate_rule(
    rule: AlertRule,
    events: Iterable[dict[str, Any]],
    *,
    now: Optional[float] = None,
) -> Optional[dict[str, Any]]:
    """Evaluate one rule; return an alert dict if it fires, else ``None``."""
    now = time.time() if now is None else now
    scoped = list(events)
    if rule.event_name is not None:
        scoped = [e for e in scoped if e.get("event_name") == rule.event_name]

    window = aggregate_window(scoped, now=now, window_seconds=rule.window_seconds)
    value = _metric_value(rule, window)

    if not _fires(value, rule.threshold, rule.comparison):
        return None

    severity = "critical" if rule.metric == "error_rate" else "warning"
    return {
        "rule_id": rule.id,
        "rule_name": rule.name,
        "metric": rule.metric,
        "value": round(value, 6),
        "threshold": rule.threshold,
        "comparison": rule.comparison,
        "window_seconds": rule.window_seconds,
        "event_name": rule.event_name,
        "severity": severity,
        "triggered_at": now,
        "message": (
            f"{rule.name}: {rule.metric}={round(value, 6)} "
            f"{rule.comparison} threshold {rule.threshold} "
            f"over {rule.window_seconds}s window"
        ),
    }


def evaluate_rules(
    rules: Iterable[AlertRule],
    events: Iterable[dict[str, Any]],
    *,
    now: Optional[float] = None,
) -> list[dict[str, Any]]:
    """Evaluate all rules and return the list of firing alerts."""
    now = time.time() if now is None else now
    events = list(events)
    alerts: list[dict[str, Any]] = []
    for rule in rules:
        alert = evaluate_rule(rule, events, now=now)
        if alert is not None:
            alerts.append(alert)
    return alerts


class AlertManager:
    """Holds registered rules and the rolling history of fired alerts."""

    def __init__(self, max_history: int = 500) -> None:
        self.rules: list[AlertRule] = []
        self.history: list[dict[str, Any]] = []
        self.max_history = max_history

    def add_rule(self, rule: AlertRule) -> AlertRule:
        self.rules.append(rule)
        return rule

    def list_rules(self) -> list[dict[str, Any]]:
        return [r.to_dict() for r in self.rules]

    def evaluate(
        self, events: Iterable[dict[str, Any]], *, now: Optional[float] = None
    ) -> list[dict[str, Any]]:
        """Evaluate all rules, record fired alerts in history, and return them."""
        fired = evaluate_rules(self.rules, events, now=now)
        if fired:
            self.history.extend(fired)
            if len(self.history) > self.max_history:
                self.history = self.history[-self.max_history :]
        return fired

    def peek(
        self, events: Iterable[dict[str, Any]], *, now: Optional[float] = None
    ) -> list[dict[str, Any]]:
        """Evaluate all rules without recording history (read-only).

        Used by read endpoints (e.g. ``GET /alerts``) so polling the current
        state does not inflate ``history`` with duplicate firings. History
        recording is reserved for the ingest path via :meth:`evaluate`.
        """
        return evaluate_rules(self.rules, events, now=now)

    def recent_alerts(self, limit: int = 100) -> list[dict[str, Any]]:
        return self.history[-limit:]


# Process-wide manager used by the API. Tests construct isolated instances.
alert_manager = AlertManager()


def seed_default_rules(manager: AlertManager) -> None:
    """Register sensible default rules so ``GET /alerts`` is useful out of the box."""
    if manager.rules:
        return
    manager.add_rule(
        AlertRule(
            name="High error rate",
            metric="error_rate",
            threshold=0.25,
            window_seconds=60,
            comparison="gt",
        )
    )
    manager.add_rule(
        AlertRule(
            name="Event rate spike",
            metric="event_rate",
            threshold=50.0,
            window_seconds=60,
            comparison="gt",
        )
    )
