# Redaction

Pass a `Redactor` to `SQLiteRecordingSession` to redact event payloads before the recorder's events reach SQLite:

```python
from agent_replay_lab import Redactor, SQLiteRecordingSession

redactor = Redactor(
    secrets=[your_api_key],
    fields={"customer_email", "private_note"},
)
with SQLiteRecordingSession("./runs.sqlite3", redactor=redactor) as recording:
    recording.emit("tool.call", {"customer_email": "person@example.test"})
```

Configured secret strings are replaced wherever they occur in payload strings. Configured field names are matched recursively in mappings, case insensitively; defaults cover common credential keys such as `authorization`, `api_key`, `password`, `secret`, and `token`. The default replacement is `[REDACTED]`. Set additional field names and secrets for your application.

Redaction happens in the recording session's event sink before each append, so persisted events, playback, CLI inspection, and the local UI see redacted content. The immutable event returned directly from `emit` is the recorder's original in-memory event. Avoid logging that value separately if your payload may contain secrets. Redaction is a configurable safeguard, not a substitute for reviewing what your application captures.
