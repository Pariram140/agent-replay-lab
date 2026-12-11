# Run diffing

Compare two saved runs at the command line:

```shell
agent-replay-lab --database ./runs.sqlite3 diff BASELINE_RUN_ID COMPARED_RUN_ID
```

The command reports the first divergent event and all subsequent changed, added, removed, or reordered events. The local browser offers a run comparison form at the bottom of the runs page.

The comparison ignores generated run/event IDs and timestamps, and checks event type, step/model/tool identity, parent-step relationship, and payload. A reordered event sequence is reported separately from inserted or removed events.
