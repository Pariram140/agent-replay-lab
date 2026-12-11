from agent_replay_lab.cli import main
from agent_replay_lab.events import EventType
from agent_replay_lab.session import SQLiteRecordingSession


def test_diff_command_prints_first_divergence(tmp_path, capsys):
    path = tmp_path / "runs.sqlite3"
    with SQLiteRecordingSession(path, run_id="left") as session:
        session.emit(EventType.TOOL_CALL, {"tool": "lookup", "request": {"q": "left"}})
    with SQLiteRecordingSession(path, run_id="right") as session:
        session.emit(EventType.TOOL_CALL, {"tool": "lookup", "request": {"q": "right"}})
    assert main(["--database", str(path), "diff", "left", "right"]) == 0
    assert "First divergence:" in capsys.readouterr().out
