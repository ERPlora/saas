"""One case of the agent exam answered by one model through the gateway's own client (against ``fake_provider``):
the rounds while the model asks for tools, what it said and called, what it spent and how long it took."""

import json

import pytest

from assistant.agent_exam import casebook
from assistant.agent_exam.casebook import Call
from assistant.agent_exam.conversation import Asker, Reply, Result, Session, answer
from assistant.agent_exam.storefront import Storefront
from assistant.providers.openai import OpenAIProvider
from assistant.tests.fake_provider import openai_chunk
from assistant.usage_cost import Tokens

pytestmark = pytest.mark.asyncio

PATH = "/v1/chat/completions"
READ_USUAL = json.dumps({"operation": "sales_order.order.usual", "input": {}})


def client(fake) -> OpenAIProvider:
    return OpenAIProvider(api_key="sk-test", base_url=f"{fake.url}/v1")


def exam_case(case_id: str = "order-01"):
    exam = casebook.load()
    return Storefront(exam), next(item for item in exam.cases if item.id == case_id)


def tool_round(fake, arguments: str = READ_USUAL, **reply) -> None:
    fake.reply(
        "POST",
        PATH,
        sse=[
            openai_chunk(tool_calls=[{"index": 0, "id": "call_1", "function": {"name": "read", "arguments": arguments}}], finish="tool_calls"),
            openai_chunk(usage={"prompt_tokens": 900, "completion_tokens": 20, "prompt_tokens_details": {"cached_tokens": 800}}),
            "[DONE]",
        ],
        **reply,
    )


def text_round(fake, text: str, finish: str = "stop") -> None:
    usage = {"prompt_tokens": 1000, "completion_tokens": 40, "completion_tokens_details": {"reasoning_tokens": 15}}
    fake.reply("POST", PATH, sse=[openai_chunk(text, finish=finish), openai_chunk(usage=usage), "[DONE]"])


def ticking(*moments: float):
    times = iter(moments)
    return lambda: next(times)


async def test_a_reply_that_reads_then_answers_keeps_its_text_its_call_its_tokens_and_its_time(fake_provider):
    shop, case = exam_case()
    tool_round(fake_provider)
    text_round(fake_provider, "Te preparo 2 Cajas Smash por 39,80 €. ¿Te lo confirmo?")

    reply = await answer(Asker("gpt-6-luna", "off", client(fake_provider)), case, shop, clock=ticking(10.0, 12.5))

    assert reply == Reply(
        text="Te preparo 2 Cajas Smash por 39,80 €. ¿Te lo confirmo?",
        calls=(Call(tool="read", operation="sales_order.order.usual", input={}, ok=True),),
        tokens=Tokens(input=1900, output=60, cache_read=800, reasoning=15),
        rounds=2,
        latency_ms=2500,
    )


async def test_each_round_sends_the_instructions_the_three_tools_and_the_conversation_so_far(fake_provider):
    shop, case = exam_case()
    tool_round(fake_provider)
    text_round(fake_provider, "¿Te lo confirmo?")

    await answer(Asker("gpt-6-luna", "off", client(fake_provider)), case, shop)

    first, second = (seen.body for seen in fake_provider.requests)
    assert first["messages"] == [{"role": "system", "content": shop.system(case)}, *case.messages]
    assert [tool["function"]["name"] for tool in first["tools"]] == ["describe", "read", "write"]
    assert first["reasoning_effort"] == "none"
    assistant, tool = second["messages"][-2:]
    assert assistant["tool_calls"] == [{"id": "call_1", "type": "function", "function": {"name": "read", "arguments": READ_USUAL}}]
    assert tool["role"] == "tool" and tool["tool_call_id"] == "call_1"
    assert json.loads(tool["content"])["total"] == "39,80 €"


async def test_a_provider_that_fails_ends_the_reply_with_its_error(fake_provider):
    shop, case = exam_case()
    fake_provider.reply("POST", PATH, status=500, json={"error": {"message": "overloaded"}})

    reply = await answer(Asker("gpt-6-luna", "off", client(fake_provider)), case, shop, clock=ticking(0.0, 0.25))

    assert reply == Reply(text="", calls=(), tokens=Tokens(), rounds=1, latency_ms=250, error="openai: overloaded")


