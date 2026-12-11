# Command-line interface

The installed `agent-replay-lab` command uses the path passed with `--database`, the `AGENT_REPLAY_LAB_DB` environment variable, or `./agent-replay-lab.sqlite3` in that order.

```shell
agent-replay-lab --database ./runs.sqlite3 runs
agent-replay-lab --database ./runs.sqlite3 show RUN_ID
agent-replay-lab --database ./runs.sqlite3 diff BASELINE_ID COMPARED_ID
agent-replay-lab --database ./runs.sqlite3 check
agent-replay-lab --database ./runs.sqlite3 export RUN_ID ./run.jsonl
agent-replay-lab --database ./runs.sqlite3 delete RUN_ID
agent-replay-lab --database ./runs.sqlite3 ui
```

The `show` command prints run status, timestamps, event count, payloads, and parent event IDs. It does not invoke a model or tool. `diff` reports the first divergence and all subsequent changed, added, removed, and reordered events. `check` runs SQLite and event foreign-key integrity checks. `export` creates a new JSONL file and refuses to overwrite existing files or the database. `delete` removes only one run and asks for confirmation; use `--yes` for an intentional non-interactive deletion. `ui` starts the local browser on IPv4 loopback; non-loopback binds are rejected.
