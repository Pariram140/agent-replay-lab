"""Immutable, versioned events used by recordings."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from enum import Enum
import json
from collections.abc import Mapping
from typing import Any
from uuid import uuid4

CURRENT_EVENT_SCHEMA_VERSION = 1


class EventType(str, Enum):
    """Kinds of events captured during an agent run."""

    RUN_STARTED = "run.started"
    RUN_FINISHED = "run.finished"
    STEP_STARTED = "step.started"
    STEP_FINISHED = "step.finished"
    MODEL_REQUEST = "model.request"
    MODEL_RESPONSE = "model.response"
    TOOL_CALL = "tool.call"
    TOOL_RESULT = "tool.result"
    STATE_SNAPSHOT = "state.snapshot"
    ERROR = "error"


def _parse_payload(payload_json: str) -> dict[str, Any]:
    if not isinstance(payload_json, str):
        raise TypeError("payload_json must be a string")

    def reject_constant(value: str) -> None:
        raise ValueError(f"invalid JSON constant: {value}")

    try:
        payload = json.loads(payload_json, parse_constant=reject_constant)
    except (json.JSONDecodeError, TypeError) as exc:
        raise ValueError("payload_json must contain valid JSON") from exc

    if not isinstance(payload, dict):
        raise ValueError("event payload must be a JSON object")
    return payload


def _serialize_payload(payload: Mapping[str, Any]) -> str:
    if not isinstance(payload, Mapping):
        raise TypeError("payload must be a mapping")
    try:
        return json.dumps(
            dict(payload),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )
    except (TypeError, ValueError) as exc:
        raise ValueError("payload must contain JSON-serializable values") from exc


@dataclass(frozen=True, slots=True)
class Event:
    """A single immutable, serializable event in an agent execution."""

    event_id: str
    run_id: str
    sequence: int
    occurred_at: str
    type: EventType
    payload_json: str
    parent_event_id: str | None = None
    schema_version: int = CURRENT_EVENT_SCHEMA_VERSION

    def __post_init__(self) -> None:
        for field_name in ("event_id", "run_id"):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field_name} must be a non-empty string")

        if isinstance(self.sequence, bool) or not isinstance(self.sequence, int) or self.sequence < 0:
            raise ValueError("sequence must be a non-negative integer")

        if not isinstance(self.type, EventType):
            raise TypeError("type must be an EventType")

        if self.parent_event_id is not None and (
            not isinstance(self.parent_event_id, str) or not self.parent_event_id.strip()
        ):
            raise ValueError("parent_event_id must be a non-empty string when provided")

        if (
            isinstance(self.schema_version, bool)
            or not isinstance(self.schema_version, int)
            or self.schema_version != CURRENT_EVENT_SCHEMA_VERSION
        ):
            raise ValueError(f"unsupported event schema version: {self.schema_version!r}")

        if not isinstance(self.occurred_at, str):
            raise TypeError("occurred_at must be an ISO 8601 string")
        try:
            parsed_timestamp = datetime.fromisoformat(self.occurred_at.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("occurred_at must be a valid ISO 8601 timestamp") from exc
        if parsed_timestamp.tzinfo is None or parsed_timestamp.utcoffset() is None:
            raise ValueError("occurred_at must include a timezone")

        _parse_payload(self.payload_json)

    @property
    def payload(self) -> dict[str, Any]:
        """Return a fresh payload object so callers cannot mutate the event."""
        return _parse_payload(self.payload_json)

    @classmethod
    def create(
        cls,
        *,
        run_id: str,
        sequence: int,
        type: EventType | str,
        payload: Mapping[str, Any],
        parent_event_id: str | None = None,
        event_id: str | None = None,
        occurred_at: datetime | None = None,
    ) -> Event:
        event_type = type if isinstance(type, EventType) else EventType(type)
        timestamp = occurred_at or datetime.now(UTC)
        if timestamp.tzinfo is None or timestamp.utcoffset() is None:
            raise ValueError("occurred_at must include a timezone")
        return cls(
            event_id=event_id or str(uuid4()),
            run_id=run_id,
            sequence=sequence,
            occurred_at=timestamp.isoformat(),
            type=event_type,
            payload_json=_serialize_payload(payload),
            parent_event_id=parent_event_id,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "event_id": self.event_id,
            "run_id": self.run_id,
            "sequence": self.sequence,
            "occurred_at": self.occurred_at,
            "type": self.type.value,
            "parent_event_id": self.parent_event_id,
            "payload": self.payload,
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"), ensure_ascii=False)

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> Event:
        if not isinstance(value, Mapping):
            raise TypeError("event data must be a mapping")

        required = {"schema_version", "event_id", "run_id", "sequence", "occurred_at", "type", "payload"}
        missing = required - value.keys()
        if missing:
            raise ValueError(f"missing event fields: {', '.join(sorted(missing))}")

        schema_version = value["schema_version"]
        if (
            isinstance(schema_version, bool)
            or not isinstance(schema_version, int)
            or schema_version != CURRENT_EVENT_SCHEMA_VERSION
        ):
            raise ValueError(f"unsupported event schema version: {schema_version!r}")

        payload = value["payload"]
        if not isinstance(payload, Mapping):
            raise ValueError("event payload must be a JSON object")

        return cls(
            event_id=value["event_id"],
            run_id=value["run_id"],
            sequence=value["sequence"],
            occurred_at=value["occurred_at"],
            type=EventType(value["type"]),
            payload_json=_serialize_payload(payload),
            parent_event_id=value.get("parent_event_id"),
            schema_version=schema_version,
        )

    @classmethod
    def from_json(cls, value: str) -> Event:
        try:
            parsed = json.loads(value)
        except (json.JSONDecodeError, TypeError) as exc:
            raise ValueError("event JSON is invalid") from exc
        if not isinstance(parsed, Mapping):
            raise ValueError("event JSON must contain an object")
        return cls.from_dict(parsed)
