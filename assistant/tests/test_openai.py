"""The client of OpenAI's Chat Completions (``assistant.providers.openai``), against
``fake_provider``: the real HTTP of our client, to a server on ``127.0.0.1`` that answers in OpenAI's format."""

import json

import httpx
import pytest

from assistant.providers.base import ProviderError, ProviderEvent, ToolSpec, TurnRequest
from assistant.providers.openai import OpenAIProvider
from assistant.tests.fake_provider import openai_chunk

pytestmark = pytest.mark.asyncio

KEY = "sk-test-openai-0000"


def client(fake) -> OpenAIProvider:
    return OpenAIProvider(api_key=KEY, base_url=f"{fake.url}/v1")


async def collect(provider, req) -> list:
    return [event async for event in provider.stream_turn(req)]


async def test_a_turn_streams_its_text_its_usage_and_its_end(fake_provider):
    fake_provider.reply(
        "POST",
        "/v1/chat/completions",
        sse=[
            openai_chunk("Hel"),
            openai_chunk("lo", finish="stop"),
            openai_chunk(usage={"prompt_tokens": 12, "completion_tokens": 3}),
            "[DONE]",
        ],
    )

    events = await collect(client(fake_provider), TurnRequest(model_id="gpt-4o", messages=[{"role": "user", "content": "Hi"}], system="Be brief."))

    assert [(e.type, e.payload) for e in events] == [
        ("text_delta", {"text": "Hel"}),
        ("text_delta", {"text": "lo"}),
        ("usage", {"input_tokens": 12, "output_tokens": 3}),
        ("finish", {"reason": "stop"}),
    ]
    [sent] = fake_provider.requests
    assert sent.headers["authorization"] == f"Bearer {KEY}"
    assert sent.body["model"] == "gpt-4o"
    assert sent.body["messages"] == [{"role": "system", "content": "Be brief."}, {"role": "user", "content": "Hi"}]
    assert sent.body["stream"] is True and sent.body["stream_options"] == {"include_usage": True}
    assert sent.body["max_tokens"] == 4096 and "max_completion_tokens" not in sent.body


@pytest.mark.parametrize("model_id", ["gpt-6-luna", "gpt-5.5", "o3-mini", "o4-mini", "o1"])
async def test_newer_models_get_max_completion_tokens_and_no_temperature(fake_provider, model_id):
    fake_provider.reply("POST", "/v1/chat/completions", sse=[openai_chunk("ok", finish="stop"), "[DONE]"])

    await collect(client(fake_provider), TurnRequest(model_id=model_id, messages=[{"role": "user", "content": "Hi"}], temperature=0.2, max_tokens=100))

    [sent] = fake_provider.requests
    assert sent.body["max_completion_tokens"] == 100 and "max_tokens" not in sent.body
    assert "temperature" not in sent.body


@pytest.mark.parametrize(("model_id", "with_tools", "effort"), [("gpt-6-luna", True, "none"), ("gpt-6-luna", False, None), ("gpt-5.5", True, None)])
async def test_gpt_6_turns_with_tools_go_with_reasoning_off(fake_provider, model_id, with_tools, effort):
    """GPT-6 refuses function tools in Chat Completions unless its reasoning is turned off."""
    fake_provider.reply("POST", "/v1/chat/completions", sse=[openai_chunk("ok", finish="stop"), "[DONE]"])
    tools = [ToolSpec(name="get_weather", description="Weather of a city", parameters={"type": "object", "properties": {}})] if with_tools else []

    await collect(client(fake_provider), TurnRequest(model_id=model_id, messages=[{"role": "user", "content": "Hi"}], tools=tools))

    assert fake_provider.requests[0].body.get("reasoning_effort") == effort


async def test_an_older_model_keeps_its_temperature(fake_provider):
    fake_provider.reply("POST", "/v1/chat/completions", sse=[openai_chunk("ok", finish="stop"), "[DONE]"])

    await collect(client(fake_provider), TurnRequest(model_id="gpt-4o", messages=[], temperature=0.2))

    assert fake_provider.requests[0].body["temperature"] == 0.2


