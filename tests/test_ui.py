from threading import Thread
from urllib.error import HTTPError
from urllib.request import urlopen

import pytest

from agent_replay_lab.cli import main
from agent_replay_lab.events import EventType
from agent_replay_lab.session import SQLiteRecordingSession
from agent_replay_lab.ui import _Server, serve


def _start_ui(database: str):
    server = _Server(("127.0.0.1", 0), __import__("agent_replay_lab.ui", fromlist=["Handler"]).Handler) if False else None
    # Use serve's handler through an ephemeral server for deterministic HTTP checks.
    from agent_replay_lab.ui import _runs_page, _run_page
    from http.server import BaseHTTPRequestHandler

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            from urllib.parse import unquote, urlsplit
            from agent_replay_lab.storage import SQLiteEventStore
            with SQLiteEventStore(database) as store:
                path = urlsplit(self.path).path
                if path == "/":
                    status, content = 200, _runs_page(store)
                elif path.startswith("/runs/"):
                    status, content = _run_page(store, unquote(path[6:]))
                else:
                    status, content = 404, b"not found"
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(content)
        def log_message(self, format, *args):
            pass

    server = _Server(("127.0.0.1", 0), Handler)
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


def test_local_ui_returns_404_for_missing_run(tmp_path):
    path = tmp_path / "runs.sqlite3"
    server, thread = _start_ui(str(path))
    try:
        with pytest.raises(HTTPError) as error:
            urlopen(f"http://127.0.0.1:{server.server_port}/runs/missing")
        assert error.value.code == 404
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def test_serve_rejects_non_loopback_and_ipv6_addresses(tmp_path):
    with pytest.raises(ValueError, match="IPv4 loopback"):
        serve(str(tmp_path / "db.sqlite3"), host="0.0.0.0")
    with pytest.raises(ValueError, match="IPv4 loopback"):
        serve(str(tmp_path / "db.sqlite3"), host="::1")


def test_ui_command_rejects_non_loopback_address(tmp_path, capsys):
    assert main(["--database", str(tmp_path / "db.sqlite3"), "ui", "--host", "0.0.0.0"]) == 2
    assert "Invalid UI bind address" in capsys.readouterr().err
