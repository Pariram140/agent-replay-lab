# Supported instrumentation

The current API is provider-neutral and wraps Python callables. It does not ship provider- or framework-specific SDK integrations.

- `instrument_model_call(recorder, callable, model=...)` records model request and response events.
- `instrument_tool_call(recorder, callable, tool=...)` records tool call and result events.
- Both support synchronous and asynchronous callables, including callable objects.
- `request_serializer(args, kwargs)` controls captured inputs.
- `response_serializer` or `result_serializer` controls captured outputs.
- `enabled=False` returns the original callable and records nothing.

Successful calls record the callable result and re-raise no changes to its return value. Call failures are recorded and then re-raised. Unsupported objects are represented by type name unless a serializer handles them. Configure redaction on `SQLiteRecordingSession` before storing sensitive data.
