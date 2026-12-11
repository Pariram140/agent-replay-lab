"""Opt-in instrumentation wrappers for model and tool callables."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from functools import wraps
import inspect
import json
from typing import Any

from agent_replay_lab.events import EventType
from agent_replay_lab.recorder import RunRecorder

RequestSerializer = Callable[[tuple[Any, ...], Mapping[str, Any]], Any]
ResultSerializer = Callable[[Any], Any]


def _snapshot(value: Any) -> Any:
    """Return JSON-safe data without exposing arbitrary object reprs."""
    try:
        json.dumps(value, allow_nan=False)
    except (TypeError, ValueError, RecursionError):
        value_type = type(value)
        return {"unserializable_type": f"{value_type.__module__}.{value_type.__qualname__}"}
    return value


def _default_request(args: tuple[Any, ...], kwargs: Mapping[str, Any]) -> Any:
    return _snapshot({"args": list(args), "kwargs": dict(kwargs)})


def _instrument(
    recorder: RunRecorder,
    call: Callable[..., Any],
    *,
    kind: str,
    name: str,
    start_type: EventType,
    result_type: EventType,
    enabled: bool,
    request_serializer: RequestSerializer | None,
    result_serializer: ResultSerializer | None,
) -> Callable[..., Any]:
    if not enabled:
        return call
    if not callable(call):
        raise TypeError("call must be callable")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("instrumentation name must be a non-empty string")

    def request_payload(args: tuple[Any, ...], kwargs: Mapping[str, Any]) -> dict[str, Any]:
        request = (
            request_serializer(args, kwargs)
            if request_serializer is not None
            else _default_request(args, kwargs)
        )
        return {kind: name, "request": _snapshot(request)}

    def result_payload(result: Any) -> dict[str, Any]:
        serialized = result_serializer(result) if result_serializer is not None else result
        return {kind: name, "result": _snapshot(serialized)}

    label = f"{kind}:{name}"
    metadata_target = call if hasattr(call, "__name__") else getattr(call, "__call__", call)
    is_async = inspect.iscoroutinefunction(call) or inspect.iscoroutinefunction(
        getattr(call, "__call__", None)
    )

    if is_async:
        @wraps(metadata_target)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            with recorder.step(label):
                recorder.emit(start_type, request_payload(args, kwargs))
                result = await call(*args, **kwargs)
                recorder.emit(result_type, result_payload(result))
                return result

        return async_wrapper

    @wraps(call)
    def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
        with recorder.step(label):
            recorder.emit(start_type, request_payload(args, kwargs))
            result = call(*args, **kwargs)
            recorder.emit(result_type, result_payload(result))
            return result

    return sync_wrapper


def instrument_model_call(
    recorder: RunRecorder,
    call: Callable[..., Any],
    *,
    model: str,
    enabled: bool = True,
    request_serializer: RequestSerializer | None = None,
    response_serializer: ResultSerializer | None = None,
) -> Callable[..., Any]:
    """Wrap a model callable, recording its request and successful response."""
    return _instrument(
        recorder,
        call,
        kind="model",
        name=model,
        start_type=EventType.MODEL_REQUEST,
        result_type=EventType.MODEL_RESPONSE,
        enabled=enabled,
        request_serializer=request_serializer,
        result_serializer=response_serializer,
    )


def instrument_tool_call(
    recorder: RunRecorder,
    call: Callable[..., Any],
    *,
    tool: str,
    enabled: bool = True,
    request_serializer: RequestSerializer | None = None,
    result_serializer: ResultSerializer | None = None,
) -> Callable[..., Any]:
    """Wrap a tool callable, recording its input and successful result."""
    return _instrument(
        recorder,
        call,
        kind="tool",
        name=tool,
        start_type=EventType.TOOL_CALL,
        result_type=EventType.TOOL_RESULT,
        enabled=enabled,
        request_serializer=request_serializer,
        result_serializer=result_serializer,
    )
