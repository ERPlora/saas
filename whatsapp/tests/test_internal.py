"""Door 5, ``POST /internal/whatsapp/send``, and door 6,
``POST /internal/whatsapp/erase`` (the Hub's WORKBOOK ``whatsapp_inbox``, «Contrato con el SaaS»).

The Hub calls them signed (v1 over the body, as ``apps/whatsapp_inbox/gateway.py`` does), with an
``Idempotency-Key`` on the send. Answers of door 5: 200 ``{"wa_message_id"}`` (Meta accepted it); 409
``whatsapp.not_connected | reconnect_needed | window_closed | template_not_approved | recipient_blocked |
meta_rejected`` (it did not leave); another 4xx (also 429) did not leave; a 5xx: nobody knows, and the Hub retries with
the same key. erplora.com never sends the same key twice and counts no message: Meta bills the business for them.

Meta is replaced at the HTTP border only (``respx``).
"""

import json
import time
from datetime import timedelta

import httpx
import pytest
import respx
from django.utils import timezone

from live.context import Scope, system_context
from live.errors import OperationError

from accounts.signing import sign
from hubs.models import Hub
from whatsapp.models import Delivery, PhoneNumber, Send, Template
from whatsapp.schemas import SendClaimIn
from whatsapp.services import message_sends
from whatsapp.tests.conftest import GRAPH
from whatsapp.tests.test_parse import DISPLAY_NAME

SECRET = "test-internal-secret"
KEY = "0199e7c2-0000-7000-8000-000000000001"
PHONE_NUMBER_ID = "106540352242922"
SEND = f"{GRAPH}/{PHONE_NUMBER_ID}/messages"
ACCEPTED = {"messaging_product": "whatsapp", "contacts": [{"input": "34600111222", "wa_id": "34600111222"}],
            "messages": [{"id": "wamid.HBgLMzQ2MDAxMTEyMjIVAgARGBI"}]}


def door(client, path, payload, *, key=KEY, secret=SECRET, timestamp=None, raw=None):
    body = raw if raw is not None else json.dumps(payload, separators=(",", ":")).encode()
    stamp = int(time.time()) if timestamp is None else timestamp
    headers = {"HTTP_X_ERPLORA_TIMESTAMP": str(stamp), "HTTP_X_ERPLORA_SIGNATURE": sign(body, stamp, secret)}
    if key is not None:
        headers["HTTP_IDEMPOTENCY_KEY"] = key
    return client.post(path, data=body, content_type="application/json", HTTP_HOST="localhost", **headers)


def send(client, payload=None, **kwargs):
    payload = payload or {"hub": "bar-manolo", "to": "+34600111222", "type": "text", "text": "Sí, mañana a las 10"}
    return door(client, "/internal/whatsapp/send", payload, **kwargs)


def error_code(response) -> str:
    return response.json()["error"]["code"]


@pytest.fixture
def internal(settings, whatsapp_on):
    settings.INTERNAL_SHARED_SECRET = SECRET
    return settings


@pytest.fixture
def number(internal, business):
    return PhoneNumber.objects.create(
        hub=business, phone_number_id=PHONE_NUMBER_ID, display_phone="+34 910 00 00 00", waba_id="W",
        access_token="EAAG-token",
    )


@pytest.mark.django_db
class TestTheDoorsShape:
    def test_an_unsigned_call_is_refused_and_meta_never_called(self, client, number):
        with respx.mock:
            meta = respx.post(SEND)
            response = send(client, secret="not-the-secret")

        assert (response.status_code, error_code(response)) == (401, "unauthorized")
        assert not meta.called

    def test_a_stale_call_is_refused(self, client, number):
        assert send(client, timestamp=int(time.time()) - 301).status_code == 401

    def test_only_post(self, client, number):
        response = client.get("/internal/whatsapp/send", HTTP_HOST="localhost")

        assert response.status_code == 405

    @pytest.mark.parametrize(
        "payload",
        [
            {"hub": "bar-manolo", "type": "text", "text": "x"},
            {"hub": "bar-manolo", "to": "600", "type": "text", "text": "x"},
            {"hub": "bar-manolo", "to": "+34600111222", "type": "text", "text": "  "},
            {"hub": "bar-manolo", "to": "+34600111222", "type": "template"},
            {"hub": "bar-manolo", "to": "+34600111222", "type": "text", "text": "x", "template": {"name": "a", "language": "es"}},
            {"hub": "bar-manolo", "to": "+34600111222", "type": "image"},
        ],
    )
    def test_a_body_out_of_the_contract_is_422(self, client, number, payload):
        response = send(client, payload)

        assert (response.status_code, error_code(response)) == (422, "invalid_payload")

    def test_a_body_that_is_not_json_is_422(self, client, number):
        assert send(client, raw=b"nope").status_code == 422

    def test_without_its_key_nothing_is_sent(self, client, number):
        response = send(client, key=None)

        assert (response.status_code, error_code(response)) == (422, "invalid_payload")
        assert "Idempotency-Key" in response.json()["error"]["message"]

    def test_a_key_over_255_characters_is_422(self, client, number):
        assert send(client, key="k" * 256).status_code == 422

    def test_a_business_the_saas_does_not_know_is_404(self, client, number):
        """A demo is no business of the SaaS; it can never send from ERPlora's Meta app."""
        response = send(client, {"hub": "demo-1a2b3c4d", "to": "+34600111222", "type": "text", "text": "x"})

        assert (response.status_code, error_code(response)) == (404, "hub_unknown")

    def test_a_business_being_deleted_does_not_send(self, client, number, business):
        Hub.objects.filter(pk=business.pk).update(status=Hub.Status.DELETING)

        assert send(client).status_code == 404


