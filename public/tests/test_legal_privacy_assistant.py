"""What the privacy policy says of the AI assistant and of the agent: who receives its web searches, where their models
take the queries, what the models receive and when each one is used.
"""

import re
from datetime import date
from urllib.parse import urlsplit

import pytest
from django.conf import settings

from accounts.models import PRIVACY_VERSION
from public.tests.legal_pages import list_items_naming, paragraphs_of, section, spanish


#: How section 6 would point at transfers it has just stopped naming.
POINTING_AT_NOTHING = {"en": "These transfers", "es": "Estas transferencias"}

#: What only a provider of a transcription or of search fingerprints, which ERPlora no longer uses, would be named by.
GONE_SERVICES = {
    "en": ("OpenAI", "transcription provider", "search fingerprints", "embeddings"),
    "es": ("OpenAI", "proveedor de transcripción", "huellas de búsqueda", "embeddings"),
}


def privacy(client, language: str) -> str:
    return spanish(client, "/en/legal/privacy/") if language == "es" else client.get("/en/legal/privacy/").content.decode()


#: What the policy would only say of a dictation or of an answer read aloud, which the assistant does not have.
OWN_VOICE = {
    "en": ("dictat", "speech recognition", "aloud", "microphone", "audio"),
    "es": ("dictado", "dicta al", "reconocimiento de voz", "voz alta", "micrófono", "audio"),
}


@pytest.mark.django_db
@pytest.mark.parametrize("language", ["en", "es"])
def test_privacy_says_nothing_of_a_dictation_or_of_reading_aloud(client, language):
    """The assistant only receives text: to speak, the keyboard of the device writes in the box as in any field, so
    the policy has no processing of a voice to tell."""
    html = privacy(client, language).lower()

    assert [words for words in OWN_VOICE[language] if words in html] == []


@pytest.mark.django_db
@pytest.mark.parametrize("language", ["en", "es"])
def test_privacy_names_no_provider_of_transcription_or_search_fingerprints(client, language):
    """Art. 13.1.e GDPR: nothing is transcribed and nothing computes search fingerprints, so no processor is named for
    either."""
    html = " ".join(privacy(client, language).split())

    assert [gone for gone in GONE_SERVICES[language] if gone in html] == []


@pytest.mark.django_db
@pytest.mark.parametrize("language", ["en", "es"])
def test_privacy_section_on_transfers_names_what_is_transferred(client, language):
    """No paragraph of section 6 points at «these transfers» without saying which: only what section 6 names itself is
    transferred."""
    paragraphs = paragraphs_of(section(privacy(client, language), 6))

    assert paragraphs
    assert [text for text in paragraphs if text.startswith(POINTING_AT_NOTHING[language])] == []


def transfer_paragraphs(client, language: str) -> list[str]:
    return [" ".join(text.split()) for text in re.findall(r"<p>(.*?)</p>", privacy(client, language), re.DOTALL)]


# Section 6 names no provider of models, since they change: it says what is true of all of them, with the safeguard that
# the policy already gave for the ones it named.
MODEL_TRANSFER = {
    "en": (
        "Some of the providers of the language models that the assistant and the agent use",
        "outside the EEA, also in the United States",
        "so they are transferred outside the EEA under the Standard Contractual Clauses that their data processing agreements incorporate",
    ),
    "es": (
        "Algunos de los proveedores de los modelos de lenguaje que usan el asistente y el agente",
        "fuera del EEE, también en Estados Unidos",
        "así que se transfieren fuera del EEE amparados en las Cláusulas Contractuales Tipo que incorporan sus acuerdos de tratamiento de datos",
    ),
}


@pytest.mark.django_db
@pytest.mark.parametrize("language", ["en", "es"])
def test_privacy_says_where_the_models_take_the_queries_and_under_what(client, language):
    """Art. 13.1.f GDPR: a transfer outside the EEA and its safeguard are stated; no other framework is claimed."""
    claims = MODEL_TRANSFER[language]
    [transfer] = [text for text in transfer_paragraphs(client, language) if claims[0] in text]

    assert [claim for claim in claims if claim not in transfer] == []
    assert "Privacy Framework" not in privacy(client, language)


