# Agent Replay Lab

Agent Replay Lab is a Python-first, open-source, local-first toolkit for recording, inspecting, and replaying AI agent executions.

The planned core includes SDK instrumentation, an immutable event model, a recorder, a SQLite event store, a CLI and basic local UI, playback and controlled fork replay, execution diffing, and redaction and security controls.

## Development status

The package foundation, versioned event model, run context, model/tool instrumentation, local SQLite event store, managed recording session, CLI run inspection, loopback-only local run UI, and read-only event playback are available. Controlled fork replay remains in development.

## Development setup

See [CONTRIBUTING.md](CONTRIBUTING.md) for setup and validation. Guides cover the [event model](docs/event-model.md), [instrumentation](docs/instrumentation.md), [SQLite store](docs/sqlite-store.md), [recording lifecycle](docs/recording-lifecycle.md), [CLI](docs/cli.md), [local UI](docs/local-ui.md), and [playback](docs/playback.md).

## License

The project license has not yet been selected. Please check back before reusing or redistributing the code.
