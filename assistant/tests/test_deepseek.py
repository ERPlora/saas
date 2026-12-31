"""The client of DeepSeek (``assistant.providers.deepseek``): OpenAI's format at DeepSeek's address,
against ``fake_provider``. Every model DeepSeek lists is a chat model."""

import pytest

from assistant.providers.base import ToolSpec, TurnRequest
from assistant.providers.deepseek import DeepSeekProvider
from assistant.tests.fake_provider import openai_chunk

pytestmark = pytest.mark.asyncio

KEY = "sk-test-deepseek-0000"


def client(fake) -> DeepSeekProvider:
    return DeepSeekProvider(api_key=KEY, base_url=fake.url)


async def test_a_turn_goes_in_openai_format(fake_provider):
    fake_provider.reply(
        "POST",
        "/chat/completions",
        sse=[openai_chunk("Hola", finish="stop"), openai_chunk(usage={"prompt_tokens": 5, "completion_tokens": 1}), "[DONE]"],
    )
    tool = ToolSpec(name="t", description="d", parameters={"type": "object", "properties": {}})

    events = [e async for e in client(fake_provider).stream_turn(TurnRequest(model_id="deepseek-chat", messages=[{"role": "user", "content": "Hi"}], tools=[tool]))]

    assert [(e.type, e.payload) for e in events] == [
        ("text_delta", {"text": "Hola"}),
        ("usage", {"input_tokens": 5, "output_tokens": 1}),
        ("finish", {"reason": "stop"}),
    ]
    sent = fake_provider.requests[0]
    assert sent.headers["authorization"] == f"Bearer {KEY}"
    assert sent.body["tools"][0]["function"]["name"] == "t"
    assert sent.body["max_tokens"] == 4096



async def test_the_usage_counts_what_deepseeks_cache_read_once(fake_provider):
    """DeepSeek says the cache hits twice, in its own field and in OpenAI's: they are the same tokens."""
    usage = {"prompt_tokens": 900, "completion_tokens": 7, "prompt_tokens_details": {"cached_tokens": 640}, "prompt_cache_hit_tokens": 640, "prompt_cache_miss_tokens": 260}
    fake_provider.reply("POST", "/chat/completions", sse=[openai_chunk("Hola", finish="stop"), openai_chunk(usage=usage), "[DONE]"])

    events = [e async for e in client(fake_provider).stream_turn(TurnRequest(model_id="deepseek-chat", messages=[{"role": "user", "content": "Hi"}]))]

    assert ("usage", {"input_tokens": 900, "output_tokens": 7, "cache_read_tokens": 640}) in [(e.type, e.payload) for e in events]

async def test_every_model_it_lists_is_a_chat_model(fake_provider):
    fake_provider.reply("GET", "/models", json={"data": [{"id": "deepseek-reasoner"}, {"id": "deepseek-chat"}]})

    models = await client(fake_provider).list_models()

    assert [m.model_id for m in models] == ["deepseek-chat", "deepseek-reasoner"]


async def test_a_refused_key_says_deepseek(fake_provider):
    fake_provider.reply("POST", "/chat/completions", status=401, json={"error": {"message": "Authentication Fails"}})

    events = [e async for e in client(fake_provider).stream_turn(TurnRequest(model_id="deepseek-chat", messages=[]))]

    assert events[0].payload == {"message": "deepseek: Authentication Fails", "retriable": False, "status": 401}


async def test_a_tool_the_turn_obliges_goes_as_openai_names_it(fake_provider):
    fake_provider.reply("POST", "/chat/completions", sse=[openai_chunk(finish="stop"), "[DONE]"])
    tool = ToolSpec(name="record_expense", description="d", parameters={"type": "object", "properties": {}})
    asked = TurnRequest(model_id="deepseek-chat", messages=[{"role": "user", "content": "Hi"}], tools=[tool], tool_choice="record_expense")

    [e async for e in client(fake_provider).stream_turn(asked)]

    assert fake_provider.requests[0].body["tool_choice"] == {"type": "function", "function": {"name": "record_expense"}}


@pytest.mark.parametrize("reasoning", ["off", "on"])
async def test_deepseeks_own_api_is_not_told_whether_to_reason(fake_provider, reasoning):
    """DeepSeek's own API names its switch otherwise than Alibaba's, which serves DeepSeek's models too: nothing is sent
    to it, and its models answer as they would by default."""
    fake_provider.reply("POST", "/chat/completions", sse=[openai_chunk("Hola", finish="stop"), "[DONE]"])

    [_ async for _ in client(fake_provider).stream_turn(TurnRequest(model_id="deepseek-v4-flash", messages=[{"role": "user", "content": "Hi"}], reasoning=reasoning))]

    body = fake_provider.requests[0].body
    assert not {"enable_thinking", "reasoning_effort", "thinking"} & set(body)
