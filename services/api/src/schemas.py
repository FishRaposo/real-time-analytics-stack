"""Pydantic request/response schemas and event-schema validation.

The canonical event shape is defined by :class:`EventPayload`. ``validate_event``
provides a defensive, dict-level validation entry point used by the buffer,
persistence layer, and replay path so malformed events never enter the pipeline,
regardless of whether they arrived via the typed API route or a raw JSONL line.
"""

from __future__ import annotations

import time
from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator
from shared_core.errors import ValidationError

# Reserved property keys we refuse to ingest to avoid leaking PII into telemetry
# (mirrors docs/security.md "No PII Ingestion").
_BLOCKED_PROPERTY_KEYS = {
    "password",
    "credit_card",
    "ssn",
    "card_number",
    "cvv",
    "secret",
    "token",
}


def _find_blocked_keys(value: Any) -> set[str]:
    """Recursively collect any blocked PII keys anywhere in a nested structure.

    Walks nested dicts and lists so PII buried below the top level (e.g.
    ``properties.user.password``) is caught, not just top-level keys.
    """
    found: set[str] = set()
    if isinstance(value, dict):
        for key, nested in value.items():
            if isinstance(key, str) and key.lower() in _BLOCKED_PROPERTY_KEYS:
                found.add(key.lower())
            found |= _find_blocked_keys(nested)
    elif isinstance(value, list):
        for item in value:
            found |= _find_blocked_keys(item)
    return found


class EventPayload(BaseModel):
    """One analytics event accepted by ``POST /events``.

    ``timestamp`` is the client-supplied event time (epoch seconds); when omitted
    or zero the ingest layer stamps the current time.
    """

    event_name: str = Field(min_length=1, max_length=200)
    user_id: str = Field(min_length=1, max_length=200)
    properties: dict[str, Any] = Field(default_factory=dict)
    timestamp: float = Field(default=0.0, ge=0.0)

    @field_validator("event_name")
    @classmethod
    def _validate_event_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("event_name must not be blank")
        return cleaned

    @field_validator("properties")
    @classmethod
    def _validate_properties(cls, value: dict[str, Any]) -> dict[str, Any]:
        blocked = _find_blocked_keys(value)
        if blocked:
            raise ValueError(f"properties contain blocked PII keys: {sorted(blocked)}")
        return value

    def to_event(self) -> dict[str, Any]:
        """Materialize a normalized event dict, stamping a timestamp if missing."""
        ts = self.timestamp or time.time()
        return {
            "event_name": self.event_name,
            "user_id": self.user_id,
            "properties": dict(self.properties),
            "timestamp": ts,
        }


class BatchEventPayload(BaseModel):
    """A batch of events accepted by ``POST /events/batch``."""

    events: list[EventPayload] = Field(min_length=1, max_length=1000)


class AlertRulePayload(BaseModel):
    """A user-defined alert rule accepted by ``POST /alerts``."""

    name: str = Field(min_length=1, max_length=200)
    metric: str = Field(
        description="One of: event_rate, error_rate, event_count, unique_users",
    )
    threshold: float = Field(gt=0.0)
    window_seconds: int = Field(default=60, ge=1, le=3600)
    event_name: Optional[str] = Field(
        default=None,
        description="Scope the rule to a single event type (optional)",
    )
    comparison: str = Field(
        default="gt", description="gt (greater-than) or lt (less-than)"
    )

    @field_validator("metric")
    @classmethod
    def _validate_metric(cls, value: str) -> str:
        allowed = {"event_rate", "error_rate", "event_count", "unique_users"}
        if value not in allowed:
            raise ValueError(f"metric must be one of {sorted(allowed)}")
        return value

    @field_validator("comparison")
    @classmethod
    def _validate_comparison(cls, value: str) -> str:
        if value not in {"gt", "lt"}:
            raise ValueError("comparison must be 'gt' or 'lt'")
        return value


class ReplayRequest(BaseModel):
    """Request body for ``POST /replay`` (re-hydrate buffer from the JSONL log)."""

    limit: Optional[int] = Field(
        default=None, ge=1, description="Replay only the last N events"
    )


def validate_event(raw: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize an arbitrary dict into a canonical event.

    Raises :class:`shared_core.errors.ValidationError` (HTTP 400) on malformed
    input so the typed error handler returns a structured response. Used by the
    buffer push path and the replay loop where data may not have flowed through
    the FastAPI request model.
    """
    try:
        payload = EventPayload.model_validate(raw)
    except Exception as exc:  # pydantic ValidationError or value errors
        raise ValidationError(f"Invalid event: {exc}") from exc
    return payload.to_event()
