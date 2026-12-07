"""The panel's assistant dictates and reads aloud with the browser's own speech recognition and voice: erplora.com has
no door for a dictation's audio and no voice of its own, so no audio of a person reaches its server.
"""

import json
import re

import pytest
from config.api import api
from live.ninja import operation_ids

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("spa_manifest")]

HOST = "localhost:8001"
SPEECH_ROUTES = (
    "/api/assistant/transcribe",
    "/api/assistant/speak",
    "/internal/speech/transcribe",
    "/internal/speech/synthesize",
)
SPEECH_OPERATIONS = {"base.assistant.transcribe", "base.assistant.speak"}


@pytest.mark.parametrize("route", SPEECH_ROUTES)
def test_no_route_takes_a_dictation_or_answers_a_voice(client, route):
    response = client.post(route, data="{}", content_type="application/json", HTTP_HOST=HOST)

    assert response.status_code == 404


def test_no_operation_names_a_dictation_or_a_voice():
    assert not SPEECH_OPERATIONS & operation_ids(api)


def test_the_shell_is_told_of_no_server_voice(client):
    page = client.get("/launch", HTTP_HOST=HOST).content.decode()

    config = json.loads(re.search(r'<script id="spa-config" type="application/json" nonce="[^"]+">(.*?)</script>', page, re.S)[1])
    assert "assistantSpeech" not in config
