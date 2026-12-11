import sqlite3

import pytest

from agent_replay_lab.events import Event, EventType
from agent_replay_lab.recorder import RunRecorder
from agent_replay_lab.storage import (
    EventStoreError,
    SQLiteEventStore,
    UnsupportedStoreSchemaVersion,
)


def test_recorder_events_survive_store_restart(tmp_path) -> None:
    path = tmp_path / "runs" / "events.sqlite3"
    with SQLiteEventStore(path) as store:
        with RunRecorder(store.append, run_id="run-1") as run:
            with run.step("search"):
                run.emit(EventType.TOOL_CALL, {"query": "open"})
                run.emit(EventType.TOOL_RESULT, {"count": 3})

    with SQLiteEventStore(path) as reopened:
        summary = reopened.get_run("run-1")
        events = reopened.get_events("run-1")

    assert summary is not None
    assert summary.status == "completed"
    assert summary.event_count == 6
    assert [event.sequence for event in events] == list(range(6))
    assert events[0].type is EventType.RUN_STARTED
    assert events[-1].type is EventType.RUN_FINISHED
    assert events[2].payload == {"query": "open"}
    assert events[2].parent_event_id == events[1].event_id


def test_append_many_is_atomic_on_invalid_sequence(tmp_path) -> None:
    with SQLiteEventStore(tmp_path / "events.sqlite3") as store:
        started = Event.create(run_id="run-1", sequence=0, type=EventType.RUN_STARTED, payload={})
        invalid_finish = Event.create(
            run_id="run-1",
            sequence=2,
            type=EventType.RUN_FINISHED,
            payload={"status": "completed"},
        )

        with pytest.raises(EventStoreError, match="expected event sequence 1"):
            store.append_many([started, invalid_finish])

        assert store.get_run("run-1") is None
        assert store.get_events("run-1") == ()


def test_store_requires_run_start_and_contiguous_sequence(tmp_path) -> None:
    with SQLiteEventStore(tmp_path / "events.sqlite3") as store:
        orphan = Event.create(run_id="missing", sequence=1, type=EventType.TOOL_CALL, payload={})
        with pytest.raises(EventStoreError, match="run has not started"):
            store.append(orphan)

        start = Event.create(run_id="run-1", sequence=0, type=EventType.RUN_STARTED, payload={})
        store.append(start)
        skipped = Event.create(run_id="run-1", sequence=2, type=EventType.TOOL_CALL, payload={})
        with pytest.raises(EventStoreError, match="expected event sequence 1"):
            store.append(skipped)


def test_store_requires_parent_in_same_run_and_blocks_after_finish(tmp_path) -> None:
    with SQLiteEventStore(tmp_path / "events.sqlite3") as store:
        start = Event.create(run_id="run-1", sequence=0, type=EventType.RUN_STARTED, payload={})
        store.append(start)

        child = Event.create(
            run_id="run-1",
            sequence=1,
            type=EventType.TOOL_CALL,
            payload={},
            parent_event_id="missing",
        )
        with pytest.raises(EventStoreError, match="parent event must already exist"):
            store.append(child)

        finish = Event.create(
            run_id="run-1",
            sequence=1,
            type=EventType.RUN_FINISHED,
            payload={"status": "completed"},
        )
        store.append(finish)
        late = Event.create(run_id="run-1", sequence=2, type=EventType.ERROR, payload={})
        with pytest.raises(EventStoreError, match="already finished"):
            store.append(late)


def test_list_runs_returns_summary_in_reverse_start_order(tmp_path) -> None:
    with SQLiteEventStore(tmp_path / "events.sqlite3") as store:
        for run_id, timestamp in [("run-old", "2026-01-01T00:00:00+00:00"), ("run-new", "2026-01-02T00:00:00+00:00")]:
            store.append(Event.create(
                run_id=run_id,
                sequence=0,
                type=EventType.RUN_STARTED,
                payload={},
                occurred_at=__import__("datetime").datetime.fromisoformat(timestamp),
            ))

        assert [run.run_id for run in store.list_runs()] == ["run-new", "run-old"]
        assert store.get_run("missing") is None


def test_store_rejects_newer_schema_versions(tmp_path) -> None:
    path = tmp_path / "future.sqlite3"
    connection = sqlite3.connect(path)
    connection.execute("PRAGMA user_version = 99")
    connection.close()

    with pytest.raises(UnsupportedStoreSchemaVersion, match="newer than supported"):
        SQLiteEventStore(path)
