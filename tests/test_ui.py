from threading import Thread
from urllib.error import HTTPError
from urllib.request import urlopen

import pytest

from agent_replay_lab.cli import main
from agent_replay_lab.events import EventType
from agent_replay_lab.session import SQLiteRecordingSession
from agent_replay_lab.ui import create_server


def _start_ui(database: str):
    server = create_server(database, port=0)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread


def test_local_ui_lists_runs_and_escapes_event_payload(tmp_path):
    path = tmp_path / "runs.sqlite3"
    with SQLiteRecordingSession(path, run_id="run <one>") as session:
        session.emit(EventType.TOOL_CALL, {"input": "<script>alert(1)</script>"})
    server, thread = _start_ui(str(path))
    try:
        with urlopen(f"http://127.0.0.1:{server.server_port}/") as response:
            listing = response.read().decode()
            assert response.headers["X-Content-Type-Options"] == "nosniff"
            assert "frame-ancestors 'none'" in response.headers["Content-Security-Policy"]
        assert "run &lt;one&gt;" in listing
        with urlopen(f"http://127.0.0.1:{server.server_port}/runs/run%20%3Cone%3E") as response:
            detail = response.read().decode()
        assert "&lt;script&gt;" in detail
        assert "<script>alert(1)</script>" not in detail
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def test_local_ui_returns_404_for_missing_run_and_unknown_route(tmp_path):
    server, thread = _start_ui(str(tmp_path / "runs.sqlite3"))
    try:
        for path in ("/runs/missing", "/unknown"):
            with pytest.raises(HTTPError) as error:
                urlopen(f"http://127.0.0.1:{server.server_port}{path}")
            assert error.value.code == 404
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def test_server_rejects_non_loopback_and_ipv6_addresses(tmp_path):
    with pytest.raises(ValueError, match="IPv4 loopback"):
        create_server(str(tmp_path / "db.sqlite3"), host="0.0.0.0")
    with pytest.raises(ValueError, match="IPv4 loopback"):
        create_server(str(tmp_path / "db.sqlite3"), host="::1")


def test_ui_command_rejects_non_loopback_address(tmp_path, capsys):
    assert main(["--database", str(tmp_path / "db.sqlite3"), "ui", "--host", "0.0.0.0"]) == 2
    assert "Invalid UI bind address" in capsys.readouterr().err
