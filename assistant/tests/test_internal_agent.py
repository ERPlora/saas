"""The agent's door (``POST /internal/agent/turn``), as the Hub's worker calls it with nobody in front: its own model, its
own reasoning level and its own monthly replies, apart from the assistant's messages.

A reply is the answer to one message of a customer or one event of the business: the turns that bring back the results
of the tools it asked for, with their ``continuation``, cost none. A deep reply counts two. A plan without replies, a
demo and a spent month are refused before the model is called, each with its own code. The signature, the methods and
the size are every door's (``test_internal_caller.py``, ``DOORS``)."""

from decimal import Decimal

import pytest
from django.test import Client
from django.utils import timezone

from assistant import continuation, queries
from assistant.models import AIModel, AIRoutingPolicy, AssistantUsage
from assistant.schemas import Caller
from assistant.tests.conftest import on_plan, openai_answer, openai_tool_call
from assistant.tests.doors import door, error_code
from hubs.tests.conftest import platform_row

TURN = "/internal/agent/turn"
USAGE = "/internal/agent/usage"
COMPLETIONS = "/v1/chat/completions"
RESPONSES = "/v1/responses"
TOOLS = [{"type": "function", "name": "read", "description": "Read an operation", "parameters": {"type": "object"}}]
ASKED = {"role": "user", "content": "¿Tenéis mesa para dos a las nueve?"}
WITH_TOOL = [
    ASKED,
    {"role": "assistant", "content": "", "tool_calls": [{"id": "call_1", "type": "function", "function": {"name": "read", "arguments": "{}"}}]},
    {"role": "tool", "tool_call_id": "call_1", "content": '{"free": true}'},
]

pytestmark = pytest.mark.django_db


@pytest.fixture
def client():
    return Client()


def agent_model(provider, model_id: str) -> AIModel:
    """``model_id`` of OpenAI on the fake provider as the model that answers the agent."""
    model = AIModel.objects.create(
        provider=provider,
        model_id=model_id,
        display_name=model_id,
        price_input_per_1m=Decimal("1"),
        price_output_per_1m=Decimal("4"),
    )
    policy = AIRoutingPolicy.solo(AIRoutingPolicy.AGENT_SLOT)
    policy.active_model = model
    policy.save()
    return model


@pytest.fixture
def agent(answering, provider):
    """The agent's own model (``gpt-agent``), next to the assistant's (``gpt-test``)."""
    return agent_model(provider, "gpt-agent")


@pytest.fixture
def starter(business):
    on_plan(business, "starter", agent_replies_per_month=1000)
    return business


def reply(hub: str, *messages, **extra) -> dict:
    return {"hub": hub, "messages": list(messages) or [ASKED], "instructions": "You answer the customers.", "tools": TOOLS, **extra}


def replies_spent(business) -> int:
    rows = AssistantUsage.objects.filter(hub=business, mode="agent", month=queries.usage.month_of(timezone.now()))
    return sum(row.messages for row in rows)


def test_a_reply_spends_one_of_the_agents_replies_with_its_own_model(client, internal, starter, agent, fake_provider):
    fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Sí, a las nueve hay mesa."))

    answered = door(client, TURN, reply(starter.slug))

    assert answered.status_code == 200
    body = answered.json()
    assert body["output"] == [{"type": "message", "content": [{"type": "output_text", "text": "Sí, a las nueve hay mesa."}]}]
    assert body["quota"]["used"] == 1
    assert body["quota"]["limit"] == 1000
    assert replies_spent(starter) == 1
    [sent] = fake_provider.requests
    assert sent.body["model"] == "gpt-agent"
    assert not [tool for tool in sent.body["tools"] if tool["function"]["name"] != "read"]


def test_the_model_reads_the_hubs_instructions_alone(client, internal, starter, agent, fake_provider):
    fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Sí."))

    assert door(client, TURN, reply(starter.slug)).status_code == 200

    [sent] = fake_provider.requests
    assert sent.body["messages"][0] == {"role": "system", "content": "You answer the customers."}


