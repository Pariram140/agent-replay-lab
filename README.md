# Agent Replay Lab

Agent Replay Lab is a Python-first, open-source, local-first toolkit for recording, inspecting, and replaying AI agent executions.

The planned core includes SDK instrumentation, an immutable event model, a recorder, a SQLite event store, a CLI and basic local UI, playback and controlled fork replay, execution diffing, and redaction and security controls.

## Development status

The package foundation, versioned event model, run context, model/tool instrumentation, local SQLite event store with payload limits and integrity checks, managed recording with pre-persistence redaction, CLI run inspection, comparison, export, deletion and integrity checking, loopback-only local UI with run comparison, read-only event playback, and persisted fork replay are available.

## Development setup

See [CONTRIBUTING.md](CONTRIBUTING.md) for setup and validation. Guides cover the [event model](docs/event-model.md), [instrumentation](docs/instrumentation.md), [SQLite store](docs/sqlite-store.md), [recording lifecycle](docs/recording-lifecycle.md), [CLI](docs/cli.md), [local UI](docs/local-ui.md), [playback](docs/playback.md), [fork replay](docs/fork-replay.md), [run diffing](docs/run-diffing.md), [redaction](docs/redaction.md), [local data management](docs/data-management.md), and [storage safeguards](docs/storage-safeguards.md).

## License

The project license has not yet been selected. Please check back before reusing or redistributing the code.