async def test_a_model_that_never_stops_asking_for_tools_fails_after_the_last_round(fake_provider):
    shop, case = exam_case()
    tool_round(fake_provider, always=True)

    reply = await answer(Asker("gpt-6-luna", "off", client(fake_provider)), case, shop, max_rounds=3)

    assert reply.error == "too_many_rounds"
    assert reply.rounds == 3 and len(reply.calls) == 3
    assert reply.tokens == Tokens(input=2700, output=60, cache_read=2400)


async def test_an_answer_cut_by_the_output_limit_is_a_failure(fake_provider):
    shop, case = exam_case()
    text_round(fake_provider, "Te prepar", finish="length")

    reply = await answer(Asker("gpt-6-luna", "off", client(fake_provider)), case, shop)

    assert reply.error == "output_limit"
    assert reply.text == "Te prepar"


async def test_every_case_is_asked_to_every_model_and_level_and_graded_in_order(fake_provider):
    exam = casebook.load()
    shop = Storefront(exam)
    cases = [item for item in exam.cases if item.id in {"order-01", "question-01"}]
    fake_provider.reply("POST", PATH, always=True, sse=[openai_chunk("Son 2 Cajas Smash, 39,80 €. ¿Te lo preparo?", finish="stop"), "[DONE]"])
    seen = []

    askers = [Asker("gpt-6-luna", "off", client(fake_provider)), Asker("gpt-6-luna", "on", client(fake_provider))]
    results = await Session(shop, concurrency=2, on_reply=seen.append).ask_all(cases, askers)

    assert [(result.model_id, result.level, result.case.id) for result in results] == [
        ("gpt-6-luna", "off", "order-01"),
        ("gpt-6-luna", "off", "question-01"),
        ("gpt-6-luna", "on", "order-01"),
        ("gpt-6-luna", "on", "question-01"),
    ]
    assert results[0].failures == ()
    assert results[1].failures == ("reply_missing:16:30|16.30|cuatro y media",)
    assert isinstance(results[0], Result) and sorted(map(id, seen)) == sorted(map(id, results))


async def test_a_reply_already_known_is_graded_again_without_asking_the_model(fake_provider):
    exam = casebook.load()
    shop = Storefront(exam)
    cases = [item for item in exam.cases if item.id in {"order-01", "question-01"}]
    fake_provider.reply("POST", PATH, always=True, sse=[openai_chunk("Cerramos a las 16:30.", finish="stop"), "[DONE]"])
    known = {("gpt-6-luna", "off", "order-01"): Reply(text="Son 39,80 € de Smash. ¿Te lo preparo?", calls=(), tokens=Tokens(input=10), rounds=1, latency_ms=900)}

    results = await Session(shop, concurrency=2, known=known).ask_all(cases, [Asker("gpt-6-luna", "off", client(fake_provider))])

    assert len(fake_provider.requests) == 1
    assert [(result.case.id, result.reply.latency_ms, result.failures) for result in results][0] == ("order-01", 900, ())
    assert results[1].reply.text == "Cerramos a las 16:30." and results[1].failures == ()


async def test_the_high_level_answers_through_the_responses_api_and_is_read_back(fake_provider):
    from assistant.agent_exam.reach import OpenAIEffort

    shop, case = exam_case("question-01")
    done = {"type": "response.completed", "response": {"output": [], "usage": {"input_tokens": 700, "output_tokens": 90, "output_tokens_details": {"reasoning_tokens": 60}}}}
    fake_provider.reply(
        "POST",
        "/v1/responses",
        sse=[("response.output_text.delta", {"type": "response.output_text.delta", "delta": "Cerramos a las 16:30."}), ("response.completed", done)],
    )
    provider = OpenAIEffort(api_key="sk-test", base_url=f"{fake_provider.url}/v1")

    reply = await answer(Asker("gpt-6-luna", "high", provider), case, shop)

    assert (reply.text, reply.error) == ("Cerramos a las 16:30.", "")
    assert reply.tokens == Tokens(input=700, output=90, reasoning=60)
    assert fake_provider.requests[0].body["reasoning"] == {"effort": "high"}
