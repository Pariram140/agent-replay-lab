import pytest

from agent_replay_lab.events import Event, EventType
from agent_replay_lab.recorder import RunRecorder


def test_run_context_records_ordered_lifecycle_events() -> None:
    events: list[Event] = []

    with RunRecorder(events.append, run_id="run-1") as run:
        emitted = run.emit(EventType.MODEL_REQUEST, {"model": "test"})

    assert run.run_id == "run-1"
    assert [event.type for event in events] == [
        EventType.RUN_STARTED,
        EventType.MODEL_REQUEST,
        EventType.RUN_FINISHED,
    ]
    assert [event.sequence for event in events] == [0, 1, 2]
    assert all(event.run_id == "run-1" for event in events)
    assert emitted is events[1]
    assert events[0].payload == {"status": "running"}
    assert events[-1].payload == {"status": "completed"}


def test_nested_steps_parent_events_and_each_other() -> None:
    events: list[Event] = []

    with RunRecorder(events.append) as run:
        with run.step("outer") as outer:
            call = run.emit(EventType.TOOL_CALL, {"name": "search"})
            with run.step("inner") as inner:
                result = run.emit(EventType.TOOL_RESULT, {"count": 1})

    by_type = [(event.type, event) for event in events]
    outer_finish = next(e for t, e in by_type if t is EventType.STEP_FINISHED and e.payload["name"] == "outer")
    inner_start = next(e for t, e in by_type if t is EventType.STEP_STARTED and e.payload["name"] == "inner")
    inner_finish = next(e for t, e in by_type if t is EventType.STEP_FINISHED and e.payload["name"] == "inner")

    assert call.parent_event_id == outer.event_id
    assert inner.parent_event_id == outer.event_id
    assert result.parent_event_id == inner.event_id
    assert inner_finish.parent_event_id == inner.event_id
    assert outer_finish.parent_event_id == outer.event_id
    assert [event.sequence for event in events] == list(range(len(events)))


def test_run_errors_are_recorded_and_propagated() -> None:
    events: list[Event] = []

    with pytest.raises(ValueError, match="bad input"):
        with RunRecorder(events.append):
            raise ValueError("bad input")

    assert [event.type for event in events] == [
        EventType.RUN_STARTED,
        EventType.ERROR,
        EventType.RUN_FINISHED,
    ]
    assert events[1].payload == {"exception_type": "ValueError", "message": "bad input"}
    assert events[-1].payload["status"] == "failed"


def test_step_errors_are_recorded_at_step_and_run_levels() -> None:
    events: list[Event] = []

    with pytest.raises(ZeroDivisionError):
        with RunRecorder(events.append) as run:
            with run.step("compute"):
                1 / 0

    step_start = next(event for event in events if event.type is EventType.STEP_STARTED)
    errors = [event for event in events if event.type is EventType.ERROR]
    step_finish = next(event for event in events if event.type is EventType.STEP_FINISHED)

    assert len(errors) == 2
    assert errors[0].parent_event_id == step_start.event_id
    assert step_finish.parent_event_id == step_start.event_id
    assert step_finish.payload["status"] == "failed"
    assert events[-1].payload["status"] == "failed"


def test_recorder_rejects_events_outside_a_run() -> None:
    recorder = RunRecorder(lambda event: None)

    with pytest.raises(RuntimeError, match="must be active"):
        recorder.emit(EventType.TOOL_CALL, {})

    with recorder:
        pass

    with pytest.raises(RuntimeError, match="must be active"):
        recorder.emit(EventType.TOOL_CALL, {})

    with pytest.raises(RuntimeError, match="only be entered once"):
        recorder.__enter__()


def test_invalid_step_name_does_not_emit_events() -> None:
    events: list[Event] = []

    with RunRecorder(events.append) as run:
        with pytest.raises(ValueError, match="step name"):
            with run.step("  "):
                pass

    assert [event.type for event in events] == [EventType.RUN_STARTED, EventType.RUN_FINISHED]
