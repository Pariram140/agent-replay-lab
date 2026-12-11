from agent_replay_lab.diffing import DiffKind, compare_runs
from agent_replay_lab.events import EventType
from agent_replay_lab.session import SQLiteRecordingSession
from agent_replay_lab.storage import SQLiteEventStore


def _record(path, run_id, actions):
    with SQLiteRecordingSession(path, run_id=run_id) as session:
        for name, payload in actions:
            with session.step(name):
                session.emit(EventType.TOOL_CALL, {"tool": name, "request": payload})
                session.emit(EventType.TOOL_RESULT, {"tool": name, "result": payload})


def test_identical_runs_ignore_generated_ids_and_timestamps(tmp_path):
    path = tmp_path / "runs.sqlite3"
    actions = [("lookup", {"query": "alpha"})]
    _record(path, "one", actions)
    _record(path, "two", actions)
    with SQLiteEventStore(path) as store:
        diff = compare_runs(store, "one", "two")
    assert diff.identical
    assert diff.first_divergence is None


def test_diff_identifies_changed_payload_and_first_divergence(tmp_path):
    path = tmp_path / "runs.sqlite3"
    _record(path, "one", [("lookup", {"query": "alpha"})])
    _record(path, "two", [("lookup", {"query": "beta"})])
    with SQLiteEventStore(path) as store:
        diff = compare_runs(store, "one", "two")
    assert diff.first_divergence is not None
    assert diff.first_divergence.kind is DiffKind.CHANGED
    assert diff.first_divergence.left.payload["request"] == {"query": "alpha"}
    assert diff.first_divergence.right.payload["request"] == {"query": "beta"}


def test_diff_reports_inserted_missing_and_reordered_steps(tmp_path):
    path = tmp_path / "runs.sqlite3"
    _record(path, "baseline", [("first", {}), ("second", {})])
    _record(path, "inserted", [("first", {}), ("extra", {}), ("second", {})])
    _record(path, "reordered", [("second", {}), ("first", {})])
    with SQLiteEventStore(path) as store:
        added = compare_runs(store, "baseline", "inserted")
        reordered = compare_runs(store, "baseline", "reordered")
    assert any(entry.kind is DiffKind.ADDED for entry in added.entries)
    assert added.first_divergence is not None
    assert any(entry.kind is DiffKind.REORDERED for entry in reordered.entries)
