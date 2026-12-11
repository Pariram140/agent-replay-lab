import pytest

from agent_replay_lab.events import EventType
from agent_replay_lab.fork import ForkReplayError, fork_run
from agent_replay_lab.playback import Playback
from agent_replay_lab.session import SQLiteRecordingSession
from agent_replay_lab.storage import EventStoreError, SQLiteEventStore


def test_fork_substitutes_output_and_preserves_source(tmp_path):
    path = tmp_path / "runs.sqlite3"
    with SQLiteRecordingSession(path, run_id="source-run") as session:
        with session.step("tool:lookup"):
            request = session.emit(EventType.TOOL_CALL, {"tool": "lookup", "request": {"id": 3}})
            session.emit(EventType.TOOL_RESULT, {"tool": "lookup", "result": {"found": False}})

    with SQLiteEventStore(path) as store:
        source_before = store.get_events("source-run")
        source = Playback.load(store, "source-run")
        fork = fork_run(source, store, substitutions={request.event_id: {"found": True, "source": "manual"}}, fork_run_id="fork-run")
        source_after = store.get_events("source-run")
        calls = fork.calls()
        fork_run_summary = store.get_run("fork-run")

    assert source_before == source_after
    assert fork.run_id == "fork-run"
    assert fork.run.status == "completed"
    assert calls[0].result == {"found": True, "source": "manual"}
    assert calls[0].succeeded is True
    assert fork.events[0].payload["fork"]["source_run_id"] == "source-run"
    assert fork.events[0].payload["fork"]["forked_from_sequence"] == request.sequence
    assert fork_run_summary is not None
    assert fork_run_summary.event_count == source.run.event_count
    assert all(a.event_id != b.event_id for a, b in zip(source.events, fork.events, strict=True))


def test_fork_can_replace_recorded_failure_and_marks_step_complete(tmp_path):
    path = tmp_path / "runs.sqlite3"
    with pytest.raises(RuntimeError, match="tool failed"):
        with SQLiteRecordingSession(path, run_id="failed-source") as session:
            with session.step("tool:broken"):
                request = session.emit(EventType.TOOL_CALL, {"tool": "broken", "request": {}})
                raise RuntimeError("tool failed")

    with SQLiteEventStore(path) as store:
        source = Playback.load(store, "failed-source")
        fork = fork_run(source, store, substitutions={request.event_id: {"recovered": True}})

    assert fork.run.status == "failed"
    assert fork.calls()[0].result == {"recovered": True}
    assert fork.calls()[0].succeeded is True
    step_finish = next(event for event in fork.events if event.type is EventType.STEP_FINISHED)
    assert step_finish.payload["status"] == "completed"


def test_fork_rejects_invalid_requests_and_duplicate_run_ids(tmp_path):
    path = tmp_path / "runs.sqlite3"
    with SQLiteRecordingSession(path, run_id="source") as session:
        with session.step("tool:pending"):
            pending = session.emit(EventType.TOOL_CALL, {"tool": "pending", "request": {}})
        with session.step("tool:complete"):
            complete = session.emit(EventType.TOOL_CALL, {"tool": "complete", "request": {}})
            session.emit(EventType.TOOL_RESULT, {"tool": "complete", "result": "old"})

    with SQLiteEventStore(path) as store:
        source = Playback.load(store, "source")
        with pytest.raises(ForkReplayError, match="unknown"):
            fork_run(source, store, substitutions={"unknown-event": 1})
        with pytest.raises(ForkReplayError, match="at least one"):
            fork_run(source, store, substitutions={})
        with pytest.raises(ForkReplayError, match="no recorded outcome"):
            fork_run(source, store, substitutions={pending.event_id: 2})
        fork_run(source, store, substitutions={complete.event_id: 3}, fork_run_id="fork")
        with pytest.raises(EventStoreError, match="already exists"):
            fork_run(source, store, substitutions={complete.event_id: 4}, fork_run_id="fork")
        assert store.get_run("source") is not None