@pytest.mark.django_db
@pytest.mark.parametrize("language", ["en", "es"])
def test_privacy_transfers_nothing_that_no_longer_exists_and_keeps_the_models_of_alibaba_in_the_eu(client, language):
    paragraphs = transfer_paragraphs(client, language)
    served = {
        "en": "Models such as Qwen, DeepSeek or GLM are served from Alibaba Cloud Model Studio's Germany (Frankfurt) region",
        "es": "Los modelos como Qwen, DeepSeek o GLM se sirven desde la región Alemania (Fráncfort) de Alibaba Cloud Model Studio",
    }

    assert [text for text in paragraphs if served[language] in text]
    assert [text for text in paragraphs for gone in (*GONE_SERVICES[language], "voice", "voz") if gone in text] == []


# --- The assistant's web search: Brave Search ------------------------------------------------------------------------
#
# Brave leaves the queries out of its data processing addendum and keeps them up to 90 days (its privacy notice
# of 2026-11-03), so it is named as what it is: its own recipient, not one of the art. 28 processors of section 5, and
# not under the Standard Contractual Clauses of section 6. Nothing may promise that a query never carries personal data:
# that is a rule given to the model (``assistant.server_tools._SEARCH_QUERY_RULE``), no guarantee.

WEB_SEARCH_PROVIDER = "Brave Software, Inc."

WEB_SEARCH_RECIPIENT = {
    "en": (
        "Brave Search API",
        "United States",
        "NOT one of the processors above",
        "leaves the search queries out",
        "the text of the query",
        "nothing that says who asks",
        "for up to 90 days",
    ),
    "es": (
        "Brave Search API",
        "Estados Unidos",
        "NO es uno de los encargados anteriores",
        "deja fuera las consultas de búsqueda",
        "el texto de la consulta",
        "nada que diga quién pregunta",
        "hasta 90 días",
    ),
}

WEB_SEARCH_TRANSFER = {
    "en": ("transferred outside the EEA", ("United States", "do not cover them")),
    "es": ("se transfieren fuera del EEE", ("Estados Unidos", "no las cubren")),
}

WEB_SEARCH_RULE = {
    "en": ("Web search:", "not a guarantee", "An automation never searches"),
    "es": ("Búsqueda en la web:", "no una garantía", "Una automatización nunca busca"),
}

#: What only a guarantee could say of a query the model writes.
WEB_SEARCH_PROMISES = {
    "en": ("never carries", "never contains", "never includes", "no personal data reaches", "no personal data is sent"),
    "es": ("nunca lleva", "nunca contiene", "nunca incluye", "ningún dato personal llega", "no se envía ningún dato personal"),
}

#: Words that read as a provider of speech, which the assistant has never had.
AMBIGUOUS_SEARCH_SERVICES = {"en": "voice and search services", "es": "servicios de voz y de búsqueda"}


@pytest.mark.django_db
@pytest.mark.parametrize("language", ["en", "es"])
def test_privacy_names_brave_with_what_it_receives_and_keeps(client, language):
    """Art. 13.1.e GDPR: whoever receives the queries is named, with what it receives and how long it keeps it."""
    [search] = list_items_naming(privacy(client, language), WEB_SEARCH_PROVIDER)
    search = " ".join(search.split())

    assert [claim for claim in WEB_SEARCH_RECIPIENT[language] if claim not in search] == []


@pytest.mark.django_db
@pytest.mark.parametrize("language", ["en", "es"])
def test_privacy_does_not_count_brave_among_the_art_28_processors(client, language):
    """Its addendum leaves the queries out: under «with whom we have signed Art. 28 GDPR agreements» it would be false."""
    recipients = section(privacy(client, language), 5)
    before, processors = re.search(r"(.*?)<ul>(.*?)</ul>", recipients, re.S).groups()

    assert "28" in before
    assert "Amazon Web Services" in processors
    assert "Brave" not in processors
    assert WEB_SEARCH_PROVIDER in recipients


@pytest.mark.django_db
@pytest.mark.parametrize("language", ["en", "es"])
def test_privacy_does_not_put_the_web_search_under_the_standard_contractual_clauses(client, language):
    """Section 6: the clauses are in the addendum that leaves the queries out, so they cannot cover them."""
    outside, says = WEB_SEARCH_TRANSFER[language]
    paragraphs = paragraphs_of(section(privacy(client, language), 6))
    [transfers] = [text for text in paragraphs if outside in text]
    [web_search] = [text for text in paragraphs if WEB_SEARCH_PROVIDER in text]

    assert "Brave" not in transfers
    assert [claim for claim in says if claim not in web_search] == []


