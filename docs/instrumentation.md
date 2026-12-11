# Instrumentation adapters

The instrumentation module provides opt-in wrappers for synchronous and asynchronous model and tool callables. It has no dependency on a model provider or agent framework.

For a basic integration, create a RunRecorder with an event sink, wrap a model function with instrument_model_call, and invoke the wrapper inside the run context. The tool equivalent is instrument_tool_call.

By default, wrappers capture positional and keyword arguments and the returned value when they contain JSON-safe data. Unsupported values are represented only by their type name; arbitrary object representations are not recorded. Supply request and response serializer callbacks to choose which provider-specific fields are captured. Wrapper failures are recorded by the run step and then re-raised unchanged.

Pass enabled=False to get the original callable back without wrapping or recording it. Keep instrumentation around model and tool calls opt-in, and avoid passing secrets until redaction is configured.