async def test_the_tool_calls_of_one_answer_streamed_in_fragments_come_out_whole_in_order(fake_provider):
    """OpenAI may ask for several tools in one answer (``parallel_tool_calls`` left at its default): each comes out."""
    fake_provider.reply(
        "POST",
        "/v1/chat/completions",
        sse=[
            openai_chunk(tool_calls=[{"index": 0, "id": "call_1", "function": {"name": "find_customer", "arguments": '{"na'}}]),
            openai_chunk(tool_calls=[{"index": 1, "id": "call_2", "function": {"name": "list_orders", "arguments": "{}"}}]),
            openai_chunk(tool_calls=[{"index": 0, "function": {"arguments": 'me": "Ana"}'}}], finish="tool_calls"),
            "[DONE]",
        ],
    )
    tool = ToolSpec(name="find_customer", description="Find a customer", parameters={"type": "object", "properties": {}})

    events = await collect(client(fake_provider), TurnRequest(model_id="gpt-4o", messages=[{"role": "user", "content": "Ana?"}], tools=[tool]))

    assert [(e.type, e.payload) for e in events] == [
        ("tool_call", {"call_id": "call_1", "name": "find_customer", "arguments": '{"name": "Ana"}'}),
        ("tool_call", {"call_id": "call_2", "name": "list_orders", "arguments": "{}"}),
        ("finish", {"reason": "tool_use"}),
    ]
    sent = fake_provider.requests[0].body
    assert sent["tools"] == [
        {"type": "function", "function": {"name": "find_customer", "description": "Find a customer", "parameters": {"type": "object", "properties": {}}}}
    ]
    assert "parallel_tool_calls" not in sent
    assert "tool_choice" not in sent


@pytest.mark.parametrize(("raw", "reason"), [("length", "length"), ("content_filter", "content_filter"), ("other", "stop")])
async def test_the_end_of_the_answer_is_named_alike_for_every_provider(fake_provider, raw, reason):
    fake_provider.reply("POST", "/v1/chat/completions", sse=[openai_chunk("x", finish=raw), "[DONE]"])

    events = await collect(client(fake_provider), TurnRequest(model_id="gpt-4o", messages=[]))

    assert events[-1].payload == {"reason": reason}


async def test_a_refused_key_is_an_error_that_another_attempt_cannot_clear(fake_provider):
    fake_provider.reply("POST", "/v1/chat/completions", status=401, json={"error": {"message": f"Incorrect API key provided: {KEY}."}})

    events = await collect(client(fake_provider), TurnRequest(model_id="gpt-4o", messages=[]))

    assert [e.type for e in events] == ["error", "finish"]
    assert events[0].payload == {"message": "openai: Incorrect API key provided: ….", "retriable": False, "status": 401}
    assert events[1].payload == {"reason": "error"}


@pytest.mark.parametrize("status", [429, 500, 503])
async def test_a_rate_limit_or_a_server_error_is_retriable(fake_provider, status):
    fake_provider.reply("POST", "/v1/chat/completions", status=status, json={"error": {"message": "busy"}})

    events = await collect(client(fake_provider), TurnRequest(model_id="gpt-4o", messages=[]))

    assert events[0].payload == {"message": "openai: busy", "retriable": True, "status": status}


async def test_an_error_in_the_middle_of_the_stream_ends_the_turn(fake_provider):
    fake_provider.reply("POST", "/v1/chat/completions", sse=[openai_chunk("Hi"), {"error": {"message": "overloaded"}}])

    events = await collect(client(fake_provider), TurnRequest(model_id="gpt-4o", messages=[]))

    assert [(e.type, e.payload) for e in events] == [
        ("text_delta", {"text": "Hi"}),
        ("error", {"message": "openai: overloaded", "retriable": True, "status": None}),
        ("finish", {"reason": "error"}),
    ]


async def test_a_provider_that_cannot_be_reached_is_a_retriable_error():
    provider = OpenAIProvider(api_key=KEY, base_url="http://127.0.0.1:9/v1")

    events = await collect(provider, TurnRequest(model_id="gpt-4o", messages=[]))

    assert events[0].type == "error" and events[0].payload["retriable"] is True
    assert "could not be reached" in events[0].payload["message"]
    assert events[-1].payload == {"reason": "error"}


async def test_its_chat_models_are_listed_without_the_others(fake_provider):
    fake_provider.reply(
        "GET",
        "/v1/models",
        json={
            "data": [
                {"id": "gpt-5.5"},
                {"id": "text-embedding-3-small"},
                {"id": "whisper-1"},
                {"id": "tts-1"},
                {"id": "dall-e-3"},
                {"id": "omni-moderation-latest"},
                {"id": "gpt-4o-realtime-preview"},
                {"id": "gpt-4o-transcribe"},
                {"id": "gpt-4o"},
            ]
        },
    )

    models = await client(fake_provider).list_models()

    assert [(m.model_id, m.display_name) for m in models] == [("gpt-4o", "gpt-4o"), ("gpt-5.5", "gpt-5.5")]
    assert fake_provider.requests[0].headers["authorization"] == f"Bearer {KEY}"


