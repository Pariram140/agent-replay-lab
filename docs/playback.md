# Playback

Playback reads a saved run in its original event sequence and pairs each model or tool request with the result or exception recorded under the same step. It does not invoke models, tools, or other application code.

```python
from agent_replay_lab.playback import Playback
from agent_replay_lab.storage import SQLiteEventStore

with SQLiteEventStore("./runs.sqlite3") as store:
    playback = Playback.load(store, "RUN_ID")
    for event in playback.iter_events():
        print(event.sequence, event.type.value, event.payload)

    for call in playback.calls():
        if call.succeeded is False:
            try:
                call.result
            except Exception as error:
                print("Recorded failure:", error)
        elif call.succeeded:
            print(call.kind, call.name, call.result)
```

A recorded failure is raised as `RecordedCallError`, which exposes the original exception type and message as data. Calls without a recorded outcome raise `IncompleteReplayError`. Playback is read-only; controlled fork replay is a separate feature.
