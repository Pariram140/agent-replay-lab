import asyncio

from agent_replay_lab.events import Event, EventType
from agent_replay_lab.instrumentation import instrument_model_call, instrument_tool_call
from agent_replay_lab.recorder import RunRecorder


def test_model_wrapper_records_request_and_response_without_changing_result() -> None:
    events: list[Event] = []

    def model(prompt: str, *, temperature: float = 0.0) -> dict[str, str]:
        return {"text": f"answer to {prompt}", "temperature": str(temperature)}

    with RunRecorder(events.append) as run:
        wrapped = instrument_model_call(run, model, model="fake-model")
        result = wrapped("question", temperature=0.2)

    request = next(event for event in events if event.type is EventType.MODEL_REQUEST)
    response = next(event for event in events if event.type is EventType.MODEL_RESPONSE)
    step = next(event for event in events if event.type is EventType.STEP_STARTED)

    assert result == {"text": "answer to question", "temperature": "0.2"}
    assert request.payload["model"] == "fake-model"
    assert request.payload["request"] == {"args": ["question"], "kwargs": {"temperature": 0.2}}
    assert response.payload["result"] == result
    assert request.parent_event_id == step.event_id
    assert response.parent_event_id == step.event_id


def test_tool_wrapper_supports_custom_serializers() -> None:
    events: list[Event] = []

    def tool(record: dict[str, object]) -> dict[str, object]:
        return {"count": len(record)}

    with RunRecorder(events.append) as run:
        result = instrument_tool_call(
            run,
            tool,
            tool="lookup",
            request_serializer=lambda args, kwargs: {"query": args[0]["query"]},
            result_serializer=lambda value: value["count"],
        )({"query": "tickets"})

    request = next(event for event in events if event.type is EventType.TOOL_CALL)
    response = next(event for event in events if event.type is EventType.TOOL_RESULT)
    assert result == {"count": 1}
    assert request.payload == {"tool": "lookup", "request": {"query": "tickets"}}
    assert response.payload == {"tool": "lookup", "result": 1}


def test_async_model_wrapper_records_around_await() -> None:
    events: list[Event] = []

    async def model(prompt: str) -> str:
        return f"answer: {prompt}"

    async def exercise() -> str:
        with RunRecorder(events.append) as run:
            return await instrument_model_call(run, model, model="async-model")("hello")

    result = asyncio.run(exercise())
    assert result == "answer: hello"
    assert [event.type for event in events] == [
        EventType.RUN_STARTED,
        EventType.STEP_STARTED,
        EventType.MODEL_REQUEST,
        EventType.MODEL_RESPONSE,
        EventType.STEP_FINISHED,
        EventType.RUN_FINISHED,
    ]


def test_disabled_wrapper_returns_original_callable_and_records_nothing() -> None:
    events: list[Event] = []
    calls = 0

    def tool(value: int) -> int:
        nonlocal calls
        calls += 1
        return value + 1

    with RunRecorder(events.append) as run:
        wrapped = instrument_tool_call(run, tool, tool="disabled", enabled=False)
        assert wrapped is tool
        assert wrapped(2) == 3

    assert calls == 1
    assert [event.type for event in events] == [EventType.RUN_STARTED, EventType.RUN_FINISHED]


def test_non_json_result_is_safely_summarized() -> None:
    class ProviderResponse:
        pass

    events: list[Event] = []

    with RunRecorder(events.append) as run:
        instrument_model_call(run, lambda: ProviderResponse(), model="fake")()

    response = next(event for event in events if event.type is EventType.MODEL_RESPONSE)
    assert response.payload["result"] == {
        "unserializable_type": f"{ProviderResponse.__module__}.{ProviderResponse.__qualname__}"
    }


def test_wrapper_records_failure_and_propagates_exception() -> None:
    events: list[Event] = []

    def tool() -> None:
        raise RuntimeError("tool failed")

    with RunRecorder(events.append) as run:
        try:
            instrument_tool_call(run, tool, tool="broken")()
        except RuntimeError as error:
            assert str(error) == "tool failed"

    assert any(event.type is EventType.ERROR and event.payload["message"] == "tool failed" for event in events)
    assert not any(event.type is EventType.TOOL_RESULT for event in events)
    assert events[-1].type is EventType.RUN_FINISHED


def test_callable_object_can_be_instrumented() -> None:
    class FakeTool:
        def __call__(self, value: int) -> int:
            return value * 2

    events: list[Event] = []
    with RunRecorder(events.append) as run:
        result = instrument_tool_call(run, FakeTool(), tool="callable-object")(4)

    assert result == 8
    assert any(event.type is EventType.TOOL_CALL for event in events)
    assert any(event.type is EventType.TOOL_RESULT for event in events)
