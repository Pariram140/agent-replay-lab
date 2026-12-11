"""Framework-neutral run recording context."""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from typing import Any
from uuid import uuid4

from agent_replay_lab.events import Event, EventType


EventSink = Callable[[Event], None]


class RunRecorder:
    """Emit ordered events for one run to a caller-provided sink."""

    def __init__(self, sink: EventSink, *, run_id: str | None = None) -> None:
        if not callable(sink):
            raise TypeError("sink must be callable")
        self._sink = sink
        self._run_id = run_id or str(uuid4())
        self._sequence = 0
        self._step_stack: list[str] = []
        self._active = False
        self._finished = False

    @property
    def run_id(self) -> str:
        return self._run_id

    def __enter__(self) -> RunRecorder:
        if self._active or self._finished:
            raise RuntimeError("a run recorder can only be entered once")
        self._active = True
        try:
            self._emit(EventType.RUN_STARTED, {"status": "running"}, parent_event_id=None)
        except BaseException:
            self._active = False
            self._finished = True
            raise
        return self

    def __exit__(self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: object) -> bool:
        if not self._active:
            raise RuntimeError("run recorder is not active")
        try:
            if exc is None:
                self._emit(EventType.RUN_FINISHED, {"status": "completed"}, parent_event_id=None)
            else:
                self._emit(
                    EventType.ERROR,
                    {"exception_type": exc_type.__name__ if exc_type else type(exc).__name__, "message": str(exc)},
                    parent_event_id=None,
                )
                self._emit(EventType.RUN_FINISHED, {"status": "failed"}, parent_event_id=None)
        finally:
            self._active = False
            self._finished = True
        return False

    def emit(
        self,
        type: EventType | str,
        payload: Mapping[str, Any],
        *,
        parent_event_id: str | None = None,
    ) -> Event:
        """Record one event, attaching it to the active step when available."""
        self._require_active()
        parent = parent_event_id
        if parent is None and self._step_stack:
            parent = self._step_stack[-1]
        return self._emit(type, payload, parent_event_id=parent)

    @contextmanager
    def step(self, name: str) -> Iterator[Event]:
        """Record a nested operation and parent its events to the step boundary."""
        self._require_active()
        if not isinstance(name, str) or not name.strip():
            raise ValueError("step name must be a non-empty string")

        parent = self._step_stack[-1] if self._step_stack else None
        started = self._emit(EventType.STEP_STARTED, {"name": name}, parent_event_id=parent)
        self._step_stack.append(started.event_id)
        try:
            yield started
        except BaseException as exc:
            self._emit(
                EventType.ERROR,
                {"exception_type": type(exc).__name__, "message": str(exc), "step": name},
                parent_event_id=started.event_id,
            )
            self._emit(
                EventType.STEP_FINISHED,
                {"name": name, "status": "failed"},
                parent_event_id=started.event_id,
            )
            raise
        else:
            self._emit(
                EventType.STEP_FINISHED,
                {"name": name, "status": "completed"},
                parent_event_id=started.event_id,
            )
        finally:
            self._step_stack.pop()

    def _emit(
        self,
        type: EventType | str,
        payload: Mapping[str, Any],
        *,
        parent_event_id: str | None,
    ) -> Event:
        event = Event.create(
            run_id=self._run_id,
            sequence=self._sequence,
            type=type,
            payload=payload,
            parent_event_id=parent_event_id,
        )
        self._sink(event)
        self._sequence += 1
        return event

    def _require_active(self) -> None:
        if not self._active or self._finished:
            raise RuntimeError("run recorder must be active to emit events")
