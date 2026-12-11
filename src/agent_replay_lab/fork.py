"""Create a persisted, isolated fork of a recorded run."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any
from uuid import uuid4

from agent_replay_lab.events import Event, EventType
from agent_replay_lab.playback import Playback
from agent_replay_lab.storage import SQLiteEventStore


class ForkReplayError(ValueError):
    """Raised when a requested fork cannot be constructed safely."""


def fork_run(
    source: Playback,
    store: SQLiteEventStore,
    *,
    substitutions: Mapping[str, Any],
    fork_run_id: str | None = None,
) -> Playback:
    """Persist a derived run with selected recorded call outputs replaced.

    Keys in `substitutions` are source request event IDs. Each replacement is
    applied to that request's result event in a new run. The source is never
    changed and no model, tool, or application callable is invoked.
    """
    if not isinstance(substitutions, Mapping) or not substitutions:
        raise ForkReplayError("at least one request event substitution is required")
    if any(not isinstance(key, str) or not key for key in substitutions):
        raise ForkReplayError("substitution keys must be non-empty request event IDs")

    calls = {call.request.event_id: call for call in source.calls()}
    unknown = set(substitutions) - calls.keys()
    if unknown:
        raise ForkReplayError(f"unknown call request event ID: {sorted(unknown)[0]}")
    for request_id in substitutions:
        if calls[request_id].outcome is None:
            raise ForkReplayError(f"call request has no recorded outcome: {request_id}")

    fork_id = fork_run_id or str(uuid4())
    if not isinstance(fork_id, str) or not fork_id.strip() or fork_id == source.run_id:
        raise ForkReplayError("fork run ID must be non-empty and different from the source run ID")

    new_ids = {event.event_id: str(uuid4()) for event in source.events}
    substitutions_by_outcome = {
        calls[request_id].outcome.event_id: (request_id, substitutions[request_id])
        for request_id in substitutions
    }
    completed_steps = {
        calls[request_id].outcome.parent_event_id
        for request_id in substitutions
        if calls[request_id].outcome.type is EventType.ERROR
    }
    fork_events: list[Event] = []
    substitution_records = [
        {
            "request_event_id": request_id,
            "request_sequence": calls[request_id].request.sequence,
            "outcome_sequence": calls[request_id].outcome.sequence,
        }
        for request_id in substitutions
    ]

    for original in source.events:
        event_type = original.type
        payload = original.payload
        if original.type is EventType.RUN_STARTED:
            payload["fork"] = {
                "source_run_id": source.run_id,
                "forked_from_sequence": min(
                    calls[request_id].request.sequence for request_id in substitutions
                ),
                "substitutions": substitution_records,
            }
        elif original.event_id in substitutions_by_outcome:
            request_id, value = substitutions_by_outcome[original.event_id]
            request = calls[request_id].request
            kind = "model" if request.type is EventType.MODEL_REQUEST else "tool"
            payload = {kind: request.payload.get(kind), "result": value}
            event_type = EventType.MODEL_RESPONSE if kind == "model" else EventType.TOOL_RESULT
        elif original.type is EventType.STEP_FINISHED and original.parent_event_id in completed_steps:
            payload["status"] = "completed"

        occurred_at = datetime.fromisoformat(original.occurred_at.replace("Z", "+00:00"))
        fork_events.append(
            Event.create(
                event_id=new_ids[original.event_id],
                run_id=fork_id,
                sequence=original.sequence,
                occurred_at=occurred_at,
                type=event_type,
                payload=payload,
                parent_event_id=new_ids.get(original.parent_event_id),
            )
        )

    store.append_many(fork_events)
    return Playback.load(store, fork_id)
