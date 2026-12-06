"""A turn the Hub opens to do the work of a tool the chat asked for spends no message (ASSISTANT-F13, ASSISTANT-F18).

The person's request is a turn of the chat, which takes one message. When the model asks there for a tool of the Hub
whose work needs the model again (a block of Reports, whose calculation the Hub has written by the model on its side,
REPORTS-F02), the Hub opens a turn of its own for it, with ``for_call``: the ``continuation`` the chat's turn gave and
the id of the call it works for. That turn is the same request of the person: it spends nothing. Once per call, within
the continuation's 15 minutes and only for the business it was given to; anything else is a turn of its own, one
message, as an automation's «Ask the assistant» step still is.
"""

import time
from types import SimpleNamespace

import pytest
from django.core import signing
from django.test import Client
from django.utils import timezone

from assistant import continuation, queries
from assistant.models import AssistantUsage
from assistant.tests.conftest import openai_answer, openai_tool_call
from assistant.tests.doors import door, error_code, frames
from assistant.tests.fake_provider import openai_chunk

STREAM = "/internal/assistant/chat/stream"
JSON = "/internal/assistant/chat"
COMPLETIONS = "/v1/chat/completions"
RUN_BLOCK = {"type": "function", "name": "run_block", "description": "Adds a block", "parameters": {"type": "object"}}
RUN_CODE = {"type": "function", "name": "run_code", "description": "Runs the code", "parameters": {"type": "object"}}

pytestmark = pytest.mark.django_db


@pytest.fixture
def client():
    return Client()


def spent(business) -> int:
    rows = AssistantUsage.objects.filter(hub=business, month=queries.usage.month_of(timezone.now()))
    return sum(row.messages for row in rows)


def response_of(got: list) -> dict:
    return next(frame for frame in got if isinstance(frame, dict) and frame["type"] == "response")


def asked_in_the_chat(client, business, fake_provider, *call_ids: str) -> str:
    """The person's request in the chat, whose answer asks for ``run_block`` once per id: its continuation."""
    calls = [
        {"index": n, "id": call_id, "type": "function", "function": {"name": "run_block", "arguments": "{}"}}
        for n, call_id in enumerate(call_ids or ("call_1",))
    ]
    fake_provider.reply("POST", COMPLETIONS, sse=[openai_chunk(tool_calls=calls), openai_chunk(finish="tool_calls"), "[DONE]"])
    asked = {"hub": business.slug, "messages": [{"role": "user", "content": "Sales by day"}], "tools": [RUN_BLOCK]}
    return response_of(frames(door(client, STREAM, asked)))["continuation"]


def back_in_the_chat(client, business, fake_provider, token: str) -> None:
    """The chat's turn that hears the block, with the continuation of the turn that asked for it."""
    fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Here are your sales by day."))
    called = {"id": "call_1", "type": "function", "function": {"name": "run_block", "arguments": "{}"}}
    chat = [
        {"role": "user", "content": "Sales by day"},
        {"role": "assistant", "content": "", "tool_calls": [called]},
        {"role": "tool", "tool_call_id": "call_1", "content": '{"ok": true}'},
    ]
    frames(door(client, STREAM, {"hub": business.slug, "messages": chat, "tools": [RUN_BLOCK], "continuation": token}))


def calculation(business, **extra) -> dict:
    """The Hub's turn that has the block's calculation written, as its server sends it."""
    messages = [{"role": "user", "content": "Calculate: sales by day"}]
    return {"hub": business.slug, "messages": messages, "tools": [RUN_CODE], "instructions": "Write the code.", **extra}


def test_the_calculation_of_a_block_asked_in_the_chat_spends_no_message(client, internal, business, answering, fake_provider):
    token = asked_in_the_chat(client, business, fake_provider)
    fake_provider.reply("POST", COMPLETIONS, sse=openai_tool_call("run_code", '{"code": "show.text(1)"}', call_id="code_1"))

    response = door(client, JSON, calculation(business, for_call={"continuation": token, "call_id": "call_1"}))

    assert response.status_code == 200
    assert response.json()["output"][0]["name"] == "run_code"
    assert spent(business) == 1
    assert response.json()["quota"]["used"] == 1


def test_a_whole_request_of_reports_spends_one_message(client, internal, business, answering, fake_provider):
    """The chat asks for the block, the Hub has its code written, a code that failed is corrected once and the chat
    hears the block: four turns of the model, one message."""
    token = asked_in_the_chat(client, business, fake_provider)
    fake_provider.reply("POST", COMPLETIONS, sse=openai_tool_call("run_code", '{"code": "1/0"}', call_id="code_1"))
    first = door(client, JSON, calculation(business, for_call={"continuation": token, "call_id": "call_1"})).json()
    called = {"role": "assistant", "content": "", "tool_calls": [{"id": "code_1", "type": "function", "function": {"name": "run_code", "arguments": '{"code": "1/0"}'}}]}
    failed = {"role": "tool", "tool_call_id": "code_1", "content": '{"kind": "code_error"}'}
    fake_provider.reply("POST", COMPLETIONS, sse=openai_tool_call("run_code", '{"code": "show.text(1)"}', call_id="code_2"))
    corrected = calculation(business, continuation=first["continuation"])
    corrected["messages"] += [called, failed]
    assert door(client, JSON, corrected).status_code == 200

    back_in_the_chat(client, business, fake_provider, token)

    assert spent(business) == 1


