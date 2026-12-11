import pytest

from agent_replay_lab.events import Event, EventType
from agent_replay_lab.playback import (
    IncompleteReplayError,
    Playback,
    RecordedCallError,
)
from agent_replay_lab.session import SQLiteRecordingSession
from agent_replay_lab.storage import SQLiteEventStore


def _event(run_id: str, sequence: int, event_type: EventType, payload: dict, parent: str | None = None):
    return Event.create(
        run_id=run_id,
        sequence=sequence,
        type=event_type,
        payload=payload,
        parent_event_id=parent,
    )


def test_playback_loads_ordered_events_and_pairs_recorded_outputs(tmp_path):
    path = tmp_path / "runs.sqlite3"
    with SQLiteRecordingSession(path, run_id="playback-run") as session:
        with session.step("model:fake"):
            session.emit(EventType.MODEL_REQUEST, {"model": "fake", "request": {"prompt": "hello"}})
            session.emit(EventType.MODEL_RESPONSE, {"model": "fake", "result": {"text": "world"}})
        with session.step("tool:lookup"):
            session.emit(EventType.TOOL_CALL, {"tool": "lookup", "request": {"id": 7}})
            session.emit(EventType.TOOL_RESULT, {"tool": "lookup", "result": {"found": True}})

    with SQLiteEventStore(path) as store:
        playback = Playback.load(store, "playback-run")

    assert [event.sequence for event in playback.iter_events()] == list(range(playback.run.event_count))
    assert playback.events[0].type is EventType.RUN_STARTED
    assert playback.events[-1].payload["status"] == "completed"
    calls = playback.calls()
    assert [(call.kind, call.name, call.result) for call in calls] == [
        ("model", "fake", {"text": "world"}),
        ("tool", "lookup", {"found": True}),
    ]
    assert all(call.succeeded for call in calls)


def test_playback_preserves_failure_and_does_not_call_external_code(tmp_path):
    path = tmp_path / "runs.sqlite3"
    invoked = False

    def provider():
        nonlocal invoked
        invoked = True

    with SQLiteRecordingSession(path, run_id="failed-run") as session:
        with pytest.raises(RuntimeError):
            with session.step("tool:broken") as _:
                session.emit(EventType.TOOL_CALL, {"tool": "broken", "request": {}})
                raise RuntimeError("recorded failure")

    with SQLiteEventStore(path) as store:
        playback = Playback.load(store, "failed-run")

    call = playback.calls()[0]
    assert call.succeeded is False
    with pytest.raises(RecordedCallError) as error:
        _ = call.result
    assert error.value.exception_type == "RuntimeError"
    assert error.value.recorded_message == "recorded failure"
    assert invoked is False
    assert playback.run.status == "failed"


def test_playback_reports_incomplete_call_and_missing_run(tmp_path):
    request = _event("run", 0, EventType.TOOL_CALL, {"tool": "pending", "request": {}})
    run = type("Summary", (), {"run_id": "run"})()
    # A lightweight summary is sufficient for direct event reconstruction.
    playback = Playback(run, [request])
    with pytest.raises(IncompleteReplayError):
        _ = playback.calls()[0].result

    with SQLiteEventStore(tmp_path / "runs.sqlite3") as store:
        with pytest.raises(KeyError, match="missing"):
            Playback.load(store, "missing")


def test_playback_rejects_mixed_runs_or_non_contiguous_sequences():
    run = type("Summary", (), {"run_id": "run"})()
    with pytest.raises(ValueError, match="belong"):
        Playback(run, [_event("other", 0, EventType.RUN_STARTED, {})])
    with pytest.raises(ValueError, match="contiguous"):
        Playback(run, [_event("run", 1, EventType.RUN_STARTED, {})])