@pytest.mark.django_db
@pytest.mark.parametrize("language", ["en", "es"])
def test_privacy_does_not_promise_a_query_never_carries_personal_data(client, language):
    """The rule is told to a model: a policy that promised its result would be false the day it failed."""
    html = privacy(client, language)
    marker, *claims = WEB_SEARCH_RULE[language]
    [rule] = list_items_naming(html, marker)
    rule = " ".join(rule.split())

    assert [claim for claim in claims if claim not in rule] == []
    assert [promise for promise in WEB_SEARCH_PROMISES[language] if promise in " ".join(html.split())] == []


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("language", "scoped"),
    [
        ("en", "None of the processors above uses the data to train their models"),
        ("es", "Ninguno de los encargados anteriores utiliza los datos para entrenar sus modelos"),
    ],
)
def test_privacy_rests_its_no_training_promise_on_the_terms_only_for_the_processors(client, language, scoped):
    """Brave's terms do not say it: its API page does, and the policy says so of Brave in those words (section 5)."""
    assert scoped in " ".join(privacy(client, language).split())


@pytest.mark.django_db
@pytest.mark.parametrize("language", ["en", "es"])
def test_privacy_tells_the_search_fingerprints_from_the_web_search(client, language):
    """«Search services» alone could be read as the web search: what no longer exists is not named at all."""
    assert AMBIGUOUS_SEARCH_SERVICES[language] not in " ".join(privacy(client, language).split())


def test_the_search_the_assistant_calls_is_the_one_the_policy_names():
    """Another provider of the web search is another recipient: this falls before the policy can go stale."""
    assert urlsplit(settings.ASSISTANT_SEARCH_URL).hostname.endswith(".brave.com")


@pytest.mark.django_db
def test_the_privacy_date_moved_with_the_last_change(client):
    """The version an account accepts is the date of the page (``accounts/tests/test_terms.py`` keeps them equal):
    an assistant with no dictation and no reading aloud is a new text, so both move, and every account accepts it at
    its next sign-in."""
    assert PRIVACY_VERSION > date(2026, 12, 7)
    assert "December 7, 2026" not in privacy(client, "en")
    assert "7 de diciembre de 2026" not in privacy(client, "es")


# What decides that the assistant is used: the Hub has no switch for it and asks for no consent. Anyone with
# ``base.view_home`` sees its button (hub ``base/frontend/components/TopbarChrome.vue``), it is used when someone sends
# it a message, and the plan's monthly messages (``Plan.assistant_messages_per_month``, 0 = none;
# ``assistant/queries/usage.py`` ``monthly_limit``) bound the questions that reach the model. The account's panel on
# erplora.com has an assistant of its own, with the same chat.
ASSISTANT_CONDITION = {
    "en": {
        "promises": ("explicit consent in the Hub", "does not enable it", "the customer enables"),
        "condition": (
            "it is used only when someone sends a message to the assistant of your hub or of your account's panel on erplora.com",
            "A plan without assistant messages sends no question to the model",
        ),
        "basis": "Used ONLY when someone uses the assistant of your hub or of your account's panel on erplora.com, or when the agent works for your business, also in the steps an automation hands it, to provide the contracted service (Art. 6.1.b GDPR)",
    },
    "es": {
        "promises": ("consentimiento explícito en el Hub", "no lo activa", "el cliente activa"),
        "condition": (
            "solo se usa cuando alguien envía un mensaje al asistente de tu hub o al del panel de tu cuenta en erplora.com",
            "Un plan sin mensajes del asistente no envía ninguna pregunta al modelo",
        ),
        "basis": "Usados ÚNICAMENTE cuando alguien usa el asistente de tu hub o el del panel de tu cuenta en erplora.com, o cuando el agente trabaja para tu negocio, también en los pasos que le encarga una automatización, para prestar el servicio contratado (Art. 6.1.b RGPD)",
    },
}