@pytest.mark.django_db
class TestSending:
    @respx.mock
    def test_a_text_goes_to_meta_with_the_numbers_token(self, client, number, business):
        meta = respx.post(SEND).mock(return_value=httpx.Response(200, json=ACCEPTED))

        response = send(client)

        assert (response.status_code, response.json()) == (200, {"wa_message_id": "wamid.HBgLMzQ2MDAxMTEyMjIVAgARGBI"})
        request = meta.calls.last.request
        assert request.headers["Authorization"] == "Bearer EAAG-token"
        assert json.loads(request.content) == {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": "34600111222",
            "type": "text",
            "text": {"preview_url": False, "body": "Sí, mañana a las 10"},
        }
        assert request.extensions["timeout"]["read"] == 30, "the time Meta itself gives a message"
        assert Send.objects.get().wa_message_id == "wamid.HBgLMzQ2MDAxMTEyMjIVAgARGBI"

    @respx.mock
    def test_sending_leaves_the_snapshot_as_it_was(self, client, number, business):
        """No message is counted: a send changes nothing the Hub keeps of the channel."""
        respx.post(SEND).mock(return_value=httpx.Response(200, json=ACCEPTED))
        before = Hub.objects.get(pk=business.pk).state_version

        assert send(client).status_code == 200

        assert Hub.objects.get(pk=business.pk).state_version == before

    @respx.mock
    def test_a_template_goes_with_its_language_and_variables(self, client, number):
        meta = respx.post(SEND).mock(return_value=httpx.Response(200, json=ACCEPTED))

        send(client, {"hub": "bar-manolo", "to": "+34600111222", "type": "template",
                      "template": {"name": "recordatorio", "language": "es", "variables": ["Ana", "viernes"]}})

        assert json.loads(meta.calls.last.request.content)["template"] == {
            "name": "recordatorio",
            "language": {"code": "es"},
            "components": [{"type": "body", "parameters": [{"type": "text", "text": "Ana"}, {"type": "text", "text": "viernes"}]}],
        }

    @respx.mock
    def test_a_template_meta_has_not_approved_does_not_leave(self, client, number, business):
        Template.objects.create(hub=business, name="recordatorio", language="es", status="PENDING")
        meta = respx.post(SEND)

        response = send(client, {"hub": "bar-manolo", "to": "+34600111222", "type": "template",
                                 "template": {"name": "recordatorio", "language": "es"}})

        assert (response.status_code, error_code(response)) == (409, "whatsapp.template_not_approved")
        assert not meta.called and not Send.objects.exists()

    @respx.mock
    def test_a_template_made_in_whatsapp_manager_is_metas_to_judge(self, client, number):
        meta = respx.post(SEND).mock(return_value=httpx.Response(200, json=ACCEPTED))

        response = send(client, {"hub": "bar-manolo", "to": "+34600111222", "type": "template",
                                 "template": {"name": "otra", "language": "es"}})

        assert response.status_code == 200 and meta.called

    def test_without_a_connected_number_nothing_leaves(self, client, number, business):
        PhoneNumber.objects.filter(pk=number.pk).update(is_active=False)

        response = send(client)

        assert (response.status_code, error_code(response)) == (409, "whatsapp.not_connected")
        assert not Send.objects.exists()

    def test_a_number_whose_token_cannot_be_read_is_not_connected(self, client, number, settings):
        settings.FERNET_KEY = "SWDVBWsq5tg7Eo92t5sGAbJr_rvRBe0wPKwAaX5pvI8="

        assert error_code(send(client)) == "whatsapp.not_connected"


