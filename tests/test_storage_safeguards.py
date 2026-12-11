import sqlite3

import pytest

from agent_replay_lab.cli import main
from agent_replay_lab.events import EventType
from agent_replay_lab.session import SQLiteRecordingSession
from agent_replay_lab.storage import (
    EventTooLargeError,
    SQLiteEventStore,
    UnsupportedStoreSchemaVersion,
)


def test_event_size_limit_rejects_payload_before_persistence(tmp_path):
    path = tmp_path / "runs.sqlite3"
    with SQLiteEventStore(path, max_event_bytes=128) as store:
        from agent_replay_lab.recorder import RunRecorder
        with pytest.raises(EventTooLargeError, match="configured limit is 128"):
            with RunRecorder(store.append, run_id="bounded") as recorder:
                recorder.emit(EventType.TOOL_CALL, {"input": "x" * 1000})
        events = store.get_events("bounded")
        assert [event.type for event in events] == [
            EventType.RUN_STARTED,
            EventType.ERROR,
            EventType.RUN_FINISHED,
        ]
        assert store.get_run("bounded").status == "failed"


def test_recording_session_accepts_custom_event_size_limit(tmp_path):
    path = tmp_path / "runs.sqlite3"
    with pytest.raises(EventTooLargeError):
        with SQLiteRecordingSession(path, max_event_bytes=128) as session:
            session.emit(EventType.TOOL_CALL, {"input": "x" * 1000})
    with SQLiteEventStore(path) as store:
        assert store.get_run(session.run_id).status == "failed"


def test_store_integrity_check_and_cli_command(tmp_path, capsys):
    path = tmp_path / "runs.sqlite3"
    with SQLiteEventStore(path) as store:
        store.check_integrity()
    assert main(["--database", str(path), "check"]) == 0
    assert capsys.readouterr().out.strip() == "Store integrity: ok"


def test_integrity_check_reports_foreign_key_damage(tmp_path):
    path = tmp_path / "damaged.sqlite3"
    with SQLiteEventStore(path):
        pass
    with sqlite3.connect(path) as connection:
        connection.execute(
            "INSERT INTO events VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            ("orphan", "missing-run", 0, "2026-01-01T00:00:00+00:00", "tool.call", None, 1, "{}"),
        )
    with SQLiteEventStore(path) as store:
        with pytest.raises(Exception, match="foreign-key check failed"):
            store.check_integrity()


def test_incompatible_store_schema_has_clear_diagnostic(tmp_path):
    path = tmp_path / "newer.sqlite3"
    with sqlite3.connect(path) as connection:
        connection.execute("PRAGMA user_version = 999")
    with pytest.raises(UnsupportedStoreSchemaVersion, match="newer than supported"):
        SQLiteEventStore(path)


def test_size_limit_configuration_is_validated():
    with pytest.raises(ValueError, match="at least 128"):
        SQLiteEventStore(":memory:", max_event_bytes=0)
    with SQLiteEventStore(":memory:", max_event_bytes=None) as store:
        assert store.max_event_bytes is None
