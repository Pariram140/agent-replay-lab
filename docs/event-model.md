# Event model (schema version 1)

An event is the immutable unit stored by Agent Replay Lab. Events carry a run identifier, monotonically assigned sequence number, timezone-aware timestamp, event type, optional parent event, and JSON-object payload.

## Event types

- `run.started` and `run.finished`
- `step.started` and `step.finished`
- `model.request` and `model.response`
- `tool.call` and `tool.result`
- `state.snapshot`
- `error`

## Serialization

The Python API exposes `Event.create(...)`, `Event.to_dict()`, `Event.to_json()`, `Event.from_dict(...)`, and `Event.from_json(...)`. Payload JSON is stored canonically in the frozen event object; reading `event.payload` returns a fresh object. This prevents callers from changing a recorded event through a nested mutable mapping.

Every serialized event includes `schema_version`. Unsupported schema versions are rejected explicitly so future migrations can be introduced without silently misreading old records. Timestamps must include a timezone. Sequence assignment policy is owned by the recorder and is not part of the event model.

The run-context API emits step boundary events for nested operations. Child events point to the active step's start event through `parent_event_id`.
