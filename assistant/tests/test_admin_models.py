"""Choosing a provider's models in the admin: «Choose models from the provider» asks the
provider's API (here ``fake_provider``, a real HTTP server on ``127.0.0.1``) for its chat models; the staff tick the
ones to keep and the provider's page lists them, with their prices to correct by hand."""

import re

import pytest
from django.contrib.messages import get_messages

from assistant.models import AIModel, AIProvider, AIRoutingPolicy
from assistant.tests.conftest import API_KEY, grant

pytestmark = pytest.mark.django_db


@pytest.fixture
def listed_provider(fake_provider, openai_key):
    """An OpenAI-compatible provider at the fake server, with its key, whose API lists two chat models and one that is not."""
    provider = AIProvider.objects.create(
        slug="local", name="Local", kind="openai", base_url=f"{fake_provider.url}/v1", key_variable="OPENAI_API_KEY"
    )
    fake_provider.reply(
        "GET",
        "/v1/models",
        always=True,
        json={"data": [{"id": "gpt-e2e-large"}, {"id": "gpt-e2e-mini"}, {"id": "text-embedding-e2e"}]},
    )
    return provider


def choose_url(provider) -> str:
    return f"/admin/assistant/aiprovider/{provider.pk}/models/"


@pytest.fixture
def as_ai_admin(client, ai_admin):
    client.force_login(ai_admin)
    return client


def test_the_page_lists_the_chat_models_of_the_provider_and_ticks_the_ones_it_has(as_ai_admin, listed_provider, fake_provider):
    AIModel.objects.create(provider=listed_provider, model_id="gpt-e2e-mini", display_name="Mini")

    response = as_ai_admin.get(choose_url(listed_provider))

    page = response.content.decode()
    assert response.status_code == 200
    assert 'value="gpt-e2e-large"' in page and 'value="gpt-e2e-mini"' in page
    assert "text-embedding-e2e" not in page
    assert 'value="gpt-e2e-mini" checked' in page
    assert 'value="gpt-e2e-large" checked' not in page
    assert fake_provider.requests[0].headers["authorization"] == f"Bearer {API_KEY}"
    assert API_KEY not in page


def test_saving_the_choice_keeps_exactly_the_ticked_models(as_ai_admin, listed_provider):
    AIModel.objects.create(provider=listed_provider, model_id="gpt-old", display_name="Old")

    response = as_ai_admin.post(
        choose_url(listed_provider),
        {
            "listed": ["gpt-e2e-large", "gpt-e2e-mini"],
            "name:gpt-e2e-large": "gpt-e2e-large",
            "context:gpt-e2e-large": "0",
            "name:gpt-e2e-mini": "gpt-e2e-mini",
            "context:gpt-e2e-mini": "0",
            "models": ["gpt-e2e-large"],
        },
    )

    assert response.status_code == 302
    assert response["Location"] == f"/admin/assistant/aiprovider/{listed_provider.pk}/change/"
    assert list(AIModel.objects.filter(provider=listed_provider).values_list("model_id", flat=True)) == ["gpt-e2e-large"]
    [message] = [str(m) for m in get_messages(response.wsgi_request)]
    assert message == "Local: 1 new, 0 kept, 1 removed, 0 in use by the policy."


def test_a_model_the_policy_uses_is_kept_and_said_so(as_ai_admin, listed_provider):
    used = AIModel.objects.create(provider=listed_provider, model_id="gpt-old", display_name="Old")
    policy = AIRoutingPolicy.solo()
    policy.active_model = used
    policy.save()

    response = as_ai_admin.post(choose_url(listed_provider), {"listed": [], "models": []})

    assert AIModel.objects.filter(pk=used.pk).exists()
    assert [str(m) for m in get_messages(response.wsgi_request)] == ["Local: 0 new, 0 kept, 0 removed, 1 in use by the policy."]


