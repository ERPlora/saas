"""The doors the Hub calls under ``/internal``: a signed POST whose JSON body is the door's contract.

Every refusal is the single envelope, and what the headers already rule out is refused before the body is read.
"""

import io
import json
import time

import pytest
from django.core.handlers.asgi import ASGIRequest
from django.http import JsonResponse
from django.test import RequestFactory
from live.errors import NotFound
from ninja import Schema

from accounts.signing import sign, signed_headers
from base.signed_door import door

SECRET = "test-internal-secret"
PATH = "/internal/greet"
LIMIT = 200


class GreetIn(Schema):
    name: str
    times: int = 1


@door(GreetIn, max_bytes=LIMIT)
def greet(request, data: GreetIn) -> JsonResponse:
    """Say hello."""
    if data.name == "nobody":
        raise NotFound("No such person.", code="greet.unknown")
    return JsonResponse({"hello": data.name, "times": data.times, "from": request.headers.get("X-From", "")})


@pytest.fixture(autouse=True)
def _secret(settings):
    settings.INTERNAL_SHARED_SECRET = SECRET
    settings.INTERNAL_SHARED_SECRET_PREVIOUS = ""


def call(payload=None, *, raw: bytes | None = None, method="POST", path=PATH, headers=None, **extra):
    body = raw if raw is not None else json.dumps(payload or {"name": "Ana"}).encode()
    signed = headers if headers is not None else signed_headers(method, path, body, int(time.time()), SECRET)
    request = RequestFactory().generic(method, path, body, content_type="application/json", headers=signed, **extra)
    return greet(request)


def refused(response) -> tuple[int, str]:
    return response.status_code, json.loads(response.content)["error"]["code"]


def test_a_signed_call_gets_the_door_s_answer_and_nothing_keeps_it():
    response = call({"name": "Ana", "times": 2})

    assert (response.status_code, json.loads(response.content)) == (200, {"hello": "Ana", "times": 2, "from": ""})
    assert "no-store" in response["Cache-Control"]


def test_the_door_reads_the_request_too():
    body = b'{"name": "Ana"}'
    signed = signed_headers("POST", PATH, body, int(time.time()), SECRET)

    assert json.loads(call(raw=body, headers={**signed, "X-From": "bar-pepe"}).content)["from"] == "bar-pepe"


def test_a_call_signed_over_its_body_alone_is_heard():
    body, now = b'{"name": "Ana"}', int(time.time())
    headers = {"X-Erplora-Timestamp": str(now), "X-Erplora-Signature": sign(body, now, SECRET)}

    assert call(raw=body, headers=headers).status_code == 200


def test_it_needs_no_csrf_token_and_keeps_its_name():
    assert greet.csrf_exempt is True
    assert (greet.__name__, greet.__doc__) == ("greet", "Say hello.")


def test_only_post():
    response = call(method="GET")

    assert refused(response) == (405, "method_not_allowed")
    assert response["Allow"] == "POST"


@pytest.mark.parametrize(
    "headers",
    [
        {},
        signed_headers("POST", PATH, b'{"name": "Ana"}', int(time.time()), "another-secret"),
        signed_headers("POST", PATH, b'{"name": "Ana"}', int(time.time()) - 3600, SECRET),
        signed_headers("POST", "/internal/other", b'{"name": "Ana"}', int(time.time()), SECRET),
        signed_headers("POST", PATH, b'{"name": "Eve"}', int(time.time()), SECRET),
    ],
    ids=["none", "another secret", "stale", "another door", "another body"],
)
def test_a_call_that_is_not_the_hub_s_is_refused(headers):
    assert refused(call(raw=b'{"name": "Ana"}', headers=headers)) == (401, "unauthorized")


def test_a_v2_signature_covers_the_query():
    asked = f"{PATH}?x=1"
    of_the_bare_path = signed_headers("POST", PATH, b'{"name": "Ana"}', int(time.time()), SECRET)

    assert call(path=asked).status_code == 200
    assert refused(call(raw=b'{"name": "Ana"}', path=asked, headers=of_the_bare_path)) == (401, "unauthorized")


def test_a_body_over_the_door_s_limit_is_refused_by_its_stated_length():
    assert refused(call({"name": "a" * LIMIT})) == (413, "payload_too_large")


@pytest.mark.parametrize("stated", [b"5", None])
def test_a_length_understated_or_absent_is_caught_by_what_arrives(stated):
    """As Daphne hands it over: the body as it arrived, its length as the caller stated it, or not."""
    body = json.dumps({"name": "a" * LIMIT}).encode()
    signed = signed_headers("POST", PATH, body, int(time.time()), SECRET)
    headers = [(name.lower().encode(), value.encode()) for name, value in signed.items()]
    if stated is not None:
        headers.append((b"content-length", stated))
    scope = {"type": "http", "method": "POST", "path": PATH, "headers": headers}

    assert refused(greet(ASGIRequest(scope, io.BytesIO(body)))) == (413, "payload_too_large")


def test_a_door_takes_more_than_every_other_view(settings):
    settings.DATA_UPLOAD_MAX_MEMORY_SIZE = 4

    assert call().status_code == 200


@pytest.mark.parametrize("raw", [b"not json", b"[1]", b'{"times": 1}', b'{"name": "Ana", "times": "x"}'])
def test_a_body_out_of_contract_is_refused(raw):
    assert refused(call(raw=raw)) == (422, "invalid_payload")


def test_a_refusal_names_the_fields_and_never_repeats_what_they_said():
    response = call(raw=b'{"name": "Ana", "times": "a secret"}')

    assert list(json.loads(response.content)["error"]["fields"]) == ["times"]
    assert b"a secret" not in response.content


def test_an_operation_s_refusal_is_its_envelope():
    assert refused(call({"name": "nobody"})) == (404, "greet.unknown")