@pytest.mark.django_db
class TestTheSameKeyNeverSendsTwice:
    @respx.mock
    def test_a_retry_gets_the_first_answer_without_a_second_send(self, client, number, business):
        """The Hub retries a send it could not confirm with the same key."""
        meta = respx.post(SEND).mock(return_value=httpx.Response(200, json=ACCEPTED))

        first = send(client)
        second = send(client)

        assert first.json() == second.json() and second.status_code == 200
        assert meta.call_count == 1 and Send.objects.count() == 1

    def test_a_key_still_on_its_way_answers_5xx_so_the_hub_retries(self, client, number):
        Send.objects.create(hub=number.hub, idempotency_key=KEY)

        with respx.mock:
            meta = respx.post(SEND)
            response = send(client)

        assert (response.status_code, error_code(response)) == (503, "whatsapp.send_in_progress")
        assert not meta.called

    def test_a_key_another_call_claimed_a_moment_ago_answers_5xx_without_a_send(self, client, number, business, monkeypatch):
        """Two calls with one key, both past the lookup: the second insert breaks the key's uniqueness."""
        create = Send.objects.create

        def after_another_call(**fields):
            create(**fields)
            return create(**fields)

        monkeypatch.setattr(Send.objects, "create", after_another_call)
        with respx.mock:
            meta = respx.post(SEND)
            response = send(client)

        assert (response.status_code, error_code(response)) == (503, "whatsapp.send_in_progress")
        assert not meta.called

    @respx.mock
    def test_the_same_key_of_another_business_is_another_message(self, client, number, other_business):
        PhoneNumber.objects.create(hub=other_business, phone_number_id="2", display_phone="+34 2", waba_id="W2", access_token="t")
        respx.post(SEND).mock(return_value=httpx.Response(200, json=ACCEPTED))
        other = respx.post(f"{GRAPH}/2/messages").mock(return_value=httpx.Response(200, json={"messages": [{"id": "wamid.2"}]}))

        send(client)
        response = send(client, {"hub": "bar-pepe", "to": "+34600111222", "type": "text", "text": "x"})

        assert response.json() == {"wa_message_id": "wamid.2"} and other.called

    @pytest.mark.parametrize(
        "answer",
        [{}, {"messages": {"id": "wamid.1"}}, {"messages": []}, {"messages": ["x"]}, {"messages": [{"id": None}]}],
        ids=["no_messages", "not_a_list", "empty_list", "not_a_message", "null_id"],
    )
    @respx.mock
    def test_meta_accepting_without_an_id_is_never_sent_again(self, client, number, business, answer):
        """Meta took it (2xx) but gave no id: the Hub reads «unknown» and retries; erplora.com never sends it
        again."""
        meta = respx.post(SEND).mock(return_value=httpx.Response(200, json={"messaging_product": "whatsapp", **answer}))

        first = send(client)
        second = send(client)

        assert first.status_code == second.status_code == 502
        assert error_code(second) == "whatsapp.meta_no_id"
        assert meta.call_count == 1 and Send.objects.get().state == Send.State.SENT

    @respx.mock
    def test_an_id_longer_than_what_is_kept_is_cut_and_never_sent_again(self, client, number, business):
        meta = respx.post(SEND).mock(return_value=httpx.Response(200, json={"messages": [{"id": "w" * 300}]}))

        first = send(client)
        second = send(client)

        assert first.json() == second.json() == {"wa_message_id": "w" * 255}
        assert meta.call_count == 1 and Send.objects.get().wa_message_id == "w" * 255

    @respx.mock
    def test_an_answer_meta_never_gave_keeps_the_key_and_resends_after_two_minutes(
        self, client, number, business, caplog
    ):
        meta = respx.post(SEND).mock(side_effect=httpx.ReadTimeout("slow"))

        first = send(client)
        soon = send(client)
        Send.objects.update(updated_at=timezone.now() - timedelta(minutes=3))
        meta.mock(return_value=httpx.Response(200, json=ACCEPTED))
        later = send(client)

        assert (first.status_code, error_code(first)) == (502, "whatsapp.meta_unknown")
        assert "whatsapp.send.unknown hub=bar-manolo" in caplog.text
        assert (soon.status_code, error_code(soon)) == (503, "whatsapp.send_in_progress")
        assert later.status_code == 200
        assert meta.call_count == 2 and Send.objects.get().state == Send.State.SENT

    def test_a_key_that_is_sent_again_makes_a_second_call_meanwhile_wait(self, number, business):
        """Sending a key again starts its wait anew, as a first send does."""
        Send.objects.create(hub=business, idempotency_key=KEY)
        Send.objects.update(updated_at=timezone.now() - timedelta(minutes=3))
        ctx = system_context(Scope("platform", "whatsapp"))
        data = SendClaimIn(hub=business.slug, key=KEY)

        first = message_sends.message_claim(ctx, data)
        with pytest.raises(OperationError) as again:
            message_sends.message_claim(ctx, data)

        assert first.outcome == "claimed"
        assert (again.value.status, again.value.code) == (503, "whatsapp.send_in_progress")


