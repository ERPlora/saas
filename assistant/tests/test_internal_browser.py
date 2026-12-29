"""ASSISTANT-F30 · Answer a turn of the Hub's assistant whose tools the person's browser runs.

``POST /internal/assistant/browser/stream`` is the live turn (ASSISTANT-F12) with a prompt in two parts: the ``index``
of the business's operations, the same at every turn, and the ``instructions``, whose last paragraph is the person's
language. It answers the same frames, spends the same allowance and the same budget as the other doors of the turn,
and what it spent is kept apart by its ``mode``.
"""

import logging
from decimal import Decimal

import pytest
from django.test import Client

from assistant import queries, server_tools
from assistant.internal import TURN_BODY_BYTES
from assistant.models import AssistantUsage
from assistant.schemas import Caller
from assistant.services.platform_actor import platform_context
from assistant.tests.conftest import on_plan, openai_answer, openai_tool_call
from assistant.tests.doors import door, error_code, frames

BROWSER = "/internal/assistant/browser/stream"
SERVER = "/internal/assistant/chat/stream"
COMPLETIONS = "/v1/chat/completions"
INDEX = "Customers — customer: customer(list, detail, create!)"
RULES = "You are the assistant of Bar Manolo."
LANGUAGE = "Write everything in Spanish."

pytestmark = pytest.mark.django_db


def tool(name: str) -> dict:
    return {"type": "function", "name": name, "description": "A tool.", "parameters": {"type": "object", "properties": {}}}


CALL_OPERATION = tool("hub_call_operation")


@pytest.fixture
def client():
    return Client()


def user(text: str) -> dict:
    return {"role": "user", "content": text}


def turn(business, *messages, **change) -> dict:
    return {
        "hub": business.slug,
        "messages": list(messages) or [user("Hola")],
        "index": INDEX,
        "instructions": f"{RULES}\n\n{LANGUAGE}",
        "tools": [CALL_OPERATION],
        **change,
    }


def sent(fake_provider) -> list[dict]:
    return [seen.body for seen in fake_provider.requests if seen.path == COMPLETIONS]


def names_of(body: dict) -> list[str]:
    return [offered["function"]["name"] for offered in body.get("tools", [])]


def with_result(call_id: str = "call_1") -> list[dict]:
    """The conversation the Hub sends back once the browser ran the tool: the model's message and its result."""
    asked = {"id": call_id, "type": "function", "function": {"name": "hub_call_operation", "arguments": "{}"}}
    return [
        user("Hola"),
        {"role": "assistant", "content": "", "tool_calls": [asked]},
        {"role": "tool", "tool_call_id": call_id, "content": '{"result": []}'},
    ]


def continuation_of(got: list) -> str:
    return next(frame for frame in got if isinstance(frame, dict) and frame["type"] == "response")["continuation"]


def used(business) -> int:
    return queries.usage.usage_show(platform_context(), Caller(hub_id=business.pk)).used


class TestTheAnswer:
    def test_the_answer_is_the_live_turns_frames(self, client, internal, business, answering, fake_provider):
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Hola", ", Olga."))

        response = door(client, BROWSER, turn(business))

        assert response.status_code == 200
        assert response["Content-Type"] == "text/event-stream"
        assert "no-cache" in response["Cache-Control"]
        assert response["X-Accel-Buffering"] == "no"
        got = frames(response)
        assert [frame["type"] if isinstance(frame, dict) else frame for frame in got] == [
            "text_delta", "text_delta", "response", "usage", "[DONE]",
        ]
        assert got[3] == {"type": "usage", "used": 1, "limit": 30, "resets_at": got[3]["resets_at"], "demo": False}

    def test_the_model_reads_the_index_then_the_instructions_and_the_language_last(
        self, client, internal, business, answering, fake_provider
    ):
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Hola"))

        frames(door(client, BROWSER, turn(business)))

        [body] = sent(fake_provider)
        assert body["messages"][0] == {"role": "system", "content": f"{INDEX}\n\n{RULES}\n\n{server_tools.rules()}\n\n{LANGUAGE}"}
        assert names_of(body)[0] == "hub_call_operation"

    def test_erploras_own_tools_run_here_as_in_the_other_doors(self, client, internal, business, answering, fake_provider, settings):
        settings.BRAVE_SEARCH_API_KEY = "made-up-brave-key"
        fake_provider.reply("POST", COMPLETIONS, sse=openai_tool_call("current_datetime", "{}"))
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Hoy es lunes."))

        got = frames(door(client, BROWSER, turn(business)))

        first, second = sent(fake_provider)
        assert {"current_datetime", "currency_rate", "web_search"} <= set(names_of(first))
        assert second["messages"][-1]["role"] == "tool"
        assert got[0] == {"type": "text_delta", "text": "Hoy es lunes."}

    def test_the_model_is_never_obliged_to_a_tool(self, client, internal, business, answering, fake_provider):
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Hola"))

        frames(door(client, BROWSER, turn(business, tool_choice="hub_call_operation")))

        [body] = sent(fake_provider)
        assert body.get("tool_choice", "auto") == "auto"

    def test_a_failure_of_the_provider_is_an_error_frame_and_its_message_is_given_back(
        self, client, internal, business, answering, fake_provider
    ):
        fake_provider.reply("POST", COMPLETIONS, status=400, json={"error": {"message": "bad"}})

        got = frames(door(client, BROWSER, turn(business)))

        assert (got[0]["type"], got[0]["code"]) == ("error", "assistant.provider_rejected")
        assert got[1]["used"] == 0
        assert AssistantUsage.objects.get(hub=business).mode == "browser"