@pytest.mark.django_db
@pytest.mark.parametrize("language", ["en", "es"])
def test_privacy_promises_no_switch_nor_consent_the_hub_lacks_and_says_when_the_assistant_is_used(client, language):
    """Art. 13 GDPR: the policy describes the processing as it is; a consent the Hub never asks for and a switch it
    does not have are false statements, however reassuring."""
    expected = ASSISTANT_CONDITION[language]
    html = " ".join(privacy(client, language).split())
    [model] = list_items_naming(html, {"en": "Language model providers:", "es": "Proveedores de modelos de lenguaje:"}[language])

    assert [promise for promise in expected["promises"] if promise in html] == []
    assert [condition for condition in expected["condition"] if condition not in html] == []
    assert expected["basis"] in model


# The agent works with nobody in front (public/agent_copy.py): what a customer writes to the business on WhatsApp reaches
# the provider without anybody of the business sending a message.
AGENT_PROCESSING = {
    "en": (
        "When the agent works for your business",
        "the messages your customers send you on WhatsApp",
        "your menu, your free slots and that customer's appointments, bookings and orders",
        "to those providers",
        "on behalf of your business, which is the controller of that data",
        "you can switch it off whenever you want",
    ),
    "es": (
        "Cuando el agente trabaja para tu negocio",
        "los mensajes que tus clientes te escriben por WhatsApp",
        "tu carta, tus huecos libres y las citas, reservas y pedidos de ese cliente",
        "a esos proveedores",
        "por cuenta de tu negocio, que es el responsable de esos datos",
        "puedes apagarlo cuando quieras",
    ),
}
#: Until somebody writes to the assistant nothing leaves: true only while the agent does not work.
NOTHING_SENT = {
    "en": "until then nothing is sent to any of these providers, unless the agent works for your business",
    "es": "hasta entonces no se envía nada a ninguno de estos proveedores, salvo que el agente trabaje para tu negocio",
}


@pytest.mark.django_db
@pytest.mark.parametrize("language", ["en", "es"])
def test_privacy_says_what_the_agent_sends_for_whom_and_that_it_can_be_switched_off(client, language):
    """Art. 13.1.e GDPR: section 5 tells the messages of the business's customers, not only the assistant's."""
    recipients = " ".join(section(privacy(client, language), 5).split()).replace("&#x27;", "'")
    [agent] = list_items_naming(recipients, AGENT_PROCESSING[language][0])

    assert [claim for claim in AGENT_PROCESSING[language] if claim not in agent] == []
    assert NOTHING_SENT[language] in recipients


@pytest.mark.django_db
def test_the_privacy_date_moved_with_the_agent(client):
    assert PRIVACY_VERSION > date(2026, 12, 20)
    assert "December 20, 2026" not in privacy(client, "en")
    assert "20 de diciembre de 2026" not in privacy(client, "es")


# What a call to a model carries (``assistant.turn.prepare``; the Hub's ``base/assistant/prompt.py`` and
# ``apps/agent/instructions.py``): the conversation with its files, the instructions with what they say of the business,
# what the open screen says of itself and what the tools the model asked for gave back.
MODELS_RECEIVE = {
    "en": (
        "The models have no access to your database nor to the data stored in your business",
        "called through a gateway of our own",
        "receive nothing more than what is part of each conversation",
        "what the person or the customer writes and the files they attach",
        "the instructions of the task, with the basic data and settings of your business",
        "what the open screen shows",
        "the specific data needed to answer that request",
    ),
    "es": (
        "Los modelos no tienen acceso a tu base de datos ni a los datos almacenados de tu negocio",
        "a través de una pasarela propia",
        "no reciben nada más que lo que forma parte de cada conversación",
        "lo que escribe la persona o el cliente y los archivos que adjunta",
        "las instrucciones de la tarea, con los datos básicos y los ajustes de tu negocio",
        "lo que enseña la pantalla abierta",
        "los datos concretos que hacen falta para contestar esa petición",
    ),
}
#: False as they stand: the specific data of an answer come out of what is stored.
TOO_MUCH = {"en": ("no stored data is sent",), "es": ("no se envía ningún dato almacenado",)}


@pytest.mark.django_db
@pytest.mark.parametrize("language", ["en", "es"])
def test_privacy_says_exactly_what_the_models_receive_and_what_they_do_not(client, language):
    recipients = " ".join(section(privacy(client, language), 5).split())
    [received] = list_items_naming(recipients, MODELS_RECEIVE[language][0])

    assert [claim for claim in MODELS_RECEIVE[language] if claim not in received] == []
    assert [claim for claim in TOO_MUCH[language] if claim in recipients] == []
