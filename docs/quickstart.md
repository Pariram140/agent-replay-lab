# End-to-end quickstart

This guide records, inspects, plays back, and forks a deterministic sample run. It uses a local fake model so it needs no API key or network access.

## Install

Clone the repository and install it:

```shell
python -m pip install -e ".[test]"
```

## Record

Save the following as `quickstart.py` and run `python quickstart.py`:

```python
from agent_replay_lab import (
    Redactor,
    SQLiteRecordingSession,
    instrument_model_call,
)


def demo_model(prompt: str) -> dict[str, str]:
    return {"text": f"Demo response to: {prompt}"}


with SQLiteRecordingSession(
    "./runs.sqlite3",
    run_id="quickstart",
    redactor=Redactor(secrets=["demo-secret"]),
) as recording:
    model = instrument_model_call(recording.recorder, demo_model, model="demo-model")
    response = model("Please summarize the local-first design.")
    print(response)
```

The session records lifecycle events and the wrapper records the model request and response. The SQLite store contains the redacted event payloads. The example model is local and deterministic; replace it with a provider callable only after choosing request/result serializers and redaction rules appropriate for that provider.

## Inspect and compare

```shell
agent-replay-lab --database ./runs.sqlite3 runs
agent-replay-lab --database ./runs.sqlite3 show quickstart
agent-replay-lab --database ./runs.sqlite3 check
agent-replay-lab --database ./runs.sqlite3 ui
```

Record a second run with a different `run_id` to compare them:

```shell
agent-replay-lab --database ./runs.sqlite3 diff quickstart SECOND_RUN_ID
```

The UI only listens on loopback by default and displays data already stored in the database.

## Playback and fork replay

Read and substitute a recorded result without running the model again:

```python
from agent_replay_lab import Playback, SQLiteEventStore, fork_run

with SQLiteEventStore("./runs.sqlite3") as store:
    playback = Playback.load(store, "quickstart")
    for call in playback.calls():
        if call.succeeded:
            print(call.kind, call.name, call.result)

    model_call = next(call for call in playback.calls() if call.kind == "model")
    fork = fork_run(
        playback,
        store,
        substitutions={
            model_call.request.event_id: {"text": "A manually substituted answer"}
        },
    )
    print("Fork:", fork.run_id, "from", fork.events[0].payload["fork"]["source_run_id"])
```

The fork is a separate stored run with new event IDs and source lineage. The substituted result appears at the selected call's outcome event. Later source events are copied as recorded; they are not recomputed from the replacement. Neither playback nor fork creation invokes models, tools, or user callables.

## Data and security notes

Recordings can contain prompts, tool data, and exceptions. Configure `Redactor` before recording, store the SQLite file with appropriate OS permissions, and use `export` carefully. Export creates a new JSONL file and refuses to overwrite an existing path. Deletion requires interactive confirmation, or `--yes` in a deliberate script.

Each event payload is capped at 1 MiB by default. Override it through `SQLiteRecordingSession(max_event_bytes=...)` or `SQLiteEventStore(max_event_bytes=...)`; the minimum is 128 bytes so failure metadata can be recorded. Integrity checks report structural problems but do not repair databases.

This project currently provides provider-neutral callable wrappers, not first-party integrations with specific agent SDKs. It does not offer remote storage, hosted execution, automatic recovery, or a guarantee that arbitrary downstream code can be deterministically replayed.
