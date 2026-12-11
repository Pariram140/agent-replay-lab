"""Managed recording lifecycle backed by a local SQLite event store."""

from __future__ import annotations

from collections.abc import Mapping
from contextlib import AbstractContextManager
from pathlib import Path
from typing import Any

from agent_replay_lab.events import Event, EventType
from agent_replay_lab.recorder import RunRecorder
from agent_replay_lab.redaction import Redactor
from agent_replay_lab.storage import SQLiteEventStore


class SQLiteRecordingSession(AbstractContextManager["SQLiteRecordingSession"]):
    """Start a run and optionally redact event payloads before SQLite writes."""

    def __init__(
        self,
        database_path: str | Path,
        *,
        run_id: str | None = None,
        redactor: Redactor | None = None,
        max_event_bytes: int | None = 1_048_576,
    ) -> None:
        if redactor is not None and not isinstance(redactor, Redactor):
            raise TypeError("redactor must be a Redactor")
        self.store = SQLiteEventStore(database_path, max_event_bytes=max_event_bytes)
        self.redactor = redactor
        sink = self.store.append if redactor is None else lambda event: self.store.append(redactor.redact_event(event))
        self.recorder = RunRecorder(sink, run_id=run_id)
        self._state = "new"

    @property
    def run_id(self) -> str:
        return self.recorder.run_id

    def __enter__(self) -> SQLiteRecordingSession:
        if self._state != "new":
            raise RuntimeError("a recording session can only be entered once")
        try:
            self.recorder.__enter__()
        except BaseException:
            self.store.close()
            self._state = "closed"
            raise
        self._state = "active"
        return self

    def __exit__(self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: object) -> bool:
        if self._state != "active":
            raise RuntimeError("recording session is not active")
        try:
            return self.recorder.__exit__(exc_type, exc, tb)
        finally:
            try:
                self.store.flush()
            finally:
                self.store.close()
                self._state = "closed"

    def emit(
        self,
        type: EventType | str,
        payload: Mapping[str, Any],
        *,
        parent_event_id: str | None = None,
    ) -> Event:
        return self.recorder.emit(type, payload, parent_event_id=parent_event_id)

    def step(self, name: str):
        return self.recorder.step(name)

    def flush(self) -> None:
        if self._state != "active":
            raise RuntimeError("recording session must be active to flush")
        self.store.flush()