class TestWhatItSpends:
    def test_a_request_costs_one_message_whatever_rounds_its_tools_take(self, client, internal, business, answering, fake_provider):
        fake_provider.reply("POST", COMPLETIONS, sse=openai_tool_call("hub_call_operation", "{}", tokens=(1000, 10)))
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("No tienes clientes.", tokens=(2000, 20)))

        asked = frames(door(client, BROWSER, turn(business)))
        answered = frames(door(client, BROWSER, turn(business, *with_result(), continuation=continuation_of(asked), tools=[])))

        assert [frame["name"] for frame in asked if isinstance(frame, dict) and frame["type"] == "function_call"] == ["hub_call_operation"]
        assert answered[-2]["used"] == 1
        [row] = AssistantUsage.objects.filter(hub=business)
        assert (row.mode, row.model, row.messages) == ("browser", "gpt-test", 1)
        assert (row.tokens_input, row.tokens_output, row.cost_usd) == (3000, 30, Decimal("0.00624"))

    def test_a_pass_already_used_costs_a_message(self, client, internal, business, answering, fake_provider):
        fake_provider.reply("POST", COMPLETIONS, sse=openai_tool_call("hub_call_operation", "{}"))
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Ok"), always=True)
        token = continuation_of(frames(door(client, BROWSER, turn(business))))

        spent = [
            frames(door(client, BROWSER, turn(business, *with_result(), continuation=token)))[-2]["used"] for _ in range(2)
        ]

        assert spent == [1, 2]

    def test_each_mode_has_its_row_and_the_allowance_counts_both(self, client, internal, business, answering, fake_provider):
        on_plan(business, "free", assistant_messages_per_month=2)
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Ok"), always=True)

        frames(door(client, SERVER, {"hub": business.slug, "messages": [user("Hola")]}))
        frames(door(client, BROWSER, turn(business)))
        refused = door(client, BROWSER, turn(business))

        assert dict(AssistantUsage.objects.filter(hub=business).values_list("mode", "messages")) == {"server": 1, "browser": 1}
        assert (refused.status_code, error_code(refused)) == (429, "assistant.quota_exceeded")
        assert (refused.json()["error"]["used"], refused.json()["error"]["limit"]) == (2, 2)
        assert used(business) == 2

    def test_the_line_of_each_call_to_the_model_says_its_mode(self, client, internal, business, answering, fake_provider, caplog):
        caplog.set_level(logging.INFO)
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Ok"), always=True)

        frames(door(client, BROWSER, turn(business)))
        frames(door(client, SERVER, {"hub": business.slug, "messages": [user("Hola")]}))

        lines = [record.getMessage().split() for record in caplog.records if record.getMessage().startswith("assistant.turn.model_call ")]
        assert [next(word for word in line if word.startswith("mode=")) for line in lines] == ["mode=browser", "mode=server"]


class TestWhatItRefuses:
    @pytest.mark.parametrize(
        ("change", "field"),
        [
            ({"index": "x" * 30_001}, "index"),
            ({"instructions": "x" * 50_001}, "instructions"),
            ({"tools": [tool(f"tool_{number}") for number in range(19)]}, "tools"),
            ({"tools": []}, "body"),
            ({"messages": []}, "messages"),
            ({"messages": [user("Hola")] * 1001}, "messages"),
        ],
        ids=["a long index", "long instructions", "too many tools", "no tools in a new request", "no messages", "too many messages"],
    )
    def test_a_turn_out_of_its_contract_never_reaches_the_model(
        self, client, internal, business, answering, fake_provider, change, field
    ):
        response = door(client, BROWSER, turn(business, **change))

        assert (response.status_code, error_code(response)) == (422, "invalid_payload")
        assert list(response.json()["error"]["fields"]) == [field]
        assert sent(fake_provider) == []

    def test_a_turn_at_the_limits_is_answered(self, client, internal, business, answering, fake_provider):
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Ok"))
        full = {"index": "i" * 30_000, "instructions": "x" * 50_000, "tools": [tool(f"tool_{number}") for number in range(18)]}

        assert frames(door(client, BROWSER, turn(business, **full)))[-1] == "[DONE]"

    @pytest.mark.parametrize("part", ["index", "instructions"])
    def test_a_turn_without_one_of_the_parts_of_its_prompt_is_refused(self, client, internal, business, part):
        payload = turn(business)
        del payload[part]

        response = door(client, BROWSER, payload)

        assert (response.status_code, list(response.json()["error"]["fields"])) == (422, [part])

    def test_an_unsigned_turn_is_refused(self, client, internal, business):
        response = door(client, BROWSER, turn(business), signed=False)

        assert (response.status_code, error_code(response)) == (401, "unauthorized")

    def test_it_spends_the_budget_of_the_other_turns(self, client, internal, business, settings, answering, fake_provider):
        settings.ASSISTANT_TURN_RATELIMIT = "1/h"
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Ok"))
        frames(door(client, SERVER, {"hub": business.slug, "messages": [user("Hola")]}))

        response = door(client, BROWSER, turn(business))

        assert (response.status_code, error_code(response)) == (429, "rate_limited")

    def test_a_body_over_the_turns_limit_is_refused_before_it_is_read(self, client, internal, business):
        response = client.post(
            BROWSER, data=b"{}", content_type="application/json", HTTP_HOST="localhost", CONTENT_LENGTH=str(TURN_BODY_BYTES + 1)
        )

        assert (response.status_code, error_code(response)) == (413, "payload_too_large")