def test_a_provider_without_a_key_says_where_it_goes(as_ai_admin, fake_provider):
    provider = AIProvider.objects.create(
        slug="nokey", name="No key", kind="openai", base_url=f"{fake_provider.url}/v1", key_variable="OPENAI_API_KEY"
    )

    page = as_ai_admin.get(choose_url(provider)).content.decode()

    assert "This provider has no key in the environment: fill the variable its page names." in page
    assert fake_provider.requests == []


def test_a_refused_key_shows_the_reason_of_the_provider(as_ai_admin, fake_provider, openai_key):
    provider = AIProvider.objects.create(
        slug="refused", name="Refused", kind="openai", base_url=f"{fake_provider.url}/v2", key_variable="OPENAI_API_KEY"
    )
    fake_provider.reply("GET", "/v2/models", status=401, json={"error": {"message": "Invalid key"}})

    page = as_ai_admin.get(choose_url(provider)).content.decode()

    assert "The provider did not give its models: openai: Invalid key" in page


def test_the_page_of_the_provider_offers_to_choose_its_models_and_lists_them(as_ai_admin, listed_provider):
    AIModel.objects.create(provider=listed_provider, model_id="gpt-e2e-mini", display_name="Mini")

    page = as_ai_admin.get(f"/admin/assistant/aiprovider/{listed_provider.pk}/change/").content.decode()

    assert choose_url(listed_provider) in page
    assert "Choose models from the provider" in page
    assert 'value="gpt-e2e-mini"' in page


def test_the_models_have_their_own_list(as_ai_admin, listed_provider):
    AIModel.objects.create(provider=listed_provider, model_id="gpt-e2e-mini", display_name="Mini")

    page = as_ai_admin.get("/admin/assistant/aimodel/").content.decode()

    assert "Mini" in page and "gpt-e2e-mini" in page


def test_without_a_session_the_page_asks_to_sign_in(client, listed_provider):
    response = client.get(choose_url(listed_provider))

    assert response.status_code == 302
    assert "/admin/login/" in response["Location"]


@pytest.mark.parametrize("held", [(), ("view_aiprovider",), ("view_aiprovider", "add_aimodel")])
def test_a_member_of_the_staff_without_the_permissions_is_refused(client, make_user, listed_provider, fake_provider, held):
    member = grant(make_user("member@erplora.com", is_staff=True), *held)
    client.force_login(member)

    assert client.get(choose_url(listed_provider)).status_code == 403
    assert client.post(choose_url(listed_provider), {"listed": ["gpt-e2e-large"], "models": ["gpt-e2e-large"]}).status_code == 403
    assert not AIModel.objects.exists()
    assert fake_provider.requests == []


def test_an_account_that_is_not_staff_never_enters(client, make_user, listed_provider):
    customer = grant(make_user("customer@example.com"), "view_aiprovider", "add_aimodel", "delete_aimodel")
    client.force_login(customer)

    response = client.get(choose_url(listed_provider))

    assert response.status_code == 302
    assert "/admin/login/" in response["Location"]


def test_a_provider_that_lists_no_chat_model_says_so(as_ai_admin, fake_provider, openai_key):
    provider = AIProvider.objects.create(
        slug="empty", name="Empty", kind="openai", base_url=f"{fake_provider.url}/v3", key_variable="OPENAI_API_KEY"
    )
    fake_provider.reply("GET", "/v3/models", json={"data": [{"id": "text-embedding-3-small"}]})

    page = as_ai_admin.get(choose_url(provider)).content.decode()

    assert "The provider listed no chat models." in page
    assert 'name="models"' not in page


def test_an_unknown_provider_is_a_404(as_ai_admin):
    assert as_ai_admin.get("/admin/assistant/aiprovider/0190b3a0-0000-7000-8000-000000000000/models/").status_code == 404


