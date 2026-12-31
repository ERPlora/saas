"""OpenAI's Responses API (``assistant.providers.openai_responses``), the way of OpenAI's models that reason while they
call tools, against ``fake_provider``: the same conversation in and the same events out as Chat Completions."""

import pytest

from assistant.providers.base import ToolSpec, TurnRequest
from assistant.providers.openai import OpenAIProvider

pytestmark = pytest.mark.asyncio

KEY = "sk-test-openai-0000"
TOOL = ToolSpec(name="get_weather", description="Weather of a city", parameters={"type": "object", "properties": {"city": {"type": "string"}}})


def client(fake) -> OpenAIProvider:
    return OpenAIProvider(api_key=KEY, base_url=f"{fake.url}/v1")


def completed(output: list, usage: dict | None = None, *, status: str = "completed", **extra) -> dict:
    response = {"status": status, "output": output, **extra}
    if usage is not None:
        response["usage"] = usage
    return {"type": f"response.{status}", "response": response}


async def answer(fake, events: list, **turn) -> list:
    fake.reply("POST", "/v1/responses", sse=events)
    request = TurnRequest(model_id="gpt-6-luna", messages=turn.pop("messages", [{"role": "user", "content": "Hi"}]), reasoning="on", **turn)
    return [(event.type, event.payload) async for event in client(fake).stream_turn(request)]


async def test_a_turn_streams_its_text_the_tools_it_asks_for_and_its_usage(fake_provider):
    call = {"type": "function_call", "call_id": "call_1", "name": "get_weather", "arguments": '{"city": "Madrid"}'}
    usage = {"input_tokens": 102, "output_tokens": 79, "output_tokens_details": {"reasoning_tokens": 33}}

    events = await answer(
        fake_provider,
        [
            {"type": "response.created", "response": {"status": "in_progress"}},
            {"type": "response.output_item.added", "item": {"type": "reasoning", "id": "rs_1"}},
            {"type": "response.output_text.delta", "delta": "Let me "},
            {"type": "response.output_text.delta", "delta": "check."},
            {"type": "response.function_call_arguments.delta", "delta": '{"city"'},
            completed([{"type": "reasoning", "id": "rs_1"}, {"type": "message", "content": []}, call], usage),
        ],
        tools=[TOOL],
        system="Be brief.",
    )

    assert events == [
        ("text_delta", {"text": "Let me "}),
        ("text_delta", {"text": "check."}),
        ("tool_call", {"call_id": "call_1", "name": "get_weather", "arguments": '{"city": "Madrid"}'}),
        ("usage", {"input_tokens": 102, "output_tokens": 79, "reasoning_tokens": 33}),
        ("finish", {"reason": "tool_use"}),
    ]
    [sent] = fake_provider.requests
    assert sent.body == {
        "model": "gpt-6-luna",
        "input": [{"role": "system", "content": "Be brief."}, {"role": "user", "content": "Hi"}],
        "tools": [{"type": "function", "name": "get_weather", "description": "Weather of a city", "parameters": TOOL.parameters}],
        "reasoning": {"effort": "medium"},
        "max_output_tokens": 4096,
        "stream": True,
        "store": False,
    }


async def test_a_turn_that_asks_to_think_harder_asks_for_the_high_effort(fake_provider):
    await answer(fake_provider, [completed([{"type": "message", "content": []}])], effort="high")

    [sent] = fake_provider.requests
    assert sent.body["reasoning"] == {"effort": "high"}

async def test_the_conversation_goes_as_items_of_the_responses_api(fake_provider):
    conversation = [
        {"role": "system", "content": "Speak Spanish."},
        {
            "role": "user",
            "content": [
                {"type": "text", "text": "What is this?"},
                {"type": "image_url", "image_url": {"url": "data:image/png;base64,AAAA"}},
                {"type": "file", "file": {"filename": "menu.pdf", "file_data": "data:application/pdf;base64,BBBB"}},
            ],
        },
        {"role": "assistant", "content": "Checking.", "tool_calls": [{"id": "call_1", "type": "function", "function": {"name": "get_weather", "arguments": "{}"}}]},
        {"role": "tool", "tool_call_id": "call_1", "content": '{"weather": "sunny"}'},
        {"role": "assistant", "content": "", "tool_calls": [{"id": "call_2", "type": "function", "function": {"name": "get_weather", "arguments": "{}"}}]},
    ]

    await answer(fake_provider, [completed([])], messages=conversation)

    assert fake_provider.requests[0].body["input"] == [
        {"role": "system", "content": "Speak Spanish."},
        {
            "role": "user",
            "content": [
                {"type": "input_text", "text": "What is this?"},
                {"type": "input_image", "image_url": "data:image/png;base64,AAAA"},
                {"type": "input_file", "filename": "menu.pdf", "file_data": "data:application/pdf;base64,BBBB"},
            ],
        },
        {"role": "assistant", "content": "Checking."},
        {"type": "function_call", "call_id": "call_1", "name": "get_weather", "arguments": "{}"},
        {"type": "function_call_output", "call_id": "call_1", "output": '{"weather": "sunny"}'},
        {"type": "function_call", "call_id": "call_2", "name": "get_weather", "arguments": "{}"},
    ]


async def test_a_tool_the_turn_obliges_goes_as_its_named_tool_choice(fake_provider):
    await answer(fake_provider, [completed([])], tools=[TOOL], tool_choice="get_weather")

    assert fake_provider.requests[0].body["tool_choice"] == {"type": "function", "name": "get_weather"}


@pytest.mark.parametrize(("why", "reason"), [("max_output_tokens", "length"), ("content_filter", "content_filter")])
async def test_an_answer_left_unfinished_ends_as_it_does_for_every_provider(fake_provider, why, reason):
    events = await answer(fake_provider, [completed([], status="incomplete", incomplete_details={"reason": why})])

    assert events[-1] == ("finish", {"reason": reason})


async def test_a_failed_answer_is_an_error_another_attempt_can_clear(fake_provider):
    failed = completed([], status="failed", error={"code": "server_error", "message": f"Something broke for {KEY}"})

    events = await answer(fake_provider, [{"type": "response.output_text.delta", "delta": "Hal"}, failed])

    assert events == [
        ("text_delta", {"text": "Hal"}),
        ("error", {"message": "openai: Something broke for …", "retriable": True, "status": None}),
        ("finish", {"reason": "error"}),
    ]


async def test_an_error_event_in_the_stream_ends_the_turn(fake_provider):
    events = await answer(fake_provider, [{"type": "error", "message": "Rate limit reached", "code": "rate_limit_exceeded"}])

    assert events == [
        ("error", {"message": "openai: Rate limit reached", "retriable": True, "status": None}),
        ("finish", {"reason": "error"}),
    ]



async def test_the_usage_says_how_much_of_the_input_the_providers_cache_read(fake_provider):
    usage = {"input_tokens": 2048, "input_tokens_details": {"cached_tokens": 1792}, "output_tokens": 40, "output_tokens_details": {"reasoning_tokens": 0}}

    events = await answer(fake_provider, [completed([], usage)])

    assert ("usage", {"input_tokens": 2048, "output_tokens": 40, "reasoning_tokens": 0, "cache_read_tokens": 1792}) in events

async def test_an_answer_that_never_ends_ends_without_counts(fake_provider):
    events = await answer(fake_provider, [{"type": "response.output_text.delta", "delta": "Hal"}])

    assert events == [("text_delta", {"text": "Hal"}), ("finish", {"reason": "stop"})]
