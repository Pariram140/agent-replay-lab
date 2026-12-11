from dataclasses import FrozenInstanceError
from datetime import UTC, datetime

import pytest

from agent_replay_lab.events import Event, EventType


@pytest.mark.parametrize("event_type", list(EventType))
def test_event_types_create_and_round_trip(event_type: EventType) -> None:
    event = Event.create(
        run_id="run-1",
        sequence=2,
        type=event_type,
        payload={"message": "hello", "count": 3},
        parent_event_id="event-parent",
        event_id="event-2",
        occurred_at=datetime(2026, 1, 2, 3, 4, tzinfo=UTC),
    )

    assert Event.from_json(event.to_json()) == event
    assert event.to_dict()["type"] == event_type.value


def test_event_is_immutable_and_payload_is_a_copy() -> None:
    event = Event.create(run_id="run-1", sequence=0, type="run.started", payload={"state": {"ok": True}})

    with pytest.raises(FrozenInstanceError):
        event.sequence = 1  # type: ignore[misc]

    returned_payload = event.payload
    returned_payload["state"]["ok"] = False
    assert event.payload == {"state": {"ok": True}}


def test_payload_json_is_canonical() -> None:
    event = Event.create(run_id="run-1", sequence=0, type="tool.result", payload={"z": 1, "a": "é"})
    assert event.payload_json == '{"a":"é","z":1}'


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"schema_version": 2}, "unsupported event schema version"),
        ({"event_id": " "}, "event_id must be a non-empty string"),
        ({"sequence": -1}, "sequence must be a non-negative integer"),
        ({"sequence": True}, "sequence must be a non-negative integer"),
        ({"occurred_at": "2026-01-02T03:04:00"}, "must include a timezone"),
        ({"type": "future.event"}, "is not a valid EventType"),
        ({"payload": []}, "payload must be a JSON object"),
    ],
)
def test_from_dict_rejects_invalid_events(changes: dict[str, object], message: str) -> None:
    value: dict[str, object] = {
        "schema_version": 1,
        "event_id": "event-1",
        "run_id": "run-1",
        "sequence": 0,
        "occurred_at": "2026-01-02T03:04:00+00:00",
        "type": "run.started",
        "parent_event_id": None,
        "payload": {},
    }
    value.update(changes)

    with pytest.raises((TypeError, ValueError), match=message):
        Event.from_dict(value)


@pytest.mark.parametrize("payload_json", ["[]", "null", "{broken", '{"a": NaN}'])
def test_event_rejects_invalid_payload_json(payload_json: str) -> None:
    with pytest.raises(ValueError):
        Event(
            event_id="event-1",
            run_id="run-1",
            sequence=0,
            occurred_at="2026-01-02T03:04:00+00:00",
            type=EventType.RUN_STARTED,
            payload_json=payload_json,
        )


def test_from_json_requires_an_object() -> None:
    with pytest.raises(ValueError, match="must contain an object"):
        Event.from_json("[]")
