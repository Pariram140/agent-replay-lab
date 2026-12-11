import json

import pytest

from agent_replay_lab.cli import main
from agent_replay_lab.data import export_run
from agent_replay_lab.events import EventType
from agent_replay_lab.session import SQLiteRecordingSession
from agent_replay_lab.storage import SQLiteEventStore


def test_export_writes_jsonl_and_refuses_overwrite_or_database_path(tmp_path):
    database = tmp_path / "runs.sqlite3"
    destination = tmp_path / "run.jsonl"
    with SQLiteRecordingSession(database, run_id="export-me") as session:
        session.emit(EventType.TOOL_CALL, {"tool": "search"})
    with SQLiteEventStore(database) as store:
        assert export_run(store, "export-me", destination) == destination
        lines = destination.read_text(encoding="utf-8").splitlines()
        assert len(lines) == 3
        assert [json.loads(line)["sequence"] for line in lines] == [0, 1, 2]
        with pytest.raises(FileExistsError):
            export_run(store, "export-me", destination)
        with pytest.raises(ValueError, match="database path"):
            export_run(store, "export-me", database)


def test_export_validates_paths_and_missing_runs(tmp_path):
    database = tmp_path / "runs.sqlite3"
    with SQLiteRecordingSession(database, run_id="present"):
        pass
    with SQLiteEventStore(database) as store:
        with pytest.raises(KeyError, match="missing"):
            export_run(store, "missing", tmp_path / "missing.jsonl")
        with pytest.raises(ValueError, match="parent directory"):
            export_run(store, "present", tmp_path / "absent" / "file.jsonl")


def test_delete_run_removes_only_selected_run_and_requires_confirmation(tmp_path, capsys, monkeypatch):
    database = tmp_path / "runs.sqlite3"
    for run_id in ("keep", "remove"):
        with SQLiteRecordingSession(database, run_id=run_id):
            pass

    monkeypatch.setattr("builtins.input", lambda prompt: "n")
    assert main(["--database", str(database), "delete", "remove"]) == 0
    assert "Deletion cancelled." in capsys.readouterr().out
    assert main(["--database", str(database), "delete", "remove", "--yes"]) == 0
    with SQLiteEventStore(database) as store:
        assert store.get_run("remove") is None
        assert store.get_events("remove") == ()
        assert store.get_run("keep") is not None


def test_delete_run_reports_missing_run(tmp_path, capsys):
    assert main(["--database", str(tmp_path / "runs.sqlite3"), "delete", "missing", "--yes"]) == 1
    assert "Run not found: missing" in capsys.readouterr().err
