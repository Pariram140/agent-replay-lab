# Local data management

Recordings are stored in the SQLite database selected with `--database` or `AGENT_REPLAY_LAB_DB`. The database is local to the machine. It may contain prompts, tool inputs/results and errors; use redaction when recording sensitive content and protect the file with normal operating-system access controls.

Export one run as newline-delimited event JSON:

```shell
agent-replay-lab --database ./runs.sqlite3 export RUN_ID ./run.jsonl
```

Exports create a new file and refuse to overwrite an existing file or the active database.

Delete one run after an interactive confirmation:

```shell
agent-replay-lab --database ./runs.sqlite3 delete RUN_ID
```

For an intentional scripted deletion, pass `--yes`. Deletion removes only that run and its events in one transaction. It cannot be undone except from an external backup.

The CLI does not remove or rewrite the database file itself. Select database and export paths deliberately; no path sandbox is implied. Local UI binds to loopback, but other local processes running as the same user may still access the database. Redaction only affects events recorded with a configured `Redactor`; it does not scrub old recordings or protect unredacted values already exported elsewhere.
