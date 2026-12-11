"""Safe, explicit operations for local recording data."""

from __future__ import annotations

import json
import os
from pathlib import Path

from agent_replay_lab.storage import SQLiteEventStore


def export_run(
    store: SQLiteEventStore,
    run_id: str,
    destination: str | Path,
) -> Path:
    """Write one run as JSON Lines without overwriting existing files or the DB."""
    events = store.get_events(run_id)
    if not events:
        if store.get_run(run_id) is None:
            raise KeyError(f"run not found: {run_id}")
    target = Path(destination)
    if not str(destination):
        raise ValueError("export path must not be empty")
    if not target.parent.exists() or not target.parent.is_dir():
        raise ValueError("export parent directory must already exist")
    if store.path != ":memory:" and target.resolve() == Path(store.path).resolve():
        raise ValueError("export path must not be the event database path")

    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as output:
            for event in events:
                output.write(event.to_json())
                output.write("\n")
    except BaseException:
        try:
            target.unlink()
        except OSError:
            pass
        raise
    return target
