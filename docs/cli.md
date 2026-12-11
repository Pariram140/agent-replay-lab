# Command-line interface

The package installs the agent-replay-lab command. If no database path is supplied, it reads AGENT_REPLAY_LAB_DB or uses agent-replay-lab.sqlite3 in the current directory.

List local recordings:

    agent-replay-lab --database ./runs.sqlite3 runs

Inspect a run and its ordered event timeline:

    agent-replay-lab --database ./runs.sqlite3 show RUN_ID

The show command prints run status, start/finish timestamps, event count, payloads, and parent event IDs. It never replays or invokes a model or tool.
