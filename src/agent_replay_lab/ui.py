"""A small, loopback-only browser for locally recorded runs."""

from __future__ import annotations

from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import ip_address
import json
from urllib.parse import parse_qs, unquote, urlsplit

from agent_replay_lab.storage import SQLiteEventStore


def _page(title: str, body: str) -> bytes:
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>{escape(title)}</title>
<style>
body{{font:16px system-ui,sans-serif;max-width:1000px;margin:2rem auto;padding:0 1rem;color:#202124}}
table{{border-collapse:collapse;width:100%}}th,td{{text-align:left;padding:.6rem;border-bottom:1px solid #ddd}}
pre{{white-space:pre-wrap;overflow-wrap:anywhere;background:#f5f5f5;padding:1rem}}
a{{color:#0756a5}}.muted{{color:#555}}
</style></head><body>{body}</body></html>""".encode("utf-8")


def _runs_page(store: SQLiteEventStore) -> bytes:
    runs = store.list_runs()
    if not runs:
        body = "<h1>Agent Replay Lab</h1><p class=\"muted\">No recorded runs found.</p>"
    else:
        rows = "".join(
            "<tr><td><a href=\"/runs/" + escape(run.run_id, quote=True) + "\">"
            + escape(run.run_id) + "</a></td><td>" + escape(run.status)
            + "</td><td>" + str(run.event_count) + "</td><td>" + escape(run.started_at)
            + "</td></tr>"
            for run in runs
        )
        body = (
            "<h1>Agent Replay Lab</h1><p>Recorded runs on this machine.</p>"
            "<table><thead><tr><th>Run ID</th><th>Status</th><th>Events</th>"
            f"<th>Started</th></tr></thead><tbody>{rows}</tbody></table>"
            "<h2>Compare runs</h2><form action=\"/diff\">"
            "<label>Baseline run <input name=\"left\" required></label> "
            "<label>Compared run <input name=\"right\" required></label> "
            "<button type=\"submit\">Compare</button></form>"
        )
    return _page("Agent Replay Lab — Runs", body)


def _run_page(store: SQLiteEventStore, run_id: str) -> tuple[int, bytes]:
    run = store.get_run(run_id)
    if run is None:
        return 404, _page("Run not found", "<h1>Run not found</h1><p><a href=\"/\">Back to runs</a></p>")
    sections = "".join(
        "<section><h2>" + escape(f"{event.sequence:04d} · {event.type.value}")
        + "</h2><p class=\"muted\">" + escape(event.occurred_at)
        + ((" · parent " + escape(event.parent_event_id)) if event.parent_event_id else "")
        + "</p><pre>" + escape(json.dumps(event.payload, sort_keys=True, ensure_ascii=False, indent=2))
        + "</pre></section>"
        for event in store.get_events(run_id)
    )
    body = (
        "<p><a href=\"/\">← All runs</a></p><h1>Run " + escape(run.run_id)
        + "</h1><p>Status: " + escape(run.status) + " · Events: " + str(run.event_count)
        + " · Started: " + escape(run.started_at) + "</p>"
        + (sections or "<p>No events found.</p>")
    )
    return 200, _page(f"Run {run.run_id}", body)


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def create_server(database_path: str, host: str = "127.0.0.1", port: int = 8765) -> ThreadingHTTPServer:
    """Create the browser server after validating its local-only bind address."""
    try:
        address = ip_address(host)
    except ValueError as exc:
        raise ValueError("host must be an IPv4 loopback IP address") from exc
    if address.version != 4 or not address.is_loopback:
        raise ValueError("host must be an IPv4 loopback IP address")

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            parsed = urlsplit(self.path)
            path = parsed.path
            if path == "/":
                with SQLiteEventStore(database_path) as store:
                    status, content = 200, _runs_page(store)
            elif path == "/diff":
                params = parse_qs(parsed.query)
                left_id = params.get("left", [""])[0]
                right_id = params.get("right", [""])[0]
                from agent_replay_lab.diffing import compare_runs
                with SQLiteEventStore(database_path) as store:
                    try:
                        diff = compare_runs(store, left_id, right_id)
                    except KeyError:
                        status, content = 404, _page("Run not found", "<h1>Run not found</h1>")
                    else:
                        if diff.identical:
                            detail = "<p>No differences found.</p>"
                        else:
                            first = diff.first_divergence
                            left_seq = str(first.left.sequence) if first and first.left else "—"
                            right_seq = str(first.right.sequence) if first and first.right else "—"
                            detail = "<p><strong>First divergence:</strong> baseline event " + escape(left_seq) + ", compared event " + escape(right_seq) + "</p>"
                            detail += "".join(
                                "<section><h2>" + escape(entry.kind.value) + "</h2><p>Baseline: "
                                + escape(f"{entry.left.sequence} {entry.left.type.value}" if entry.left else "—")
                                + " · Compared: " + escape(f"{entry.right.sequence} {entry.right.type.value}" if entry.right else "—")
                                + "</p><pre>" + escape(json.dumps({
                                    "baseline": entry.left.payload if entry.left else None,
                                    "compared": entry.right.payload if entry.right else None,
                                }, sort_keys=True, ensure_ascii=False, indent=2)) + "</pre></section>"
                                for entry in diff.entries
                            )
                        status, content = 200, _page("Run comparison", "<p><a href=\"/\">← All runs</a></p><h1>Run comparison</h1>" + detail)
            elif path.startswith("/runs/"):
                run_id = unquote(path[len("/runs/"):])
                if not run_id or "/" in run_id or "\\" in run_id:
                    status, content = 404, _page("Run not found", "<h1>Run not found</h1>")
                else:
                    with SQLiteEventStore(database_path) as store:
                        status, content = _run_page(store, run_id)
            else:
                status, content = 404, _page("Not found", "<h1>Not found</h1>")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(content)

        def log_message(self, format: str, *args: object) -> None:
            return

    return _Server((host, port), Handler)


def serve(database_path: str, host: str = "127.0.0.1", port: int = 8765) -> None:
    """Serve the run browser on an IPv4 loopback address only."""
    server = create_server(database_path, host, port)
    print(f"Agent Replay Lab UI: http://{host}:{server.server_port}/ (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