def test_an_address_that_names_no_provider_is_a_404(as_ai_admin):
    assert as_ai_admin.get("/admin/assistant/aiprovider/not-an-id/models/").status_code == 404
    assert as_ai_admin.post("/admin/assistant/aiprovider/not-an-id/models/", {"listed": [], "models": []}).status_code == 404


def _new_provider_form(page: str, **fields) -> dict:
    """What «Add AI provider» posts: the fields, and the empty management forms of its inlines as the page draws them."""
    empty = {name: "0" for name in re.findall(r'name="([\w-]+-(?:TOTAL_FORMS|INITIAL_FORMS))"', page)}
    return {**empty, "is_enabled": "on", "key_variable": "OPENAI_API_KEY", **fields}


def test_azure_speech_is_no_api_the_admin_can_add(as_ai_admin):
    """The same form with an API it keeps goes through: only the kind is refused."""
    url = "/admin/assistant/aiprovider/add/"
    page = as_ai_admin.get(url).content.decode()

    assert "azure_speech" not in page and "Azure" not in page
    refused = as_ai_admin.post(url, _new_provider_form(page, name="Azure", slug="azure-speech", kind="azure_speech"))

    assert refused.status_code == 200
    assert "kind" in refused.context["adminform"].form.errors
    assert not AIProvider.objects.exists()
    added = as_ai_admin.post(url, _new_provider_form(page, name="Azure", slug="azure-speech", kind="openai"))
    assert added.status_code == 302
    assert AIProvider.objects.get().kind == "openai"


def test_every_provider_offers_its_models_to_choose(as_ai_admin, listed_provider):
    change = as_ai_admin.get(f"/admin/assistant/aiprovider/{listed_provider.pk}/change/").content.decode()

    assert "models-TOTAL_FORMS" in change and choose_url(listed_provider) in change



def test_a_model_keeps_the_prices_of_the_providers_cache_to_correct_by_hand(as_ai_admin, listed_provider):
    model = AIModel.objects.create(provider=listed_provider, model_id="gpt-e2e-mini", display_name="Mini")

    page = as_ai_admin.get(f"/admin/assistant/aimodel/{model.pk}/change/", HTTP_ACCEPT_LANGUAGE="es").content.decode()

    assert 'name="price_cache_read_per_1m"' in page and 'name="price_cache_write_per_1m"' in page
    assert "Precio de lectura de la caché" in page and "Precio de escritura en la caché" in page
    assert "Vacío: el precio de entrada." in page


def test_whether_a_model_accepts_a_forced_tool_is_ticked_by_hand(as_ai_admin, listed_provider):
    model = AIModel.objects.create(provider=listed_provider, model_id="gpt-e2e-mini", display_name="Mini")

    page = as_ai_admin.get(f"/admin/assistant/aimodel/{model.pk}/change/", HTTP_ACCEPT_LANGUAGE="es").content.decode()
    inline = as_ai_admin.get(f"/admin/assistant/aiprovider/{listed_provider.pk}/change/").content.decode()

    assert 'name="supports_tool_choice"' in page and "Herramienta obligada" in page
    assert "un turno que necesita una respuesta con forma fija lo salta" in page
    assert 'name="models-0-supports_tool_choice"' in inline


def test_whether_a_model_reasons_is_chosen_by_hand(as_ai_admin, listed_provider):
    model = AIModel.objects.create(provider=listed_provider, model_id="gpt-e2e-mini", display_name="Mini")

    page = as_ai_admin.get(f"/admin/assistant/aimodel/{model.pk}/change/", HTTP_ACCEPT_LANGUAGE="es").content.decode()
    inline = as_ai_admin.get(f"/admin/assistant/aiprovider/{listed_provider.pk}/change/").content.decode()

    assert 'name="reasoning"' in page and "Razonamiento" in page
    assert "Por defecto del proveedor" in page and "Apagado" in page and "Encendido" in page
    assert "un valor que el modelo no admite no se manda" in page
    assert 'name="models-0-reasoning"' in inline
