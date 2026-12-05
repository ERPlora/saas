"""A turn that obliges the model to call one tool of the Hub (``tool_choice``), on both doors (ASSISTANT-F12 and
ASSISTANT-F13): how the Hub gets an answer of a fixed shape, such as the data read from an invoice. The tool is sent to
the provider as the one it has to call, erplora.com offers none of its own tools nor speaks of them in that turn, and
the turn spends one message, as any other. A model that cannot call tools is not asked: the fallback answers, and with
neither the turn is refused before the model, spending nothing. Without ``tool_choice`` the turn is the usual one."""

import pytest
from django.test import Client
from django.utils import timezone

from assistant import queries, server_tools
from assistant.models import AIModel, AIRoutingPolicy, AssistantUsage
from assistant.tests.conftest import openai_tool_call
from assistant.tests.doors import door, error_code, frames

JSON = "/internal/assistant/chat"
STREAM = "/internal/assistant/chat/stream"
COMPLETIONS = "/v1/chat/completions"
INSTRUCTIONS = "Read the attached invoice."
RECORD = {
    "type": "function",
    "name": "record_expense",
    "description": "Record the data read from the document",
    "parameters": {"type": "object", "properties": {"total": {"type": "integer"}}},
}
OTHER = {"type": "function", "name": "expense_supplier_list", "parameters": {"type": "object"}}

pytestmark = pytest.mark.django_db


@pytest.fixture
def client():
    return Client()


def reading(business, **extra) -> dict:
    """The turn the Hub sends to read a document: its instructions, its tools and, unless ``extra`` says otherwise,
    the one the model has to call."""
    return {
        "hub": business.slug,
        "messages": [{"role": "user", "content": "Read it"}],
        "instructions": INSTRUCTIONS,
        "tools": [RECORD, OTHER],
        "tool_choice": "record_expense",
        **extra,
    }


def sent(fake_provider) -> list:
    return [seen.body for seen in fake_provider.requests if seen.path.endswith("/chat/completions")]


def messages_spent(business, model: str) -> int:
    row = AssistantUsage.objects.filter(hub=business, month=queries.usage.month_of(timezone.now()), model=model).first()
    return row.messages if row else 0


def test_the_model_is_obliged_to_call_the_tool_and_the_hub_gets_it_to_run(client, internal, business, answering, fake_provider):
    fake_provider.reply("POST", COMPLETIONS, sse=openai_tool_call("record_expense", '{"total": 1210}', call_id="call_1"))

    response = door(client, JSON, reading(business))

    assert response.status_code == 200
    body = response.json()
    assert body["output"] == [{"type": "function_call", "name": "record_expense", "call_id": "call_1", "arguments": '{"total": 1210}'}]
    assert body["continuation"]
    [asked] = sent(fake_provider)
    assert asked["tool_choice"] == {"type": "function", "function": {"name": "record_expense"}}
    assert messages_spent(business, "gpt-test") == 1


def test_erplora_offers_none_of_its_tools_nor_speaks_of_them(client, internal, business, answering, fake_provider):
    fake_provider.reply("POST", COMPLETIONS, sse=openai_tool_call("record_expense", "{}"))
    fake_provider.reply("POST", COMPLETIONS, sse=openai_tool_call("record_expense", "{}"))

    door(client, JSON, reading(business))
    door(client, JSON, reading(business, tool_choice=None))

    obliged, usual = sent(fake_provider)
    assert [tool["function"]["name"] for tool in obliged["tools"]] == ["record_expense", "expense_supplier_list"]
    assert obliged["messages"][0] == {"role": "system", "content": INSTRUCTIONS}
    assert "tool_choice" not in usual
    assert set(server_tools.TOOLS) & {tool["function"]["name"] for tool in usual["tools"]}
    assert usual["messages"][0]["content"] != INSTRUCTIONS


def test_the_live_door_obliges_the_same(client, internal, business, answering, fake_provider):
    fake_provider.reply("POST", COMPLETIONS, sse=openai_tool_call("record_expense", "{}", call_id="call_1"))

    got = frames(door(client, STREAM, reading(business)))

    assert {"type": "function_call", "name": "record_expense", "call_id": "call_1", "arguments": "{}"} in got
    assert sent(fake_provider)[0]["tool_choice"] == {"type": "function", "function": {"name": "record_expense"}}


def test_a_model_that_cannot_call_tools_leaves_the_turn_to_its_fallback(client, internal, business, answering, fake_provider):
    AIModel.objects.filter(pk=answering.pk).update(supports_tools=False)
    backup = AIModel.objects.create(provider=answering.provider, model_id="gpt-backup", display_name="Backup")
    AIRoutingPolicy.objects.filter(slot=AIRoutingPolicy.SLOT).update(fallback_model=backup)
    fake_provider.reply("POST", COMPLETIONS, sse=openai_tool_call("record_expense", "{}"))

    response = door(client, JSON, reading(business))

    assert response.status_code == 200
    assert [asked["model"] for asked in sent(fake_provider)] == ["gpt-backup"]
    assert (messages_spent(business, "gpt-test"), messages_spent(business, "gpt-backup")) == (0, 1)


@pytest.mark.parametrize("path", [JSON, STREAM])
def test_without_a_model_that_can_call_tools_the_turn_is_refused_spending_nothing(path, client, internal, business, answering, fake_provider):
    AIModel.objects.filter(pk=answering.pk).update(supports_tools=False)

    response = door(client, path, reading(business))

    assert (response.status_code, error_code(response)) == (503, "assistant.tool_choice_unsupported")
    assert response.json()["error"]["retriable"] is False
    assert sent(fake_provider) == []
    assert messages_spent(business, "gpt-test") == 0


def test_a_model_that_cannot_call_tools_still_answers_a_turn_that_obliges_none(client, internal, business, answering, fake_provider):
    AIModel.objects.filter(pk=answering.pk).update(supports_tools=False)
    fake_provider.reply("POST", COMPLETIONS, sse=openai_tool_call("record_expense", "{}"))

    response = door(client, JSON, reading(business, tool_choice=None))

    assert response.status_code == 200
    assert [asked["model"] for asked in sent(fake_provider)] == ["gpt-test"]


def test_an_empty_tool_choice_is_not_the_doors_contract(client, internal, business, answering, fake_provider):
    response = door(client, JSON, reading(business, tool_choice=""))

    assert (response.status_code, error_code(response)) == (422, "invalid_payload")
    assert "tool_choice" in response.json()["error"]["fields"]
    assert sent(fake_provider) == []