def test_the_agents_replies_never_spend_the_assistants_messages(client, internal, business, agent, fake_provider):
    on_plan(business, "starter", agent_replies_per_month=1000, assistant_messages_per_month=1)
    fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Sí."))
    fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Hola."))

    assert door(client, TURN, reply(business.slug)).status_code == 200
    chat = door(client, "/internal/assistant/chat", {"hub": business.slug, "messages": [ASKED]})

    assert chat.status_code == 200
    assert chat.json()["quota"]["used"] == 1
    assert door(client, USAGE, {"hub": business.slug}).json()["used"] == 1


def test_the_answers_to_its_tools_cost_no_reply(client, internal, starter, agent, fake_provider):
    fake_provider.reply("POST", COMPLETIONS, sse=openai_tool_call("read", "{}", call_id="call_1"))
    first = door(client, TURN, reply(starter.slug))
    assert first.status_code == 200
    assert first.json()["output"] == [{"type": "function_call", "name": "read", "call_id": "call_1", "arguments": "{}"}]
    fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Sí, hay mesa."))

    second = door(client, TURN, reply(starter.slug, *WITH_TOOL, continuation=first.json()["continuation"]))

    assert second.status_code == 200
    assert second.json()["continuation"] is None
    assert replies_spent(starter) == 1


def test_a_continuation_of_the_assistant_does_not_make_a_reply_free(client, internal, starter, agent, fake_provider):
    caller = Caller(hub_id=starter.pk, slug=starter.slug)
    theirs = continuation.continuation_token(caller, ["call_1"], [ASKED])
    fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Sí, hay mesa."))

    answered = door(client, TURN, reply(starter.slug, *WITH_TOOL, continuation=theirs))

    assert answered.status_code == 200
    assert replies_spent(starter) == 1


def responses_answer(text: str) -> list:
    """The SSE of an answer of OpenAI's Responses API, the API of its models that reason."""
    usage = {"input_tokens": 100, "output_tokens": 30, "output_tokens_details": {"reasoning_tokens": 10}}
    done = {"status": "completed", "output": [{"type": "message", "content": []}], "usage": usage}
    return [{"type": "response.output_text.delta", "delta": text}, {"type": "response.completed", "response": done}]


@pytest.mark.parametrize(("level", "effort", "counted"), [("normal", "medium", 1), ("deep", "high", 2)])
def test_the_level_says_how_hard_the_model_thinks_and_a_deep_reply_counts_two(
    client, internal, starter, answering, provider, fake_provider, level, effort, counted
):
    agent_model(provider, "gpt-6-luna")
    fake_provider.reply("POST", RESPONSES, sse=responses_answer("Hecho."))

    answered = door(client, TURN, reply(starter.slug, level=level))

    assert answered.status_code == 200
    [sent] = fake_provider.requests
    assert sent.path == RESPONSES
    assert sent.body["reasoning"] == {"effort": effort}
    assert answered.json()["quota"]["used"] == counted
    assert replies_spent(starter) == counted


def test_the_effort_of_each_level_is_the_one_the_staff_chose(client, internal, starter, answering, provider, fake_provider):
    agent_model(provider, "gpt-6-luna")
    AIRoutingPolicy.objects.filter(slot=AIRoutingPolicy.AGENT_SLOT).update(deep_effort="medium")
    fake_provider.reply("POST", RESPONSES, sse=responses_answer("Hecho."))

    answered = door(client, TURN, reply(starter.slug, level="deep"))

    assert answered.status_code == 200
    [sent] = fake_provider.requests
    assert sent.body["reasoning"] == {"effort": "medium"}
    assert answered.json()["quota"]["used"] == 2


def test_a_level_it_does_not_know_is_refused(client, internal, starter, agent, fake_provider):
    answered = door(client, TURN, reply(starter.slug, level="max"))

    assert answered.status_code == 422
    assert error_code(answered) == "invalid_payload"
    assert fake_provider.requests == []


def test_a_plan_without_replies_is_refused_with_a_code_the_hub_tells_apart(client, internal, business, agent, fake_provider):
    on_plan(business, "free", agent_replies_per_month=0)

    answered = door(client, TURN, reply(business.slug))

    assert answered.status_code == 403
    assert error_code(answered) == "agent.not_included"
    assert fake_provider.requests == []
    assert replies_spent(business) == 0


