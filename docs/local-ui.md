# Local run UI

Start the browser interface against a local event database:

```shell
agent-replay-lab --database ./runs.sqlite3 ui
```

Open the printed address in a browser. The server binds only to an IPv4 loopback address by default and rejects non-loopback addresses. It displays run summaries and event payloads from the SQLite store. Payloads are HTML-escaped, and responses include a restrictive content security policy and a content-type protection header.

Choose a different available port with `--port`. Keep this interface local because recorded events may contain sensitive information. Redaction controls are planned separately.
