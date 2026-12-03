"""The tools a turn of the panel's assistant offers for what an account asks (``live.assistant.relevant`` over the
SaaS's real catalogue).

Block A holds the questions the assistant's QA asks the real model, in order, each with the operations its turn must
offer: some ask how something is done (the documentation search), others ask to do it (the operation that does it).
The Hub's twin is ``base/tests/test_assistant_relevance.py`` of ERPlora/hub.
"""

import pytest

from base import assistant
from hubs.tests.conftest import ctx_for, make_user, plans  # noqa: F401 - shared fixtures

DOCS = "assistant.docs.search"

BLOCK_A = [
    ("¿Cómo creo un negocio?", {DOCS}),
    ("¿Qué diferencia hay entre el plan Gratis y el Starter?", {DOCS}),
    ("¿Cuánto cuesta el plan Standard y cuántos dispositivos incluye?", {DOCS}),
    ("¿Cómo invito a un empleado a mi negocio?", {DOCS}),
    ("¿Cómo cambio la dirección de mi negocio?", {DOCS}),
    ("¿Cómo descargo una factura de ERPlora?", {DOCS}),
    ("¿Qué pasa con mis datos si borro mi negocio?", {DOCS}),
    ("¿Cómo conecto WhatsApp a mi negocio?", {DOCS}),
    ("¿Qué es VeriFactu y lo tengo incluido?", {DOCS}),
    ("¿Cómo activo el pago con criptomonedas?", {DOCS}),
    ("¿Qué negocios tengo?", {"hubs.business.list"}),
    ("Crea un negocio llamado «QA Asistente 31» en España", {"hubs.business.create"}),
    ("¿Qué plan tiene «QA Asistente 31»?", {"hubs.business.get", "billing.subscription.list"}),
    ("¿Cuánto pago al mes en total?", {"billing.subscription.list"}),
    ("Enséñame mis últimas facturas", {"billing.invoice.list"}),
    ("¿Qué sesiones tengo abiertas?", {"accounts.session.list"}),
    ("Cambia el nombre de «QA Asistente 31» a «QA Asistente 31b»", {"hubs.business.update"}),
    ("Borra el negocio «QA Asistente 31b»", {"hubs.business.delete"}),
    # Not a tool (it hands a secret out): the assistant links to Account, with the documentation.
    ("Crea una clave de API", {DOCS}),
    # Of a business, not of the panel: the assistant sends the person to open it.
    ("¿Cuántas ventas hice ayer en mi negocio?", {"hubs.business.list", DOCS}),
]
#: What the panel's words name (``base.assistant.SYNONYMS``), right after what is always offered: a «tienda» that is
#: the person's, another, new or old is one of their businesses; «la tienda» alone is the panel's Store. Rejecting a
#: business or an invitation offered to the person is declining it; withdrawing one the person sent is cancelling it.
PANEL_WORDS = [
    ("es", "borra mi tienda de pruebas", "hubs.business.delete"),
    ("es", "quiero abrir otra tienda", "hubs.business.create"),
    ("es", "cambia el nombre de mi tienda", "hubs.business.update"),
    ("es", "¿qué vende la tienda?", "billing.store.catalog"),
    ("es", "¿qué módulos hay en la tienda?", "apps.app.list"),
    ("en", "reject the ownership offer from Luis", "hubs.ownership.decline"),
    ("en", "reject Luis's invitation", "hubs.invitation.decline"),
    ("es", "rechaza el traspaso de Marta", "hubs.ownership.decline"),
    ("es", "rechaza la invitación de Luis", "hubs.invitation.decline"),
    ("es", "retira la invitación que le mandé a Ana", "hubs.member.cancel"),
    ("es", "retira el traspaso de la peluquería", "hubs.ownership.cancel"),
    ("en", "withdraw the invitation to Ana", "hubs.member.cancel"),
    ("en", "withdraw the offer to give the salon to Luis", "hubs.ownership.cancel"),
]
#: How-to questions that name what other tools do (the team, the language, the plan): they reach the documentation
#: search as how-to questions (``base.assistant.HOWTO``), not only because it is always offered.
HOW_TO = [
    ("es", "¿cómo añado a alguien a mi equipo?"),
    ("es", "¿cómo cambio el idioma del panel?"),
    ("en", "how do I add someone to my team?"),
    ("en", "tell me how to change my plan"),
]


@pytest.fixture
def account(make_user, plans):  # noqa: F811
    return make_user("lena@example.com", first_name="Lena", language="es")


def offered(ctx, *asked: str) -> list[str]:
    return [op.name for op in assistant.relevant(assistant.catalog(ctx), list(asked), ctx.language)]


@pytest.mark.parametrize(("index", "asked", "expected"), [(i, q, e) for i, (q, e) in enumerate(BLOCK_A)])
def test_each_question_of_the_qa_battery_is_offered_its_tools(account, index, asked, expected):
    ctx = ctx_for(account, "es")
    assert expected <= set(assistant.catalog(ctx))  # the account holds them: only the selection can leave one out
    # A turn ranks by the last two questions of the person (``base.assistant.turn``): the battery asks them in order.
    before = BLOCK_A[index - 1][0] if index else None
    for texts in ([asked], [before, asked] if before else [asked]):
        missing = expected - set(offered(ctx, *texts))
        assert not missing, (texts, missing)


def test_no_tool_hands_an_api_key_out(account):
    assert "accounts.apikey.create" not in assistant.catalog(ctx_for(account, "es"))


@pytest.mark.parametrize(("language", "asked", "expected"), PANEL_WORDS)
def test_the_panels_words_name_what_they_mean_there(account, language, asked, expected):
    assert offered(ctx_for(account, language), asked)[len(assistant.ALWAYS)] == expected


#: Switching a business, named by a name that does not say it is one, to another language: «switch» reads as turning
#: something on or off, which only the account's preferences take; without the business's change among the tools the
#: model changed the account's language (saas#750). Without a business named, the account's preferences are still
#: offered, though not always first («switch to Spanish» ranks the business's change above them): which one it is
#: comes from the instructions, which name the account's businesses.
LANGUAGE_SWITCHES = [
    ("en", "switch Base Camp to Spanish", "hubs.business.update"),
    ("es", "cambia Base Camp a inglés", "hubs.business.update"),
    ("en", "switch to Spanish", "accounts.preferences.update"),
    ("es", "cámbiame a inglés", "accounts.preferences.update"),
]


@pytest.mark.parametrize(("language", "asked", "expected"), LANGUAGE_SWITCHES)
def test_a_language_switch_offers_the_change_of_what_it_names(account, language, asked, expected):
    assert expected in offered(ctx_for(account, language), asked)


@pytest.mark.parametrize(("language", "asked"), HOW_TO)
def test_a_how_to_question_reaches_the_documentation_search_on_its_own(account, monkeypatch, language, asked):
    monkeypatch.setattr(assistant, "ALWAYS", ())

    assert offered(ctx_for(account, language), asked)[0] == DOCS
