# Storage limits and recovery checks

Each SQLite event store limits an event's serialized payload to 1 MiB by default. Set `max_event_bytes` on `SQLiteEventStore` or `SQLiteRecordingSession` to a different positive byte count. Pass `None` only when the application intentionally needs an unlimited payload size. Oversized appends raise `EventTooLargeError`; batched appends are validated before their transaction begins.

Check a database with:

```shell
agent-replay-lab --database ./runs.sqlite3 check
```

The check runs SQLite's quick integrity check and checks event foreign keys. A newer unsupported schema is rejected with `UnsupportedStoreSchemaVersion`. These checks detect common structural damage; they do not replace backups, and the tool does not attempt to repair a damaged database.
