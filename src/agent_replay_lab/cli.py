"""Command-line interface for browsing local Agent Replay Lab runs."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sqlite3
import sys
from collections.abc import Sequence

from agent_replay_lab.storage import EventStoreError, SQLiteEventStore


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agent-replay-lab",
        description="Inspect locally recorded AI agent runs.",
    )
    parser.add_argument(
        "--database",
        type=Path,
        default=Path(os.environ.get("AGENT_REPLAY_LAB_DB", "agent-replay-lab.sqlite3")),
        help="SQLite event store path (default: AGENT_REPLAY_LAB_DB or ./agent-replay-lab.sqlite3)",
    )
    commands = parser.add_subparsers(dest="command")

    commands.add_parser("runs", help="list recorded runs")
    show_parser = commands.add_parser("show", help="show run metadata and event timeline")
    show_parser.add_argument("run_id", help="run identifier")
    ui_parser = commands.add_parser("ui", help="browse runs in a local web browser")
    ui_parser.add_argument("--host", default="127.0.0.1", help="IPv4 loopback address (default: 127.0.0.1)")
    ui_parser.add_argument("--port", type=int, default=8765, help="local web server port (default: 8765)")
    return parser


def _list_runs(store: SQLiteEventStore) -> int:
    runs = store.list_runs()
    if not runs:
        print("No recorded runs found.")
        return 0
    print(f"{'RUN ID':36} {'STATUS':12} {'EVENTS':>6} STARTED")
    for run in runs:
        print(f"{run.run_id:36} {run.status:12} {run.event_count:>6} {run.started_at}")
    return 0


def _show_run(store: SQLiteEventStore, run_id: str) -> int:
    run = store.get_run(run_id)
    if run is None:
        print(f"Run not found: {run_id}", file=sys.stderr)
        return 1
    print(f"Run ID:       {run.run_id}")
    print(f"Status:       {run.status}")
    print(f"Started:      {run.started_at}")
    print(f"Finished:     {run.finished_at or 'still running'}")
    print(f"Event count:  {run.event_count}")
    print("Event timeline:")
    for event in store.get_events(run_id):
        print(f"  [{event.sequence:04d}] {event.type.value} at {event.occurred_at}")
        if event.parent_event_id:
            print(f"         parent: {event.parent_event_id}")
        print("         " + json.dumps(event.payload, sort_keys=True, ensure_ascii=False))
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 2
    if args.command == "ui":
        from agent_replay_lab.ui import serve
        try:
            serve(str(args.database), args.host, args.port)
        except ValueError as exc:
            print(f"Invalid UI bind address: {exc}", file=sys.stderr)
            return 2
        return 0
    try:
        with SQLiteEventStore(args.database) as store:
            if args.command == "runs":
                return _list_runs(store)
            if args.command == "show":
                return _show_run(store, args.run_id)
    except (EventStoreError, sqlite3.Error, OSError) as exc:
        print(f"Could not read event store {args.database}: {exc}", file=sys.stderr)
        return 2
    return 2