def test_a_level_bought_on_a_plan_without_replies_opens_the_door_with_its_replies(
    client, internal, business, agent, fake_provider
):
    from importlib import import_module

    from django.apps import apps as global_apps

    from hubs.models import Subscription, SubscriptionItem

    on_plan(business, "free", agent_replies_per_month=0)
    import_module("apps.migrations.0007_agent_levels").add_levels(global_apps, None)
    SubscriptionItem.objects.create(subscription=Subscription.objects.get(hub=business), module_slug="agent_5000")
    fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Sí."))

    answered = door(client, TURN, reply(business.slug))

    assert answered.status_code == 200
    assert (answered.json()["quota"]["used"], answered.json()["quota"]["limit"]) == (1, 5000)
    assert door(client, USAGE, {"hub": business.slug}).json()["limit"] == 5000


def test_a_demo_has_no_agent(client, internal, agent, fake_provider):
    answered = door(client, TURN, reply("demo-1a2b3c4d"))

    assert answered.status_code == 403
    assert error_code(answered) == "agent.not_included"
    assert fake_provider.requests == []


def test_a_spent_month_stops_the_agent_before_its_model(client, internal, business, agent, fake_provider):
    on_plan(business, "starter", agent_replies_per_month=1)
    fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Sí."))
    assert door(client, TURN, reply(business.slug)).status_code == 200

    refused = door(client, TURN, reply(business.slug))

    assert refused.status_code == 429
    error = refused.json()["error"]
    assert error["code"] == "agent.quota_exceeded"
    assert (error["used"], error["limit"], error["upgrade_required"]) == (1, 1, True)
    assert len(fake_provider.requests) == 1


def test_a_deep_reply_does_not_fit_in_the_last_reply(client, internal, business, agent, fake_provider):
    on_plan(business, "starter", agent_replies_per_month=1)

    refused = door(client, TURN, reply(business.slug, level="deep"))

    assert refused.status_code == 429
    assert error_code(refused) == "agent.quota_exceeded"
    assert fake_provider.requests == []
    assert replies_spent(business) == 0


def test_erploras_own_business_has_its_fixed_replies(client, internal, agent, fake_provider, settings):
    own = platform_row()
    settings.AGENT_PLATFORM_REPLIES = 2
    fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Sí."))

    answered = door(client, TURN, reply(own.slug))

    assert answered.status_code == 200
    assert (answered.json()["quota"]["used"], answered.json()["quota"]["limit"]) == (1, 2)


def test_a_reply_that_fails_before_answering_gives_its_reply_back(client, internal, starter, agent, fake_provider):
    fake_provider.reply("POST", COMPLETIONS, status=503, json={"error": {"message": "overloaded"}})

    failed = door(client, TURN, reply(starter.slug))

    assert failed.status_code == 502
    error = failed.json()["error"]
    assert error["code"] == "agent.provider_unavailable"
    assert error["retriable"] is True
    assert error["quota"]["used"] == 0
    assert replies_spent(starter) == 0


def test_without_a_model_of_its_own_the_agent_does_not_answer(client, internal, starter, answering, fake_provider):
    answered = door(client, TURN, reply(starter.slug))

    assert answered.status_code == 503
    assert error_code(answered) == "agent.no_model"
    assert fake_provider.requests == []


def test_what_it_spent_goes_to_the_agents_rows(client, internal, starter, agent, fake_provider):
    fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Sí.", tokens=(1000, 100)))

    door(client, TURN, reply(starter.slug))

    [row] = AssistantUsage.objects.filter(hub=starter)
    assert (row.mode, row.model, row.messages, row.tokens_input, row.tokens_output) == ("agent", "gpt-agent", 1, 1000, 100)
    assert row.cost_usd == Decimal("0.0014")


def test_the_usage_door_says_what_the_business_spent_of_its_replies(client, internal, starter, agent, fake_provider):
    fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Sí."))
    door(client, TURN, reply(starter.slug))

    shown = door(client, USAGE, {"hub": starter.slug})

    assert shown.status_code == 200
    body = shown.json()
    assert (body["used"], body["limit"]) == (1, 1000)
    assert body["resets_at"] == queries.usage.resets_at(queries.usage.month_of(timezone.now())).isoformat().replace("+00:00", "Z")

