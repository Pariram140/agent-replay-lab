# SQLite event store

SQLiteEventStore stores an append-only event history in a local SQLite database. It exposes append(), append_many(), get_events(), get_run(), and list_runs(). It can be passed directly as the event sink for RunRecorder.

Every run starts with sequence 0. Subsequent sequence numbers must be contiguous, and a parent event must already exist in the same run. Appending a batch is transactional: if any event fails validation, no event in that batch is committed. A run cannot accept additional events after its finish event.

The events table preserves serialized event records and is never updated by the public API. The runs table is a small projection for run status and listing. Database schema version 1 is stored with SQLite user_version. Opening a database created by a newer version fails clearly; schema migrations will be added when the schema changes.

The store uses only Python's standard sqlite3 module. For a managed single-run context, see the [recording lifecycle guide](recording-lifecycle.md). Keep database files local and outside source control.
