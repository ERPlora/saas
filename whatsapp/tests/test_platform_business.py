"""ERPlora's own business (``Hub.is_platform``, at the reserved address ``erp``) uses WhatsApp as any other business:
the Hub's doors know it, Meta's window hands its code back to it, its number and its templates travel in its snapshot
and what its customers write is delivered to it. It still has no plan nor payer, and nothing of them travels.

Meta is replaced at the HTTP border only (``respx``); the Hub is the real-HTTP double of hubs.
"""

import httpx
import pytest
import respx

from hubs.queries import hub_sync
from hubs.services import hub_push
from whatsapp import queries
from whatsapp.gateway import deliveries
from whatsapp.models import PhoneNumber, Template
from whatsapp.tests.conftest import APP_ID, CONFIG_ID, GRAPH, REDIRECT_URI
from whatsapp.tests.test_channel_contract import as_the_hub_reads_it
from whatsapp.tests.test_internal import ACCEPTED, PHONE_NUMBER_ID, SECRET, SEND, error_code, send
from whatsapp.tests.test_internal_connect import config, connect, disconnect, meta_happy
from whatsapp.tests.test_parse import messages, text
from whatsapp.tests.test_services import ingest
from whatsapp.tests.test_signup_return import CODE, NONCE, page, posted

pytestmark = pytest.mark.django_db


@pytest.fixture
def internal(settings, whatsapp_on):
    settings.INTERNAL_SHARED_SECRET = SECRET
    return settings


@pytest.fixture
def number(internal, platform_business):
    return PhoneNumber.objects.create(
        hub=platform_business, phone_number_id=PHONE_NUMBER_ID, display_phone="+34 910 00 00 00",
        display_name="ERPlora", waba_id="W", access_token="EAAG-token",
    )


class TestItsNumber:
    @pytest.mark.parametrize("named_by", ["slug", "id"])
    def test_the_hub_gets_what_opens_metas_window(self, client, internal, platform_business, named_by):
        response = config(client, hub=str(getattr(platform_business, named_by)))

        assert (response.status_code, response.json()) == (200, {
            "configured": True, "app_id": APP_ID, "config_id": CONFIG_ID, "graph_version": "v25.0",
            "redirect_uri": REDIRECT_URI,
        })

    def test_metas_window_hands_the_code_back_to_its_hub(self, client, settings):
        settings.HUB_CALLBACK_TEMPLATE = "https://{slug}.erplora.com/auth/callback"

        handed = posted(page(client, code=CODE, state=f"erp.{NONCE}"))

        assert (handed["target"], handed["message"]["code"]) == ("https://erp.erplora.com", CODE)

    @respx.mock
    def test_the_number_the_window_chose_is_its_own(self, client, internal, platform_business):
        meta_happy()

        response = connect(client, hub="erp")

        assert (response.status_code, response.json()["connected"]) == (200, True)
        assert PhoneNumber.objects.get().hub == platform_business

    def test_it_disconnects_it(self, client, number):
        number.access_token = ""
        number.save()

        assert disconnect(client, hub="erp").json() == {"disconnected": True}
        assert not PhoneNumber.objects.get().is_active

    def test_a_demo_still_connects_no_number(self, client, internal, platform_business):
        response = config(client, hub="demo-1a2b3c4d")

        assert (response.status_code, error_code(response)) == (404, "hub_unknown")


class TestItsMessages:
    @respx.mock
    def test_it_sends(self, client, number):
        route = respx.post(SEND).mock(return_value=httpx.Response(200, json=ACCEPTED))

        response = send(client, {"hub": "erp", "to": "+34600111222", "type": "text", "text": "Sí, mañana"})

        assert (response.status_code, route.call_count) == (200, 1)
        assert str(route.calls.last.request.url).startswith(GRAPH)

    def test_what_a_customer_writes_to_it_reaches_its_hub(self, number, hub_double):
        ingest(messages(text("wamid.1", body="Hola")))

        deliveries.deliver_pass()

        (call,) = hub_double.calls_to("POST", "/internal/whatsapp/inbound")
        assert (call.body["hub"], call.body["text"]) == ("erp", "Hola")


class TestItsSnapshot:
    def test_it_carries_its_number_and_templates_as_the_hub_reads_them(self, number, platform_business):
        Template.objects.create(hub=platform_business, name="recordatorio", language="es", status="APPROVED")

        block = as_the_hub_reads_it(platform_business)

        assert (block.status, block.phone_number, block.display_name) == ("connected", "+34910000000", "ERPlora")
        assert [(template.name, template.status) for template in block.templates] == [("recordatorio", "APPROVED")]

    def test_it_carries_nothing_of_a_plan(self, number, platform_business):
        assert set(hub_sync.hub_snapshot(platform_business.id)) == {"hub_id", "slug", "version", "members", "whatsapp"}

    def test_a_change_of_its_number_reaches_its_hub(self, client, number, platform_business, hub_double):
        assert hub_push.sync_hub(platform_business.id) is True
        number.access_token = ""
        number.save()

        disconnect(client, hub="erp")
        assert hub_push.sync_hub(platform_business.id) is True

        pushed = [call.body["whatsapp"]["status"] for call in hub_double.calls if call.path.endswith("/state")]
        assert pushed == ["connected", "not_connected"]

    def test_it_says_nothing_of_the_number_of_a_customers_business(self, number, business):
        assert queries.channel_block(business.id)["status"] == "not_connected"
