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
    parser = argparse.ArgumentParser(prog="agent-replay-lab", description="Inspect locally recorded AI agent runs.")
    parser.add_argument(
        "--database",
        type=Path,
        default=Path(os.environ.get("AGENT_REPLAY_LAB_DB", "agent-replay-lab.sqlite3")),
        help="SQLite event store path (default: AGENT_REPLAY_LAB_DB or ./agent-replay-lab.sqlite3)",
    )
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("runs", help="list recorded runs")
    commands.add_parser("check", help="check SQLite store integrity")
    show_parser = commands.add_parser("show", help="show run metadata and event timeline")
    show_parser.add_argument("run_id", help="run identifier")
    diff_parser = commands.add_parser("diff", help="compare two recorded runs")
    diff_parser.add_argument("left_run_id", help="baseline run ID")
    diff_parser.add_argument("right_run_id", help="run to compare against the baseline")
    export_parser = commands.add_parser("export", help="export one run as newline-delimited JSON")
    export_parser.add_argument("run_id", help="run identifier")
    export_parser.add_argument("output", type=Path, help="new export file path")
    delete_parser = commands.add_parser("delete", help="delete one run and its events")
    delete_parser.add_argument("run_id", help="run identifier")
    delete_parser.add_argument("--yes", action="store_true", help="confirm deletion without prompting")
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


def _diff_runs(store: SQLiteEventStore, left_id: str, right_id: str) -> int:
    from agent_replay_lab.diffing import compare_runs

    diff = compare_runs(store, left_id, right_id)
    if diff.identical:
        print("No differences found.")
        return 0
    first = diff.first_divergence
    assert first is not None
    left_seq = first.left.sequence if first.left else "—"
    right_seq = first.right.sequence if first.right else "—"
    print(f"First divergence: baseline event {left_seq}, compared event {right_seq}")
    for entry in diff.entries:
        left = f"{entry.left.sequence} {entry.left.type.value}" if entry.left else "—"
        right = f"{entry.right.sequence} {entry.right.type.value}" if entry.right else "—"
        print(f"{entry.kind.value:10} baseline [{left}] -> compared [{right}]")
        if entry.left and entry.right:
            print("  baseline:  " + json.dumps(entry.left.payload, sort_keys=True, ensure_ascii=False))
            print("  compared:  " + json.dumps(entry.right.payload, sort_keys=True, ensure_ascii=False))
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
            if args.command == "check":
                store.check_integrity()
                print("Store integrity: ok")
                return 0
            if args.command == "show":
                return _show_run(store, args.run_id)
            if args.command == "diff":
                return _diff_runs(store, args.left_run_id, args.right_run_id)
            if args.command == "export":
                from agent_replay_lab.data import export_run
                destination = export_run(store, args.run_id, args.output)
                print(f"Exported run {args.run_id} to {destination}")
                return 0
            if args.command == "delete":
                if not args.yes:
                    try:
                        answer = input(f"Delete run {args.run_id} and all its events? [y/N] ")
                    except EOFError:
                        print("Use --yes to confirm deletion in a non-interactive shell.", file=sys.stderr)
                        return 2
                    if answer.casefold() not in {"y", "yes"}:
                        print("Deletion cancelled.")
                        return 0
                if not store.delete_run(args.run_id):
                    print(f"Run not found: {args.run_id}", file=sys.stderr)
                    return 1
                print(f"Deleted run {args.run_id}")
                return 0
    except (EventStoreError, sqlite3.Error, OSError, KeyError, ValueError) as exc:
        print(f"Could not process event store {args.database}: {exc}", file=sys.stderr)
        return 2
    return 2
