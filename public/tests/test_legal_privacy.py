"""The privacy policy, ``/legal/privacy/``, and the processors the legal pages name: AWS hosts the data, in its
Ireland region, eu-west-1 (who handles the email is in ``test_privacy_mail_processor.py``; what the policy says of the
AI assistant, in ``test_legal_privacy_assistant.py``).
"""

import re
from datetime import date

import pytest
from django.urls import reverse

from accounts.models import PRIVACY_VERSION
from public.tests.conftest import without_tokens
from public.tests.legal_pages import PAGES, list_items_naming, spanish


# --- Privacy policy ----------------------------------------------------------------------------


@pytest.mark.django_db
def test_privacy_returns_200(client):
    assert client.get("/en/legal/privacy/").status_code == 200


@pytest.mark.django_db
def test_privacy_page_mentions_privacy(client):
    assert "privacy" in client.get("/en/legal/privacy/").content.decode().lower()


@pytest.mark.django_db
def test_privacy_contains_spanish_marker(client):
    assert "Responsable del tratamiento" in spanish(client, "/en/legal/privacy/")


@pytest.mark.django_db
def test_privacy_says_what_happens_to_the_payer_when_the_account_is_deleted(client):
    """GDPR art. 17 and 17(3)(b): the payer details and the Stripe customer go with the account;
    an unpaid ERPlora invoice holds them 90 days at most, and the issued invoices keep their own copy."""
    english = client.get("/en/legal/privacy/").content.decode()
    html = spanish(client, "/en/legal/privacy/")

    assert "Payer details" in english
    assert "Datos del pagador" in html
    assert "se borran al eliminar tu cuenta" in html
    assert "90 días" in html


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("language", "name", "what", "until"),
    [
        ("en", "Support conversations", ("files you attach", "our answers", "browser"), ("until you delete it", "by email")),
        ("es", "Conversaciones con soporte", ("archivos que adjuntas", "nuestras respuestas", "navegador"), ("hasta que la eliminas", "por correo")),
    ],
)
def test_privacy_says_what_is_kept_of_a_support_conversation_and_until_when(client, language, name, what, until):
    """The chat keeps what is written; «Report a problem» only mails it (SUPPORT-F01, SUPPORT-F05)."""
    path = "/en/legal/privacy/"
    html = spanish(client, path) if language == "es" else client.get(path).content.decode()
    data, retention = list_items_naming(html, name)

    assert [words for words in what if words not in data] == []
    assert [words for words in until if words not in retention] == []


@pytest.mark.django_db
def test_the_privacy_date_moved_with_the_support_conversations(client):
    """An account that accepted the version of December 2, without them, accepts this one at its next sign-in."""
    assert PRIVACY_VERSION > date(2026, 12, 2)
    assert "December 2, 2026" not in client.get("/en/legal/privacy/").content.decode()
    assert "2 de diciembre de 2026" not in spanish(client, "/en/legal/privacy/")


@pytest.mark.django_db
def test_privacy_sections_are_numbered_consecutively(client):
    html = client.get("/en/legal/privacy/").content.decode()
    numbers = [int(n) for n in re.findall(r"<h2>(\d+)\.", html)]

    assert numbers, "the privacy page renders no numbered <h2> section at all"
    assert numbers == list(range(1, len(numbers) + 1))


@pytest.mark.django_db
def test_privacy_covers_updating_the_software_as_a_security_measure(client):
    """We modify the system that processes our customer's customers' data, unilaterally.

    Art. 28.3.a GDPR says a processor acts on documented instructions. If the policy never says
    that keeping the software current is part of the instructed service — and one of the art. 32
    measures — then every update we push is processing nobody documented.
    """
    html = spanish(client, "/en/legal/privacy/")

    assert "artículo 32" in html
    assert "actualiza" in html


@pytest.mark.django_db
def test_privacy_says_an_update_is_not_a_change_of_sub_processor(client):
    """Art. 28.2 GDPR reserves the objection right for NEW sub-processors."""
    html = spanish(client, "/en/legal/privacy/")

    assert "no es un cambio de subencargado" in html
    assert "oponerse" in html


#: The providers of language models the staff can choose, by name: the policy tells them as a category, which changes,
#: and names only the one whose servers in Germany it promises for a family of models.
MODEL_PROVIDERS = ("Anthropic", "OpenAI", "Google Gemini", "OpenRouter")


@pytest.mark.django_db
@pytest.mark.parametrize("language", ["en", "es"])
def test_privacy_tells_the_providers_of_language_models_as_a_category(client, language):
    """Art. 13.1.e GDPR takes the recipients or their categories: no provider of models is named, and whoever wants
    the list of today asks for it."""
    html = client.get("/en/legal/privacy/").content.decode() if language == "en" else spanish(client, "/en/legal/privacy/")
    [entry] = list_items_naming(html, {"en": "Language model providers:", "es": "Proveedores de modelos de lenguaje:"}[language])

    assert [name for name in MODEL_PROVIDERS if name in html] == []
    for piece in {
        "en": ("those that do best in our tests", "we change them when others do better", "so this list is open"),
        "es": ("los que mejor resultado dan en nuestras pruebas", "los cambiamos cuando otros los superan", "por eso esta lista es abierta"),
    }[language]:
        assert piece in entry, piece
    assert {"en": "You can ask us for the current list at", "es": "Puedes pedirnos la lista vigente en"}[language] in entry
    assert 'href="mailto:privacy@erplora.com"' in entry


