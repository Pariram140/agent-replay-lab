# Controlled fork replay

A fork copies a source run into a new run ID, records source lineage in the new `run.started` event, and replaces selected model or tool outcomes by request event ID. Source events remain immutable. Forks are persisted transactionally to the same SQLite event store.

```python
from agent_replay_lab.fork import fork_run
from agent_replay_lab.playback import Playback
from agent_replay_lab.storage import SQLiteEventStore

with SQLiteEventStore("./runs.sqlite3") as store:
    source = Playback.load(store, "SOURCE_RUN_ID")
    request = next(call.request for call in source.calls() if call.kind == "tool")
    fork = fork_run(
        source,
        store,
        substitutions={request.event_id: {"result": "substituted"}},
    )
    print(fork.run_id, fork.events[0].payload["fork"]["source_run_id"])
```

The replacement value is stored as the call result in the fork's output event. Forking does not execute a callable, model, or tool. It copies the remainder of the source event sequence unchanged; use the fork as an inspection artifact, not as a claim that downstream events were recomputed from the new value.
