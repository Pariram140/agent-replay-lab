"""Compare two recorded runs by event order and payload."""

from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher
from enum import Enum

from agent_replay_lab.events import Event
from agent_replay_lab.storage import RunSummary, SQLiteEventStore


class DiffKind(str, Enum):
    ADDED = "added"
    REMOVED = "removed"
    CHANGED = "changed"
    REORDERED = "reordered"


@dataclass(frozen=True, slots=True)
class DiffEntry:
    kind: DiffKind
    left: Event | None
    right: Event | None


@dataclass(frozen=True, slots=True)
class RunDiff:
    left_run: RunSummary
    right_run: RunSummary
    entries: tuple[DiffEntry, ...]

    @property
    def first_divergence(self) -> DiffEntry | None:
        return self.entries[0] if self.entries else None

    @property
    def identical(self) -> bool:
        return not self.entries


def _identity(event: Event) -> tuple[str, str | None]:
    payload = event.payload
    label = payload.get("name", payload.get("model", payload.get("tool")))
    return event.type.value, label if isinstance(label, str) else None


def _equivalent(left: Event, right: Event, left_events: tuple[Event, ...], right_events: tuple[Event, ...]) -> bool:
    if left.type is not right.type or left.payload != right.payload:
        return False
    left_by_id = {event.event_id: event for event in left_events}
    right_by_id = {event.event_id: event for event in right_events}
    left_parent = left_by_id.get(left.parent_event_id) if left.parent_event_id else None
    right_parent = right_by_id.get(right.parent_event_id) if right.parent_event_id else None
    return (
        (_identity(left_parent) if left_parent else None)
        == (_identity(right_parent) if right_parent else None)
    )


def compare_runs(store: SQLiteEventStore, left_run_id: str, right_run_id: str) -> RunDiff:
    """Compare two runs, ignoring timestamps and generated IDs."""
    left_run = store.get_run(left_run_id)
    right_run = store.get_run(right_run_id)
    if left_run is None:
        raise KeyError(f"run not found: {left_run_id}")
    if right_run is None:
        raise KeyError(f"run not found: {right_run_id}")
    left_events = store.get_events(left_run_id)
    right_events = store.get_events(right_run_id)
    left_keys = tuple(_identity(event) for event in left_events)
    right_keys = tuple(_identity(event) for event in right_events)
    matcher = SequenceMatcher(a=left_keys, b=right_keys, autojunk=False)
    entries: list[DiffEntry] = []

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            for left, right in zip(left_events[i1:i2], right_events[j1:j2], strict=True):
                if not _equivalent(left, right, left_events, right_events):
                    entries.append(DiffEntry(DiffKind.CHANGED, left, right))
        elif tag == "delete":
            entries.extend(DiffEntry(DiffKind.REMOVED, event, None) for event in left_events[i1:i2])
        elif tag == "insert":
            entries.extend(DiffEntry(DiffKind.ADDED, None, event) for event in right_events[j1:j2])
        else:
            left_chunk = left_events[i1:i2]
            right_chunk = right_events[j1:j2]
            if len(left_chunk) == len(right_chunk) and sorted(map(repr, map(_identity, left_chunk))) == sorted(map(repr, map(_identity, right_chunk))):
                for left, right in zip(left_chunk, right_chunk, strict=True):
                    if _identity(left) == _identity(right):
                        if not _equivalent(left, right, left_events, right_events):
                            entries.append(DiffEntry(DiffKind.CHANGED, left, right))
                    else:
                        entries.append(DiffEntry(DiffKind.REORDERED, left, right))
            else:
                paired = min(len(left_chunk), len(right_chunk))
                for index in range(paired):
                    left, right = left_chunk[index], right_chunk[index]
                    if _identity(left) == _identity(right):
                        entries.append(DiffEntry(DiffKind.CHANGED, left, right))
                    else:
                        entries.extend((DiffEntry(DiffKind.REMOVED, left, None), DiffEntry(DiffKind.ADDED, None, right)))
                entries.extend(DiffEntry(DiffKind.REMOVED, event, None) for event in left_chunk[paired:])
                entries.extend(DiffEntry(DiffKind.ADDED, None, event) for event in right_chunk[paired:])

    # SequenceMatcher often describes a move as one removal and one insertion.
    removed = [i for i, entry in enumerate(entries) if entry.kind is DiffKind.REMOVED and entry.left]
    added = [i for i, entry in enumerate(entries) if entry.kind is DiffKind.ADDED and entry.right]
    consumed_added: set[int] = set()
    for removed_index in removed:
        left = entries[removed_index].left
        for added_index in added:
            right = entries[added_index].right
            if added_index not in consumed_added and left and right and _equivalent(left, right, left_events, right_events):
                entries[removed_index] = DiffEntry(DiffKind.REORDERED, left, right)
                consumed_added.add(added_index)
                break
    entries = [entry for i, entry in enumerate(entries) if i not in consumed_added]
    entries.sort(key=lambda entry: (
        entry.left.sequence if entry.left else entry.right.sequence if entry.right else -1,
        entry.right.sequence if entry.right else -1,
    ))
    return RunDiff(left_run, right_run, tuple(entries))
