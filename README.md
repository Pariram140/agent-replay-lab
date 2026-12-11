# Agent Replay Lab

Agent Replay Lab is a Python-first, open-source, local-first toolkit for recording, inspecting, and replaying AI agent executions.

The planned core includes SDK instrumentation, an immutable event model, a recorder, a SQLite event store, a CLI and basic local UI, playback and controlled fork replay, execution diffing, and redaction and security controls.

## Development status

The package foundation, versioned event model, run context, model/tool instrumentation, and local SQLite event store are available. Playback and interfaces are still in development.

## Development setup

See [CONTRIBUTING.md](CONTRIBUTING.md) for setup and validation. The [event model guide](docs/event-model.md) documents event serialization, the [instrumentation guide](docs/instrumentation.md) covers model and tool wrappers, and the [SQLite store guide](docs/sqlite-store.md) describes local persistence.

## License

The project license has not yet been selected. Please check back before reusing or redistributing the code.
