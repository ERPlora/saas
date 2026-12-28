"""ASSISTANT-F12 and ASSISTANT-F25 · the person's language is the last rule the model reads.

The Hub's chat and the panel close their instructions with the language of everything the model writes, in a paragraph
of its own (``live.assistant.language_rule``): left behind erplora.com's own rules, in English, the model wrote its
sentence before a tool in English. Each test reads the system message as the provider received it.
"""

import json

import pytest
from django.test import Client
from live.assistant import language_rule

from assistant import server_tools
from assistant.tests.conftest import openai_answer
from assistant.tests.doors import door, frames

pytestmark = pytest.mark.django_db

COMPLETIONS = "/v1/chat/completions"
#: Several paragraphs, as the Hub sends them: erplora.com's rules go behind all of them, not behind the first.
BODY = (
    "You are the assistant of the business «Bar Manolo» in ERPlora.\nAnswer in Spanish, short and plain.\n"
    "- Only help with this business: to anything else, say kindly that you only help with it.\n\n"
    "The business today:\n- It sells in EUR."
)
SPANISH = language_rule("es")


def sent_system(fake_provider) -> str:
    [sent] = [seen for seen in fake_provider.requests if seen.path.endswith(COMPLETIONS)]
    system = sent.body["messages"][0]
    assert system["role"] == "system"
    return system["content"]


@pytest.mark.parametrize(
    ("path", "read", "kept"),
    [("/internal/assistant/chat/stream", frames, False), ("/internal/assistant/chat", lambda response: response.json(), True)],
    ids=["live", "at-once"],
)
def test_a_hub_turn_ends_with_its_language_after_erploras_rules(path, read, kept, internal, business, answering, fake_provider):
    fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Hola."))
    turn = {"hub": business.slug, "messages": [{"role": "user", "content": "Hola"}], "instructions": f"{BODY}\n\n{SPANISH}"}

    read(door(Client(), path, turn))

    assert sent_system(fake_provider) == f"{BODY}\n\n{server_tools.rules(answer_kept=kept)}\n\n{SPANISH}"


def test_a_panel_turn_in_spanish_ends_with_its_language_after_erploras_rules(client, make_user, plans, answering, fake_provider):
    client.force_login(make_user("lena@example.com", first_name="Lena", language="es"))
    fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Hola."))
    body = json.dumps({"messages": [{"role": "user", "content": "¿Qué negocios tengo?"}]})

    frames(client.post("/api/assistant/turn", body, content_type="application/json", HTTP_HOST="localhost:8001"))

    system = sent_system(fake_provider)
    assert system.endswith(f"\n\n{SPANISH}")
    assert system.index(server_tools.rules()) < system.index(SPANISH)
    assert system.startswith("You are the assistant of erplora.com's panel")
