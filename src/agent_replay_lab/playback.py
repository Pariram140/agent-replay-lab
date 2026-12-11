"""Read-only playback of recorded events and call outcomes."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass

from agent_replay_lab.events import Event, EventType
from agent_replay_lab.storage import SQLiteEventStore, RunSummary


class ReplayError(RuntimeError):
    """Base error raised while inspecting a recording."""


class RecordedCallError(ReplayError):
    """Represents an exception captured for a recorded model or tool call."""

    def __init__(self, exception_type: str, message: str) -> None:
        self.exception_type = exception_type
        self.recorded_message = message
        super().__init__(f"{exception_type}: {message}")


class IncompleteReplayError(ReplayError):
    """Raised when a call has no recorded result or failure."""


@dataclass(frozen=True, slots=True)
class RecordedCall:
    """A recorded model or tool invocation and its outcome, if available."""

    request: Event
    outcome: Event | None

    @property
    def kind(self) -> str:
        return "model" if self.request.type is EventType.MODEL_REQUEST else "tool"

    @property
    def name(self) -> str | None:
        value = self.request.payload.get(self.kind)
        return value if isinstance(value, str) else None

    @property
    def succeeded(self) -> bool | None:
        if self.outcome is None:
            return None
        return self.outcome.type in {EventType.MODEL_RESPONSE, EventType.TOOL_RESULT}

    @property
    def result(self):
        """Return the recorded value or raise the recorded failure."""
        if self.outcome is None:
            raise IncompleteReplayError(
                f"no recorded outcome for {self.kind} call at sequence {self.request.sequence}"
            )
        if self.outcome.type is EventType.ERROR:
            payload = self.outcome.payload
            raise RecordedCallError(
                str(payload.get("exception_type", "Exception")),
                str(payload.get("message", "")),
            )
        if self.outcome.type not in {EventType.MODEL_RESPONSE, EventType.TOOL_RESULT}:
            raise IncompleteReplayError("recorded call has an unsupported outcome event")
        return self.outcome.payload.get("result")


class Playback:
    """Traverse a saved run and reconstruct recorded model/tool outcomes.

    Playback reads only stored events. It never calls a provider, tool, or user
    callable, and does not modify the event store.
    """

    def __init__(self, run: RunSummary, events: Iterable[Event]) -> None:
        self.run = run
        self.run_id = run.run_id
        self._events = tuple(events)
        if any(event.run_id != self.run_id for event in self._events):
            raise ValueError("all playback events must belong to the selected run")
        if tuple(event.sequence for event in self._events) != tuple(range(len(self._events))):
            raise ValueError("playback events must be in contiguous sequence order")

    @classmethod
    def load(cls, store: SQLiteEventStore, run_id: str) -> Playback:
        """Load one run from an open SQLite event store."""
        run = store.get_run(run_id)
        if run is None:
            raise KeyError(f"run not found: {run_id}")
        return cls(run, store.get_events(run_id))

    @property
    def events(self) -> tuple[Event, ...]:
        """Events in their original order."""
        return self._events

    def iter_events(self) -> Iterator[Event]:
        """Iterate the original event sequence without side effects."""
        return iter(self._events)

    def calls(self) -> tuple[RecordedCall, ...]:
        """Pair each model/tool request with its recorded result or failure."""
        outcomes: dict[str, Event] = {}
        requests: list[Event] = []
        for event in self._events:
            if event.type in {EventType.MODEL_REQUEST, EventType.TOOL_CALL}:
                requests.append(event)
            elif event.type in {EventType.MODEL_RESPONSE, EventType.TOOL_RESULT, EventType.ERROR}:
                if event.parent_event_id is not None and event.parent_event_id not in outcomes:
                    outcomes[event.parent_event_id] = event
        return tuple(
            RecordedCall(request, outcomes.get(request.parent_event_id) if request.parent_event_id else None)
            for request in requests
        )