@pytest.mark.django_db
class TestMetasRefusals:
    @pytest.mark.parametrize(
        ("meta_code", "code"),
        [
            (131047, "whatsapp.window_closed"),
            (470, "whatsapp.window_closed"),
            (131026, "whatsapp.recipient_blocked"),
            (131050, "whatsapp.recipient_blocked"),
            (132001, "whatsapp.template_not_approved"),
            (132015, "whatsapp.template_not_approved"),
            (100, "whatsapp.meta_rejected"),
        ],
    )
    @respx.mock
    def test_a_refusal_is_409_with_its_code_and_frees_the_key(
        self, client, number, business, caplog, meta_code, code
    ):
        meta = respx.post(SEND).mock(
            return_value=httpx.Response(400, json={"error": {"message": f"(#{meta_code}) Meta says no", "code": meta_code}})
        )

        response = send(client)
        again = send(client)

        assert (response.status_code, error_code(response)) == (409, code)
        assert "Meta says no" in response.json()["error"]["message"]
        assert f"whatsapp.send.refused hub=bar-manolo meta_status=400 meta_code={meta_code}" in caplog.text
        # Nothing left, and the same key can go out again (the Hub's «Retry»).
        assert not Send.objects.exists() and meta.call_count == 2 and again.status_code == 409

    @pytest.mark.parametrize(
        ("code", "message", "details", "reason"),
        [
            (131037, f"(#131037) {DISPLAY_NAME}", DISPLAY_NAME, f"(#131037) {DISPLAY_NAME}"),
            (
                131047, "(#131047) Re-engagement message", "More than 24 hours have passed since the recipient last replied.",
                "(#131047) Re-engagement message: More than 24 hours have passed since the recipient last replied.",
            ),
        ],
    )
    @respx.mock
    def test_the_refusals_reason_says_its_detail_only_when_it_adds_something(
        self, client, number, code, message, details, reason
    ):
        error = {"message": message, "type": "OAuthException", "code": code,
                 "error_data": {"messaging_product": "whatsapp", "details": details}, "fbtrace_id": "AbCdEf"}
        respx.post(SEND).mock(return_value=httpx.Response(400, json={"error": error}))

        response = send(client)

        assert response.status_code == 409
        assert response.json()["error"]["message"] == reason

    @respx.mock
    def test_metas_rate_limit_is_a_429_that_left_nothing(self, client, number, business):
        respx.post(SEND).mock(return_value=httpx.Response(400, json={"error": {"message": "Throughput", "code": 130429}}))

        response = send(client)

        assert (response.status_code, error_code(response)) == (429, "whatsapp.meta_rate_limited")
        assert not Send.objects.exists()

    def test_an_expired_or_withdrawn_permission_asks_to_reconnect_and_tells_the_hub(
        self, client, number, business, hub_double, django_capture_on_commit_callbacks
    ):
        """WHATSAPP-F06, F03: Meta's 190 (the business's
        permission expired, or the business withdrew it in Meta) is not «not connected»: only connecting the number
        again fixes it. The answer says so with its own code, the number is marked «needs reconnecting» and the Hub
        gets the snapshot that says it, with a newer version."""
        before = Hub.objects.get(pk=business.pk).state_version
        with respx.mock:
            respx.route(url__startswith=hub_double.url).pass_through()
            respx.post(SEND).mock(
                return_value=httpx.Response(
                    401, json={"error": {"message": "Session has expired", "type": "OAuthException", "code": 190}}
                )
            )
            with django_capture_on_commit_callbacks(execute=True):
                response = send(client)

        assert (response.status_code, error_code(response)) == (409, "whatsapp.reconnect_needed")
        assert "Session has expired" in response.json()["error"]["message"]
        assert PhoneNumber.objects.get(pk=number.pk).needs_reconnect is True
        assert not Send.objects.exists()
        version = Hub.objects.get(pk=business.pk).state_version
        assert version > before
        pushed = hub_double.calls_to("PUT", f"/internal/hubs/{business.pk}/state")[-1].body
        assert (pushed["version"], pushed["whatsapp"]["status"]) == (version, "reconnect_needed")

    @pytest.mark.parametrize("meta_code", [10, 200, 131031, 133010])
    @respx.mock
    def test_metas_other_connection_refusals_stay_not_connected_and_mark_nothing(self, client, number, meta_code):
        """Only 190 is the permission to reconnect: the other codes of a number Meta will not send from keep
        ``whatsapp.not_connected`` and leave the number as it was."""
        respx.post(SEND).mock(
            return_value=httpx.Response(400, json={"error": {"message": f"(#{meta_code}) Meta says no", "code": meta_code}})
        )

        response = send(client)

        assert (response.status_code, error_code(response)) == (409, "whatsapp.not_connected")
        assert PhoneNumber.objects.get(pk=number.pk).needs_reconnect is False

    @respx.mock
    def test_meta_unreachable_left_nothing_and_the_hub_retries(self, client, number, business):
        meta = respx.post(SEND).mock(side_effect=httpx.ConnectError("down"))

        response = send(client)

        assert (response.status_code, error_code(response)) == (503, "whatsapp.meta_unreachable")
        assert not Send.objects.exists()
        meta.mock(return_value=httpx.Response(200, json=ACCEPTED))
        assert send(client).status_code == 200

    @respx.mock
    def test_unreadable_trusted_certificates_left_nothing_and_the_hub_retries(
        self, client, number, business, unreadable_ca, monkeypatch
    ):
        """The server cannot load its trusted
        certificates, so nothing leaves for Meta: the key is free, as when Meta is not reached, and
        the same key sends once the server is fixed."""
        meta = respx.post(SEND).mock(return_value=httpx.Response(200, json=ACCEPTED))

        response = send(client)

        assert (response.status_code, error_code(response)) == (503, "whatsapp.meta_unreachable")
        assert not meta.called
        assert not Send.objects.exists()
        monkeypatch.delenv("SSL_CERT_FILE")
        assert send(client).status_code == 200