def test_each_call_of_one_answer_has_its_own_calculation_at_no_message(client, internal, business, answering, fake_provider):
    token = asked_in_the_chat(client, business, fake_provider, "call_1", "call_2")
    fake_provider.reply("POST", COMPLETIONS, sse=openai_tool_call("run_code", "{}", call_id="code_1"), always=True)

    for call_id in ("call_1", "call_2"):
        door(client, JSON, calculation(business, for_call={"continuation": token, "call_id": call_id}))

    assert spent(business) == 1


def test_a_second_calculation_for_the_same_call_spends_a_message(client, internal, business, answering, fake_provider):
    token = asked_in_the_chat(client, business, fake_provider)
    fake_provider.reply("POST", COMPLETIONS, sse=openai_tool_call("run_code", "{}", call_id="code_1"), always=True)

    door(client, JSON, calculation(business, for_call={"continuation": token, "call_id": "call_1"}))
    door(client, JSON, calculation(business, for_call={"continuation": token, "call_id": "call_1"}))

    assert spent(business) == 2


def test_a_call_the_chat_did_not_ask_for_spends_a_message(client, internal, business, answering, fake_provider):
    token = asked_in_the_chat(client, business, fake_provider)
    fake_provider.reply("POST", COMPLETIONS, sse=openai_tool_call("run_code", "{}", call_id="code_1"))

    door(client, JSON, calculation(business, for_call={"continuation": token, "call_id": "call_9"}))

    assert spent(business) == 2


def test_the_mark_of_another_business_spends_a_message(client, internal, business, answering, fake_provider, make_user):
    from hubs.models import Hub
    from hubs.tests.conftest import create_business

    token = asked_in_the_chat(client, business, fake_provider)
    other = create_business(make_user("pepe@example.com"), name="Bar Pepe")
    Hub.objects.filter(pk=other.pk).update(status=Hub.Status.ACTIVE)
    fake_provider.reply("POST", COMPLETIONS, sse=openai_tool_call("run_code", "{}", call_id="code_1"))

    door(client, JSON, calculation(other, for_call={"continuation": token, "call_id": "call_1"}))

    assert spent(other) == 1


def test_a_mark_not_signed_by_erplora_spends_a_message(client, internal, business, answering, fake_provider):
    claimed = {"c": f"hub:{business.pk}", "t": ["call_1"]}
    forged = signing.dumps(claimed, key="not-our-key", salt=continuation.CONTINUATION_SALT, compress=True)
    fake_provider.reply("POST", COMPLETIONS, sse=openai_tool_call("run_code", "{}", call_id="code_1"))

    door(client, JSON, calculation(business, for_call={"continuation": forged, "call_id": "call_1"}))

    assert spent(business) == 1


def test_a_calculation_after_the_15_minutes_of_the_mark_spends_a_message(
    client, internal, business, answering, fake_provider, monkeypatch
):
    token = asked_in_the_chat(client, business, fake_provider)
    later = time.time() + continuation.CONTINUATION_SECONDS + 1
    monkeypatch.setattr(signing, "time", SimpleNamespace(time=lambda: later))
    fake_provider.reply("POST", COMPLETIONS, sse=openai_tool_call("run_code", "{}", call_id="code_1"))

    door(client, JSON, calculation(business, for_call={"continuation": token, "call_id": "call_1"}))

    assert spent(business) == 2


def test_the_last_message_of_the_month_still_gets_its_block_calculated(client, internal, business, answering, fake_provider):
    """The request that takes the month's last message is calculated: otherwise the person spent it and sees no
    block."""
    AssistantUsage.objects.create(hub=business, month=queries.usage.month_of(timezone.now()), messages=29)
    token = asked_in_the_chat(client, business, fake_provider)
    fake_provider.reply("POST", COMPLETIONS, sse=openai_tool_call("run_code", "{}", call_id="code_1"))

    response = door(client, JSON, calculation(business, for_call={"continuation": token, "call_id": "call_1"}))

    assert response.status_code == 200
    assert spent(business) == 30


def test_the_live_door_takes_the_mark_too(client, internal, business, answering, fake_provider):
    token = asked_in_the_chat(client, business, fake_provider)
    fake_provider.reply("POST", COMPLETIONS, sse=openai_tool_call("run_code", "{}", call_id="code_1"))

    frames(door(client, STREAM, calculation(business, for_call={"continuation": token, "call_id": "call_1"})))

    assert spent(business) == 1


def test_using_the_mark_leaves_the_chats_continuation_valid(client, internal, business, answering, fake_provider):
    token = asked_in_the_chat(client, business, fake_provider)
    fake_provider.reply("POST", COMPLETIONS, sse=openai_tool_call("run_code", "{}", call_id="code_1"))
    door(client, JSON, calculation(business, for_call={"continuation": token, "call_id": "call_1"}))

    back_in_the_chat(client, business, fake_provider, token)

    assert spent(business) == 1


@pytest.mark.parametrize(
    ("for_call", "field"),
    [({"continuation": "x"}, "for_call.call_id"), ({"call_id": "call_1"}, "for_call.continuation"), ("call_1", "for_call")],
)
def test_a_mark_that_is_not_the_contract_is_refused(client, internal, business, answering, fake_provider, for_call, field):
    response = door(client, JSON, calculation(business, for_call=for_call))

    assert (response.status_code, error_code(response)) == (422, "invalid_payload")
    assert any(name.startswith(field) for name in response.json()["error"]["fields"])
    assert spent(business) == 0
