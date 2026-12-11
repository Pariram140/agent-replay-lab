from threading import Thread
from urllib.request import urlopen

from agent_replay_lab.events import EventType
from agent_replay_lab.session import SQLiteRecordingSession
from agent_replay_lab.ui import create_server


def test_ui_diff_route_shows_first_divergence(tmp_path):
    path = tmp_path / "runs.sqlite3"
    for run_id, query in (("left", "a"), ("right", "b")):
        with SQLiteRecordingSession(path, run_id=run_id) as session:
            session.emit(EventType.TOOL_CALL, {"tool": "search", "request": {"query": query}})
    server = create_server(str(path), port=0)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with urlopen(f"http://127.0.0.1:{server.server_port}/diff?left=left&right=right") as response:
            body = response.read().decode()
        assert "First divergence" in body
        assert "search" in body
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
