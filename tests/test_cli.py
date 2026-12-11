from agent_replay_lab.cli import main
from agent_replay_lab.events import EventType
from agent_replay_lab.session import SQLiteRecordingSession


def test_runs_command_lists_saved_runs(tmp_path, capsys) -> None:
    path = tmp_path / "runs.sqlite3"
    with SQLiteRecordingSession(path, run_id="run-1") as session:
        session.emit(EventType.TOOL_CALL, {"tool": "search"})
    with SQLiteRecordingSession(path, run_id="run-2"):
        pass

    assert main(["--database", str(path), "runs"]) == 0
    output = capsys.readouterr().out
    assert "run-1" in output
    assert "run-2" in output
    assert "completed" in output
    assert "EVENTS" in output


def test_show_command_prints_metadata_and_ordered_timeline(tmp_path, capsys) -> None:
    path = tmp_path / "runs.sqlite3"
    with SQLiteRecordingSession(path, run_id="run-1") as session:
        with session.step("lookup"):
            session.emit(EventType.TOOL_CALL, {"query": "tickets"})

    assert main(["--database", str(path), "show", "run-1"]) == 0
    output = capsys.readouterr().out
    assert "Status:       completed" in output
    assert "Event count:" in output
    assert "[0000] run.started" in output
    assert "tool.call" in output
    assert '"query": "tickets"' in output


def test_show_command_reports_missing_run(tmp_path, capsys) -> None:
    path = tmp_path / "empty.sqlite3"

    assert main(["--database", str(path), "show", "missing"]) == 1
    assert capsys.readouterr().err.strip() == "Run not found: missing"


def test_runs_command_handles_empty_database(tmp_path, capsys) -> None:
    assert main(["--database", str(tmp_path / "empty.sqlite3"), "runs"]) == 0
    assert capsys.readouterr().out.strip() == "No recorded runs found."


def test_command_without_subcommand_shows_help(capsys) -> None:
    assert main([]) == 2
    assert "usage:" in capsys.readouterr().out
