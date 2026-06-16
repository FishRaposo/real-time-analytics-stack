"""Tests for event-schema validation."""

import pytest
from pydantic import ValidationError as PydanticValidationError
from shared_core.errors import ValidationError

from services.api.src.schemas import (
    AlertRulePayload,
    BatchEventPayload,
    EventPayload,
    validate_event,
)


def test_valid_event_normalizes():
    payload = EventPayload(event_name="click", user_id="u1")
    event = payload.to_event()
    assert event["event_name"] == "click"
    assert event["user_id"] == "u1"
    assert event["timestamp"] > 0  # stamped when omitted


def test_event_name_stripped():
    payload = EventPayload(event_name="  click  ", user_id="u1")
    assert payload.event_name == "click"


def test_blank_event_name_rejected():
    with pytest.raises(PydanticValidationError):
        EventPayload(event_name="   ", user_id="u1")


def test_missing_user_id_rejected():
    with pytest.raises(PydanticValidationError):
        EventPayload(event_name="click", user_id="")


def test_negative_timestamp_rejected():
    with pytest.raises(PydanticValidationError):
        EventPayload(event_name="click", user_id="u", timestamp=-5)


def test_pii_properties_rejected():
    with pytest.raises(PydanticValidationError):
        EventPayload(
            event_name="login",
            user_id="u",
            properties={"password": "secret"},
        )


def test_nested_pii_properties_rejected():
    # PII buried below the top level must still be rejected.
    with pytest.raises(PydanticValidationError):
        EventPayload(
            event_name="login",
            user_id="u",
            properties={"user": {"profile": {"password": "hunter2"}}},
        )


def test_pii_in_list_of_dicts_rejected():
    with pytest.raises(PydanticValidationError):
        EventPayload(
            event_name="checkout",
            user_id="u",
            properties={"cards": [{"cvv": "123"}]},
        )


def test_widened_pii_keys_rejected():
    for key in ("cvv", "secret", "token"):
        with pytest.raises(PydanticValidationError):
            EventPayload(
                event_name="login",
                user_id="u",
                properties={key: "x"},
            )


def test_non_pii_nested_properties_allowed():
    payload = EventPayload(
        event_name="purchase",
        user_id="u",
        properties={"order": {"items": [{"sku": "A1", "qty": 2}]}},
    )
    assert payload.properties["order"]["items"][0]["sku"] == "A1"


def test_validate_event_helper_success():
    event = validate_event({"event_name": "view", "user_id": "u", "timestamp": 123.0})
    assert event["timestamp"] == 123.0


def test_validate_event_helper_raises_validation_error():
    with pytest.raises(ValidationError):
        validate_event({"event_name": "", "user_id": ""})


def test_batch_payload_requires_events():
    with pytest.raises(PydanticValidationError):
        BatchEventPayload(events=[])


def test_batch_payload_valid():
    batch = BatchEventPayload(events=[{"event_name": "a", "user_id": "u"}])
    assert len(batch.events) == 1


def test_alert_rule_payload_validates_metric():
    with pytest.raises(PydanticValidationError):
        AlertRulePayload(name="x", metric="bogus", threshold=1.0)


def test_alert_rule_payload_validates_comparison():
    with pytest.raises(PydanticValidationError):
        AlertRulePayload(name="x", metric="error_rate", threshold=1.0, comparison="eq")


def test_alert_rule_payload_valid():
    rule = AlertRulePayload(
        name="x", metric="error_rate", threshold=0.5, window_seconds=120
    )
    assert rule.comparison == "gt"
    assert rule.window_seconds == 120
