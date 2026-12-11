import pytest

from agent_replay_lab.events import EventType
from agent_replay_lab.session import SQLiteRecordingSession
from agent_replay_lab.storage import EventStoreError, SQLiteEventStore


def test_session_starts_flushes_and_closes_store(tmp_path) -> None:
    path = tmp_path / "session.sqlite3"

    with SQLiteRecordingSession(path, run_id="run-1") as session:
        with session.step("lookup"):
            session.emit(EventType.TOOL_CALL, {"query": "open"})

        session.flush()

    with SQLiteEventStore(path) as store:
        summary = store.get_run("run-1")
        events = store.get_events("run-1")

    assert summary is not None
    assert summary.status == "completed"
    assert [event.type for event in events] == [
        EventType.RUN_STARTED,
        EventType.STEP_STARTED,
        EventType.TOOL_CALL,
        EventType.STEP_FINISHED,
        EventType.RUN_FINISHED,
    ]


def test_session_records_failed_run_and_propagates_exception(tmp_path) -> None:
    path = tmp_path / "failed.sqlite3"

    with pytest.raises(RuntimeError, match="failure"):
        with SQLiteRecordingSession(path, run_id="run-failed") as session:
            session.emit(EventType.MODEL_REQUEST, {"prompt": "test"})
            raise RuntimeError("failure")

    with SQLiteEventStore(path) as store:
        summary = store.get_run("run-failed")
        events = store.get_events("run-failed")

    assert summary is not None and summary.status == "failed"
    assert events[-2].type is EventType.ERROR
    assert events[-1].type is EventType.RUN_FINISHED


def test_store_failure_is_reported_and_session_closes(tmp_path) -> None:
    session = SQLiteRecordingSession(tmp_path / "unavailable.sqlite3", run_id="run-1")
    session.store.close()

    with pytest.raises(EventStoreError, match="closed"):
        session.__enter__()

    with pytest.raises(RuntimeError, match="only be entered once"):
        session.__enter__()


def test_session_cannot_be_reused_after_close(tmp_path) -> None:
    session = SQLiteRecordingSession(tmp_path / "single-use.sqlite3")

    with session:
        pass

    with pytest.raises(RuntimeError, match="only be entered once"):
        session.__enter__()

    with pytest.raises(RuntimeError, match="must be active"):
        session.flush()
