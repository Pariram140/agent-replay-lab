"""Append-only SQLite storage for Agent Replay Lab events."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import json
import sqlite3
from threading import RLock
from collections.abc import Iterable

from agent_replay_lab.events import Event, EventType

CURRENT_STORE_SCHEMA_VERSION = 1


class EventStoreError(RuntimeError):
    """Raised when an event cannot be stored consistently."""


class UnsupportedStoreSchemaVersion(EventStoreError):
    """Raised when a database was created by a newer store version."""


class EventTooLargeError(EventStoreError):
    """Raised when an event payload exceeds the configured byte limit."""


@dataclass(frozen=True, slots=True)
class RunSummary:
    run_id: str
    started_at: str
    finished_at: str | None
    status: str
    event_count: int


class SQLiteEventStore:
    """Persist immutable event records in a local SQLite database."""

    def __init__(self, path: str | Path, *, max_event_bytes: int | None = 1_048_576) -> None:
        if max_event_bytes is not None and (
            isinstance(max_event_bytes, bool) or not isinstance(max_event_bytes, int) or max_event_bytes < 128
        ):
            raise ValueError("max_event_bytes must be at least 128 bytes or None")
        self.max_event_bytes = max_event_bytes
        raw_path = str(path)
        if not raw_path:
            raise ValueError("database path must not be empty")
        self.path = raw_path if raw_path == ":memory:" else str(Path(raw_path))
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)

        self._connection = sqlite3.connect(self.path, check_same_thread=False)
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA foreign_keys = ON")
        self._lock = RLock()
        self._closed = False
        self._initialize()

    def _initialize(self) -> None:
        version = self._connection.execute("PRAGMA user_version").fetchone()[0]
        if version > CURRENT_STORE_SCHEMA_VERSION:
            self._connection.close()
            self._closed = True
            raise UnsupportedStoreSchemaVersion(
                f"database schema version {version} is newer than supported version "
                f"{CURRENT_STORE_SCHEMA_VERSION}"
            )
        if version == 0:
            self._connection.executescript(
                """
                CREATE TABLE runs (
                    run_id TEXT PRIMARY KEY,
                    started_at TEXT NOT NULL,
                    finished_at TEXT,
                    status TEXT NOT NULL
                );

                CREATE TABLE events (
                    event_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL REFERENCES runs(run_id),
                    sequence INTEGER NOT NULL,
                    occurred_at TEXT NOT NULL,
                    type TEXT NOT NULL,
                    parent_event_id TEXT,
                    schema_version INTEGER NOT NULL,
                    payload_json TEXT NOT NULL,
                    UNIQUE (run_id, sequence)
                );

                CREATE INDEX events_run_sequence_idx
                    ON events (run_id, sequence);

                PRAGMA user_version = 1;
                """
            )
        elif version != CURRENT_STORE_SCHEMA_VERSION:
            raise UnsupportedStoreSchemaVersion(f"unsupported database schema version: {version}")

    def append(self, event: Event) -> None:
        self.append_many((event,))

    def append_many(self, events: Iterable[Event]) -> None:
        batch = tuple(events)
        if any(not isinstance(event, Event) for event in batch):
            raise TypeError("all stored values must be Event instances")
        if self.max_event_bytes is not None:
            for event in batch:
                payload_size = len(event.payload_json.encode("utf-8"))
                if payload_size > self.max_event_bytes:
                    raise EventTooLargeError(
                        f"event payload is {payload_size} bytes; configured limit is {self.max_event_bytes} bytes"
                    )
        with self._lock:
            self._ensure_open()
            try:
                with self._connection:
                    for event in batch:
                        self._append_locked(event)
            except sqlite3.Error as exc:
                raise EventStoreError(f"SQLite event write failed: {exc}") from exc

    def _append_locked(self, event: Event) -> None:
        run = self._connection.execute(
            "SELECT finished_at FROM runs WHERE run_id = ?",
            (event.run_id,),
        ).fetchone()

        if event.type is EventType.RUN_STARTED:
            if run is not None:
                raise EventStoreError(f"run already exists: {event.run_id}")
            if event.sequence != 0:
                raise EventStoreError("the first event in a run must have sequence 0")
            self._connection.execute(
                "INSERT INTO runs (run_id, started_at, status) VALUES (?, ?, ?)",
                (event.run_id, event.occurred_at, "running"),
            )
        else:
            if run is None:
                raise EventStoreError(f"run has not started: {event.run_id}")
            if run["finished_at"] is not None:
                raise EventStoreError(f"run is already finished: {event.run_id}")

        expected_sequence = self._connection.execute(
            "SELECT COUNT(*) FROM events WHERE run_id = ?",
            (event.run_id,),
        ).fetchone()[0]
        if event.sequence != expected_sequence:
            raise EventStoreError(
                f"expected event sequence {expected_sequence}, received {event.sequence}"
            )

        if event.parent_event_id is not None:
            parent = self._connection.execute(
                "SELECT 1 FROM events WHERE run_id = ? AND event_id = ?",
                (event.run_id, event.parent_event_id),
            ).fetchone()
            if parent is None:
                raise EventStoreError("parent event must already exist in the same run")

        self._connection.execute(
            """
            INSERT INTO events (
                event_id, run_id, sequence, occurred_at, type,
                parent_event_id, schema_version, payload_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                event.event_id,
                event.run_id,
                event.sequence,
                event.occurred_at,
                event.type.value,
                event.parent_event_id,
                event.schema_version,
                event.payload_json,
            ),
        )

        if event.type is EventType.RUN_FINISHED:
            status = event.payload.get("status", "completed")
            if not isinstance(status, str) or not status:
                raise EventStoreError("run finish status must be a non-empty string")
            self._connection.execute(
                "UPDATE runs SET finished_at = ?, status = ? WHERE run_id = ?",
                (event.occurred_at, status, event.run_id),
            )

    def get_run(self, run_id: str) -> RunSummary | None:
        with self._lock:
            self._ensure_open()
            row = self._connection.execute(
                """
                SELECT runs.run_id, runs.started_at, runs.finished_at, runs.status,
                       COUNT(events.event_id) AS event_count
                FROM runs
                LEFT JOIN events ON events.run_id = runs.run_id
                WHERE runs.run_id = ?
                GROUP BY runs.run_id
                """,
                (run_id,),
            ).fetchone()
            return self._to_summary(row) if row is not None else None

    def list_runs(self) -> tuple[RunSummary, ...]:
        with self._lock:
            self._ensure_open()
            rows = self._connection.execute(
                """
                SELECT runs.run_id, runs.started_at, runs.finished_at, runs.status,
                       COUNT(events.event_id) AS event_count
                FROM runs
                LEFT JOIN events ON events.run_id = runs.run_id
                GROUP BY runs.run_id
                ORDER BY runs.started_at DESC, runs.run_id
                """
            ).fetchall()
            return tuple(self._to_summary(row) for row in rows)

    def get_events(self, run_id: str) -> tuple[Event, ...]:
        with self._lock:
            self._ensure_open()
            rows = self._connection.execute(
                """
                SELECT event_id, run_id, sequence, occurred_at, type,
                       parent_event_id, schema_version, payload_json
                FROM events
                WHERE run_id = ?
                ORDER BY sequence
                """,
                (run_id,),
            ).fetchall()
            return tuple(
                Event.from_dict(
                    {
                        "event_id": row["event_id"],
                        "run_id": row["run_id"],
                        "sequence": row["sequence"],
                        "occurred_at": row["occurred_at"],
                        "type": row["type"],
                        "parent_event_id": row["parent_event_id"],
                        "schema_version": row["schema_version"],
                        "payload": json.loads(row["payload_json"]),
                    }
                )
                for row in rows
            )

    def delete_run(self, run_id: str) -> bool:
        """Delete one run and its events transactionally; return false if absent."""
        with self._lock:
            self._ensure_open()
            try:
                with self._connection:
                    exists = self._connection.execute(
                        "SELECT 1 FROM runs WHERE run_id = ?", (run_id,)
                    ).fetchone()
                    if exists is None:
                        return False
                    self._connection.execute("DELETE FROM events WHERE run_id = ?", (run_id,))
                    self._connection.execute("DELETE FROM runs WHERE run_id = ?", (run_id,))
                return True
            except sqlite3.Error as exc:
                raise EventStoreError(f"SQLite run delete failed: {exc}") from exc

    @staticmethod
    def _to_summary(row: sqlite3.Row) -> RunSummary:
        return RunSummary(
            run_id=row["run_id"],
            started_at=row["started_at"],
            finished_at=row["finished_at"],
            status=row["status"],
            event_count=row["event_count"],
        )

    def _ensure_open(self) -> None:
        if self._closed:
            raise EventStoreError("event store is closed")

    def check_integrity(self) -> None:
        """Raise an actionable error if SQLite or event foreign keys fail checks."""
        with self._lock:
            self._ensure_open()
            try:
                results = [row[0] for row in self._connection.execute("PRAGMA quick_check").fetchall()]
                if results != ["ok"]:
                    raise EventStoreError("SQLite integrity check failed: " + "; ".join(results))
                foreign_key_errors = self._connection.execute("PRAGMA foreign_key_check").fetchall()
                if foreign_key_errors:
                    first = foreign_key_errors[0]
                    raise EventStoreError(
                        f"SQLite foreign-key check failed in table {first[0]!r} at row {first[1]!r}"
                    )
            except sqlite3.Error as exc:
                raise EventStoreError(f"SQLite integrity check failed: {exc}") from exc

    def flush(self) -> None:
        """Commit pending SQLite work; appends are committed transactionally."""
        with self._lock:
            self._ensure_open()
            try:
                self._connection.commit()
            except sqlite3.Error as exc:
                raise EventStoreError(f"SQLite flush failed: {exc}") from exc

    def close(self) -> None:
        with self._lock:
            if not self._closed:
                self._connection.close()
                self._closed = True

    def __enter__(self) -> SQLiteEventStore:
        self._ensure_open()
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        self.close()