@pytest.mark.django_db
class TestNoMonthlyCap:
    @respx.mock
    def test_a_free_business_sends_every_message_meta_takes(self, client, number, business):
        """Meta bills the business for its messages: erplora.com neither counts them nor stops a send."""
        meta = respx.post(SEND).mock(return_value=httpx.Response(200, json=ACCEPTED))

        answers = {send(client, key=f"key-{n}").status_code for n in range(31)}

        assert answers == {200}
        assert meta.call_count == 31 and Send.objects.filter(state=Send.State.SENT).count() == 31


@pytest.mark.django_db
class TestForgettingANumber:
    def test_door_6_forgets_the_numbers_messages_and_those_ids_of_this_business_only(self, client, number, business, other_business):
        for hub, wamid, contact in ((business, "wamid.1", "34600111222"), (business, "wamid.2", "34611000000"),
                                    (business, "wamid.3", "34611000000"), (other_business, "wamid.9", "34600111222")):
            Delivery.objects.create(hub=hub, kind=Delivery.Kind.MESSAGE, wa_message_id=wamid, contact=contact)
        Delivery.objects.create(hub=business, kind=Delivery.Kind.STATUS, wa_message_id="wamid.2")

        response = door(client, "/internal/whatsapp/erase",
                        {"hub": "bar-manolo", "phone": "+34600111222", "wa_message_ids": ["wamid.2"]}, key=None)

        assert (response.status_code, response.json()) == (200, {"erased": True})
        left = sorted(Delivery.objects.values_list("hub__slug", "kind", "wa_message_id"))
        assert left == [("bar-manolo", "message", "wamid.3"), ("bar-pepe", "message", "wamid.9")]

    def test_door_6_for_an_unknown_business_is_404(self, client, internal):
        response = door(client, "/internal/whatsapp/erase", {"hub": "nobody", "phone": "+34600111222", "wa_message_ids": []}, key=None)

        assert (response.status_code, error_code(response)) == (404, "hub_unknown")

    def test_door_6_needs_a_number(self, client, number):
        response = door(client, "/internal/whatsapp/erase", {"hub": "bar-manolo", "wa_message_ids": []}, key=None)

        assert response.status_code == 422
