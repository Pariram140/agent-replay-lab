# Recording lifecycle

SQLiteRecordingSession composes RunRecorder with SQLiteEventStore. Entering the context opens a run and persists its start event. Emitted events are committed transactionally by SQLiteEventStore. Calling flush() explicitly commits any pending SQLite work. Exiting records a successful or failed run finish, flushes, and closes the database.

Storage write errors are raised to the caller; the session does not silently discard a recording. If opening the run fails, the session closes the store before raising. A session is single-use and cannot accept events or flush after it closes.

The event store commits each append, so flush is primarily a lifecycle boundary and a place to surface database errors before close. Applications that need a long-running store across multiple runs can manage SQLiteEventStore directly.