async def test_listing_with_a_refused_key_says_why(fake_provider):
    fake_provider.reply("GET", "/v1/models", status=401, json={"error": {"message": "Invalid key"}})

    with pytest.raises(ProviderError) as refused:
        await client(fake_provider).list_models()

    assert (refused.value.message, refused.value.status, refused.value.retriable) == ("openai: Invalid key", 401, False)


async def test_a_pdf_goes_as_the_file_part_of_chat_completions(fake_provider):
    fake_provider.reply("POST", "/v1/chat/completions", sse=["[DONE]"])
    question = {"role": "user", "content": [{"type": "text", "text": "Read"}, {"type": "file", "file": {"filename": "albaran.pdf", "file_data": "data:application/pdf;base64,JVBERi0x"}}]}

    await collect(client(fake_provider), TurnRequest(model_id="gpt-4o", messages=[question]))

    assert fake_provider.requests[0].body["messages"] == [question]


async def test_the_request_body_is_json(fake_provider):
    fake_provider.reply("POST", "/v1/chat/completions", sse=["[DONE]"])

    events = await collect(client(fake_provider), TurnRequest(model_id="gpt-4o", messages=[{"role": "user", "content": "ñ"}]))

    assert json.dumps(fake_provider.requests[0].body["messages"], ensure_ascii=False) == '[{"role": "user", "content": "ñ"}]'
    assert events[-1].payload == {"reason": "stop"}


async def test_a_provider_that_stops_answering_mid_stream_is_a_retriable_timeout(fake_provider, monkeypatch):
    """Every call carries a timeout (``base.TIMEOUT``): a stream that goes quiet ends as a retriable error, never a hang."""
    from assistant.providers import base

    monkeypatch.setattr(base, "TIMEOUT", httpx.Timeout(connect=5.0, read=0.2, write=5.0, pool=5.0))
    fake_provider.reply("POST", "/v1/chat/completions", sse=[openai_chunk("Hel"), openai_chunk("lo", finish="stop"), "[DONE]"], delay=1.0)

    events = await collect(client(fake_provider), TurnRequest(model_id="gpt-4o", messages=[{"role": "user", "content": "Hi"}]))

    assert events[0] == ProviderEvent("text_delta", {"text": "Hel"})
    assert [(e.type, e.payload) for e in events[-2:]] == [
        ("error", {"message": "openai: the provider took too long to answer", "retriable": True, "status": None}),
        ("finish", {"reason": "error"}),
    ]


async def test_an_unreadable_chunk_is_left_out_and_nothing_after_the_end_is_read(fake_provider):
    fake_provider.reply(
        "POST",
        "/v1/chat/completions",
        sse=[
            openai_chunk("Ho"),
            "not json",
            openai_chunk(tool_calls=[{"function": {"name": "list_tables"}}], finish="stop"),
            "[DONE]",
            openai_chunk("never read"),
        ],
    )

    events = await collect(client(fake_provider), TurnRequest(model_id="gpt-4o", messages=[]))

    assert [(e.type, e.payload) for e in events] == [
        ("text_delta", {"text": "Ho"}),
        ("tool_call", {"call_id": "", "name": "list_tables", "arguments": "{}"}),
        ("finish", {"reason": "tool_use"}),
    ]


async def test_a_tool_the_turn_obliges_goes_as_its_named_tool_choice(fake_provider):
    """OpenAI ends an answer to a named ``tool_choice`` with ``stop``: it still ends as one that asked for a tool."""
    call = [{"index": 0, "id": "call_1", "function": {"name": "record_expense", "arguments": '{"total": 1210}'}}]
    fake_provider.reply("POST", "/v1/chat/completions", sse=[openai_chunk(tool_calls=call), openai_chunk(finish="stop"), "[DONE]"])
    tool = ToolSpec(name="record_expense", description="Record the expense read", parameters={"type": "object", "properties": {}})

    events = await collect(
        client(fake_provider),
        TurnRequest(model_id="gpt-4o", messages=[{"role": "user", "content": "Read it"}], tools=[tool], tool_choice="record_expense"),
    )

    assert fake_provider.requests[0].body["tool_choice"] == {"type": "function", "function": {"name": "record_expense"}}
    assert [(e.type, e.payload) for e in events] == [
        ("tool_call", {"call_id": "call_1", "name": "record_expense", "arguments": '{"total": 1210}'}),
        ("finish", {"reason": "tool_use"}),
    ]