@pytest.mark.django_db
@pytest.mark.parametrize("language", ["en", "es"])
def test_privacy_says_the_models_like_qwen_run_on_alibabas_servers_in_germany(client, language):
    """Said of when they are used: which models answer is the staff's choice, and the policy cannot say it is today."""
    html = client.get("/en/legal/privacy/").content.decode() if language == "en" else spanish(client, "/en/legal/privacy/")
    [entry] = list_items_naming(html, {"en": "Language model providers:", "es": "Proveedores de modelos de lenguaje:"}[language])

    for piece in {
        "en": ("When we use models such as Qwen, DeepSeek or GLM", "Alibaba's servers in Germany", "Alibaba (Netherlands) B.V.", "Frankfurt region"),
        "es": ("Cuando usamos modelos como Qwen, DeepSeek o GLM", "los servidores de Alibaba en Alemania", "Alibaba (Netherlands) B.V.", "región de Fráncfort"),
    }[language]:
        assert piece in entry, piece


@pytest.mark.django_db
def test_privacy_states_what_alibaba_serves_does_not_reach_china(client):
    """China has no adequacy decision, so silence here reads as a Chapter V transfer."""
    html = spanish(client, "/en/legal/privacy/")

    assert "NO se transfieren a China" in html


#: The other AI models by name: they change, and the policy names none.
AI_MODELS = ("Claude", "Haiku", "Sonnet", "Opus", "GPT", "Gemini", "Whisper", "whisper")


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("language", "marker", "outside_the_eea"),
    [
        ("en", "Language model providers:", "outside the European Economic Area"),
        ("es", "Proveedores de modelos de lenguaje:", "fuera del Espacio Económico Europeo"),
    ],
)
def test_privacy_says_the_ai_data_may_leave_the_eea_and_names_no_model(client, language, marker, outside_the_eea):
    """Never as processing in the EU: a provider may route the queries outside the EEA."""
    html = client.get("/en/legal/privacy/").content.decode() if language == "en" else spanish(client, "/en/legal/privacy/")
    [entry] = list_items_naming(html, marker)

    assert outside_the_eea in entry
    assert [model for model in AI_MODELS if re.search(rf"\b{model}\b", html)] == []


@pytest.mark.django_db
def test_privacy_describes_what_the_assistant_actually_sends_to_the_model(client):
    """No copy of the hub database, no stored conversation, only each query's result."""
    html = spanish(client, "/en/legal/privacy/").lower()

    assert "no se replica" in html or "no se copia" in html
    assert "no conservamos" in html or "no almacenamos" in html


@pytest.mark.django_db
def test_privacy_says_assistant_data_is_not_used_for_training(client):
    """Training on customer data is a purpose change (Art. 5.1.b) the customer never consented to."""
    html = spanish(client, "/en/legal/privacy/")

    assert "entrenar" in html or "entrenamiento" in html


@pytest.mark.django_db
def test_privacy_names_the_terms_of_use_and_links_the_cookie_policy(client):
    html = client.get("/en/legal/privacy/").content.decode()

    assert "Terms of Use" in html
    assert f'href="{reverse("public:cookies")}"' in html


# --- Where the data is hosted: on AWS, not on Hetzner --------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize("path", PAGES.values())
@pytest.mark.parametrize(
    "provider",
    [
        "Hetzner",  # the old hosting, in Germany
        "Cloudflare",  # replaced by AWS WAF + ALB + Route 53
        # Azure AI Speech, a voice the assistant no longer has.
        "Microsoft Ireland Operations",
        "Azure",
    ],
)
def test_no_legal_page_names_a_provider_we_no_longer_use(client, path, provider, tokens_spelling):
    """Naming a processor that no longer holds the data is a false disclosure (art. 13.1.e GDPR)."""
    tokens_spelling("Hetzner", "Cloudflare", "Azure")
    assert provider not in without_tokens(client.get(path).content.decode())
    assert provider not in without_tokens(spanish(client, path))


@pytest.mark.django_db
def test_privacy_names_aws_in_its_ireland_region_as_the_hosting_processor(client):
    """Hosting, database, backups, storage and the network edge (DNS, DDoS protection) are AWS's, Ireland region
    ``eu-west-1``, since the ERP serves all of Europe: never the Spain region (``eu-south-2``, Aragón), and never as
    an inactive fallback. «España» stays in the page: it is the company's address, not where the data lives."""
    english = client.get("/en/legal/privacy/").content.decode()
    es = spanish(client, "/en/legal/privacy/")
    [hosting] = list_items_naming(english, "Data hosted in")
    [alojamiento] = list_items_naming(es, "Datos alojados en")

    assert "Amazon Web Services EMEA SARL (Luxembourg) — Ireland region, eu-west-1" in hosting
    assert "Data hosted in data centers in Ireland, within the European Union." in hosting
    assert "backups" in hosting
    assert "DDoS protection" in hosting
    assert "inactive" not in hosting
    assert "Spain" not in hosting
    assert "Amazon Web Services EMEA SARL (Luxemburgo) — región de Irlanda, eu-west-1" in alojamiento
    assert "Datos alojados en centros de datos en Irlanda, dentro de la Unión Europea." in alojamiento
    assert "copias de seguridad" in alojamiento
    assert "protección anti-DDoS" in alojamiento
    assert "España" not in alojamiento
    for html in (english, es):
        assert "eu-south-2" not in html
        assert "Aragón" not in html
