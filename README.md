# Agent Replay Lab

Agent Replay Lab is a Python-first, open-source, local-first toolkit for recording, inspecting, and replaying AI agent executions.

The planned core includes SDK instrumentation, an immutable event model, a recorder, a SQLite event store, a CLI and basic local UI, playback and controlled fork replay, execution diffing, and redaction and security controls.

## Development status

The package foundation, versioned event model, run context, model/tool instrumentation, local SQLite event store, managed recording session, and CLI run inspection are available. Playback and local UI are still in development.

## Development setup

See [CONTRIBUTING.md](CONTRIBUTING.md) for setup and validation. The [event model guide](docs/event-model.md) documents event serialization, the [instrumentation guide](docs/instrumentation.md) covers model and tool wrappers, the [SQLite store guide](docs/sqlite-store.md) describes local persistence, and the [recording lifecycle guide](docs/recording-lifecycle.md) covers managed start/flush/close behavior, and the [CLI guide](docs/cli.md) covers run listing and inspection.

## License

The project license has not yet been selected. Please check back before reusing or redistributing the code.