TOOL = ToolSpec(name="get_weather", description="Weather of a city", parameters={"type": "object", "properties": {}})


@pytest.mark.parametrize(
    ("model_id", "reasoning", "with_tools", "expected"),
    [
        ("gpt-6-luna", "off", True, {"reasoning_effort": "none"}),
        ("gpt-6-luna", "off", False, {"reasoning_effort": "none"}),
        ("gpt-5.4-mini", "off", True, {"reasoning_effort": "none"}),
        ("qwen3.8-flash", "off", True, {"enable_thinking": False}),
        ("qwen3.8-flash", "on", True, {"enable_thinking": True}),
        ("deepseek-v4.1-flash-1214", "on", True, {"enable_thinking": True}),
        ("deepseek-v4.1-flash-1214", "off", False, {"enable_thinking": False}),
        ("qwen3.8-flash", "default", True, {}),
        ("gpt-4o", "off", True, {}),
        ("gpt-4o", "on", True, {}),
        ("o3-mini", "off", True, {}),
        ("gpt-5", "off", True, {}),
    ],
)
async def test_each_model_reasons_or_not_in_the_words_of_its_family(fake_provider, model_id, reasoning, with_tools, expected):
    """OpenAI's reasoning models are told their effort; Qwen and DeepSeek at Alibaba, whether to think. A model whose
    family has no such switch is told nothing, and answers as it would by default."""
    fake_provider.reply("POST", "/v1/chat/completions", sse=[openai_chunk("ok", finish="stop"), "[DONE]"])

    request = TurnRequest(model_id=model_id, messages=[{"role": "user", "content": "Hi"}], tools=[TOOL] if with_tools else [], reasoning=reasoning)
    await collect(client(fake_provider), request)

    body = fake_provider.requests[0].body
    assert {name: body[name] for name in ("reasoning_effort", "enable_thinking") if name in body} == expected


async def test_the_usage_says_how_much_of_the_output_was_reasoning_when_the_provider_says_it(fake_provider):
    usage = {"prompt_tokens": 334, "completion_tokens": 67, "completion_tokens_details": {"text_tokens": 27, "reasoning_tokens": 39}}
    fake_provider.reply("POST", "/v1/chat/completions", sse=[openai_chunk("ok", finish="stop"), openai_chunk(usage=usage), "[DONE]"])

    events = await collect(client(fake_provider), TurnRequest(model_id="qwen3.8-flash", messages=[{"role": "user", "content": "Hi"}]))

    assert ("usage", {"input_tokens": 334, "output_tokens": 67, "reasoning_tokens": 39}) in [(e.type, e.payload) for e in events]



async def test_the_usage_says_how_much_of_the_input_the_providers_cache_read_when_it_says_it(fake_provider):
    """Alibaba's Model Studio and OpenAI say it in ``prompt_tokens_details``; it is part of the input, not on top."""
    usage = {"prompt_tokens": 1180, "completion_tokens": 21, "prompt_tokens_details": {"cached_tokens": 256}}
    fake_provider.reply("POST", "/v1/chat/completions", sse=[openai_chunk("ok", finish="stop"), openai_chunk(usage=usage), "[DONE]"])

    events = await collect(client(fake_provider), TurnRequest(model_id="deepseek-v4.1-flash-1214", messages=[{"role": "user", "content": "Hi"}]))

    assert ("usage", {"input_tokens": 1180, "output_tokens": 21, "cache_read_tokens": 256}) in [(e.type, e.payload) for e in events]

@pytest.mark.parametrize("model_id", ["gpt-6-luna", "gpt-5.4-mini"])
async def test_an_openai_model_that_reasons_answers_through_the_responses_api(fake_provider, model_id):
    """Chat Completions refuses their tools with reasoning on; the Responses API takes both."""
    fake_provider.reply("POST", "/v1/responses", sse=[{"type": "response.output_text.delta", "delta": "ok"}, {"type": "response.completed", "response": {"status": "completed", "output": []}}])

    events = await collect(client(fake_provider), TurnRequest(model_id=model_id, messages=[{"role": "user", "content": "Hi"}], tools=[TOOL], reasoning="on"))

    [sent] = fake_provider.requests
    assert sent.path == "/v1/responses"
    assert sent.headers["authorization"] == f"Bearer {KEY}"
    assert sent.body["reasoning"] == {"effort": "medium"}
    assert [(e.type, e.payload) for e in events] == [("text_delta", {"text": "ok"}), ("finish", {"reason": "stop"})]
