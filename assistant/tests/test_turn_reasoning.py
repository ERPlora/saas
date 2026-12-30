"""Whether the model that answers reasons, as its row says: the Hub's turn sends it to the provider in the provider's
own words, and the provider's default sends nothing, as before the setting existed."""

import pytest
from django.test import Client

from assistant.tests.conftest import openai_answer
from assistant.tests.doors import door, frames

pytestmark = pytest.mark.django_db

COMPLETIONS = "/v1/chat/completions"
STREAM = "/internal/assistant/chat/stream"


def a_turn(business, fake_provider):
    fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Hola."))
    frames(door(Client(), STREAM, {"hub": business.slug, "messages": [{"role": "user", "content": "Hola"}], "instructions": "Be brief."}))
    [sent] = [seen for seen in fake_provider.requests if seen.path.endswith(COMPLETIONS)]
    return sent.body


@pytest.mark.parametrize(("reasoning", "thinking"), [("off", False), ("on", True)])
def test_the_hub_turn_asks_the_model_to_reason_as_its_row_says(internal, business, answering, fake_provider, reasoning, thinking):
    answering.model_id, answering.reasoning = "qwen3.8-flash", reasoning
    answering.save(update_fields=["model_id", "reasoning"])

    body = a_turn(business, fake_provider)

    assert body["enable_thinking"] is thinking


def test_with_the_providers_default_the_turn_says_nothing_of_reasoning(internal, business, answering, fake_provider):
    answering.model_id = "qwen3.8-flash"
    answering.save(update_fields=["model_id"])

    body = a_turn(business, fake_provider)

    assert answering.reasoning == "default"
    assert "enable_thinking" not in body and "reasoning_effort" not in body
