# Agent Replay Lab

Agent Replay Lab is an open-source, Python-first, local-first toolkit for recording, inspecting, comparing, and replaying AI agent executions.

## Quickstart

Python 3.11 or newer is required. Clone the repository, then install the package and its test tools:

```shell
python -m pip install -e ".[test]"
```

Create a small recording with the built-in instrumentation wrapper:

```python
from agent_replay_lab import (
    EventType,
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
    model = instrument_model_call(recording.recorder, demo_model, model="demo")
    response = model("Show me a recorded example")
    recording.emit(EventType.STATE_SNAPSHOT, {"phase": "finished"})

print(response)
```

Inspect it and check the database:

```shell
agent-replay-lab --database ./runs.sqlite3 runs
agent-replay-lab --database ./runs.sqlite3 show quickstart
agent-replay-lab --database ./runs.sqlite3 check
```

Use the local UI with `agent-replay-lab --database ./runs.sqlite3 ui`. It binds to IPv4 loopback by default.

Read [docs/quickstart.md](docs/quickstart.md) for playback and controlled fork replay examples.

## Supported instrumentation

The current instrumentation API wraps synchronous and asynchronous Python callables for model and tool operations. It is provider-neutral; there are no framework-specific SDK adapters yet. Custom serializers let integrations choose which inputs and outputs to capture.

## Project status

Available features include a versioned immutable event model, run and step recording, SQLite persistence, CLI and local UI, read-only playback, persisted fork replay with output substitution, run diffing, pre-persistence redaction, export and per-run deletion, and configurable payload limits with store checks.

See [docs/README.md](docs/README.md) for the event model, APIs, workflows, and known limitations.

## Development and CI

See [CONTRIBUTING.md](CONTRIBUTING.md) for setup and contribution guidance. Pull requests build and test on Python 3.11, 3.12, 3.13, and 3.14. CI also installs the built wheel and source distribution in fresh environments and checks the installed CLI entry point.

## Releases

See [docs/releasing.md](docs/releasing.md) for the versioned release checklist. The license has not yet been selected, so publishing is not yet ready.

## License

The project license has not yet been selected. Please check back before reusing or redistributing the code.
