"""Celery aggregation worker built on ``shared_core.tasks.create_celery_app``.

Importable with NO broker running (the broker URL is only contacted when a worker
actually starts or a task is dispatched). The aggregation task computes rolling
1m/5m windows over the active event store and evaluates alert rules, mirroring
what the API computes on ingest so the same logic can run on a schedule via
Celery beat.
"""

from __future__ import annotations

from typing import Any, Optional

from loguru import logger
from shared_core.tasks import create_celery_app

from .aggregator import compute_rolling_windows
from .alerts import AlertRule, evaluate_rules
from .config import AppConfig
from .schemas import AlertRulePayload

config = AppConfig()
celery_app = create_celery_app(
    config.APP_NAME,
    broker_url=config.CELERY_BROKER_URL,
    backend_url=config.CELERY_RESULT_BACKEND,
)

# Periodic aggregation cadence (seconds); used when running under Celery beat.
celery_app.conf.beat_schedule = {
    "aggregate-rolling-windows": {
        "task": "analytics.aggregate_rolling_windows",
        "schedule": float(config.AGGREGATION_INTERVAL_SECONDS),
    }
}


def _load_events(limit: int = 5000) -> list[dict[str, Any]]:
    """Read recent events from the active store (DB when available, else JSONL)."""
    from . import db as db_module
    from .persistence import FileEventStore

    db_module.check_db()
    if db_module.db_available:
        store = db_module.build_store()
        return store.query(limit=limit)
    # Offline default: replay from the durable JSONL log.
    return FileEventStore(config.EVENT_LOG_PATH).query(limit=limit)


@celery_app.task(name="analytics.aggregate_rolling_windows")
def aggregate_rolling_windows(now: Optional[float] = None) -> dict[str, Any]:
    """Compute rolling 1m/5m windows over recent events."""
    import time

    events = _load_events()
    return compute_rolling_windows(events, now=now or time.time())


@celery_app.task(name="analytics.evaluate_alerts")
def evaluate_alerts(rules: Optional[list[dict[str, Any]]] = None) -> dict[str, Any]:
    """Evaluate alert rules against recent events and return firing alerts."""
    import time

    events = _load_events()
    rule_objs: list[AlertRule] = []
    for r in rules or []:
        # Validate each rule (metric/comparison/etc.) so one bad rule is skipped
        # and logged rather than aborting the whole task with a ValueError.
        try:
            validated = AlertRulePayload.model_validate(r)
        except Exception as exc:
            logger.warning(f"Skipping invalid alert rule {r!r}: {exc}")
            continue
        rule_objs.append(
            AlertRule(
                name=validated.name,
                metric=validated.metric,
                threshold=validated.threshold,
                window_seconds=validated.window_seconds,
                event_name=validated.event_name,
                comparison=validated.comparison,
            )
        )
    alerts = evaluate_rules(rule_objs, events, now=time.time())
    return {"alerts": alerts, "count": len(alerts)}
