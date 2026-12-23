"""ASSISTANT-F25 · HUBS-F29 · What the panel's assistant needs so as not to answer «there is none» or «that is not mine»
about the account without reading its data: the tool of what is asked is offered or found by a search, and the
instructions send the model to look for it.

Asked «¿quién tiene llave de QA Base?», the real model answered that it had no data on pending invitations, with one
pending: the tool was not in the turn and a search for «miembros del negocio» did not find it either.
"""

import json

import pytest
from django.contrib.auth import get_user_model
from live import assistant as shared
from live.operations import get

from base import assistant, assistant_instructions
from hubs.tests.conftest import ctx_for

pytestmark = pytest.mark.django_db

SEARCH = "base.assistant.find_tools"
MEMBERS = "hubs.member.list"
#: How near the top a search in plain words must leave the tool it is for.
NEAR = 3

#: What people said and the assistant answered without reading, the tool that reads it and the plain words a search for
#: it takes. A change to a person's invitation needs the business's people first: they are its records.
ANSWERED_UNREAD = [
    ("es", "pásame lo que os he pagado este año, que me lo pide la gestora", "billing.invoice.list", "ver mis facturas"),
    ("es", "un amigo me ha dicho que con HOSTELEROS50 sale más barato, ¿es verdad?", "billing.promo.check", "código de descuento HOSTELEROS50"),
    ("es", "mi socio dice que me mandó acceso a su bar, ¿lo tengo por ahí esperando?", "hubs.invitation.list_mine", "invitaciones pendientes"),
    ("es", "¿puedo poner mi propio .com a la web de QA Base?", "hubs.custom_domain.get", "dominio propio"),
    ("es", "¿qué opciones de pago tenéis y qué trae cada una?", "hubs.plan.list", "planes y lo que incluyen"),
    ("en", "give me the full rundown on QA Base", "hubs.business.get", "business details"),
    ("es", "antes de liarme a abrir la Churrería La Ribera, ¿cómo quedaría su web en erplora?", "hubs.address.propose", "dirección web de un negocio nuevo"),
    ("es", "¿qué opciones hay dentro de restauración para elegir el tipo de mi local?", "hubs.business_type.list", "tipos de negocio"),
    ("es", "¿en qué ramos de actividad os movéis?", "hubs.sector.list", "sectores de negocio"),
    ("en", "which trades is ERPlora built for, just food places?", "hubs.sector.list", "business sectors"),
    ("en", "my developer needs the token we use to sync the online shop with you, have I set any up?", "accounts.apikey.list", "API keys"),
    ("en", "we've rebranded, QA Base is now called The Crossing Tavern", "hubs.business.update", "rename business"),
    ("es", "tengo una frutería, ¿qué cosas me podéis meter para vender por internet?", "apps.app.list", "apps del catálogo"),
    ("es", "¿quién tiene llave de QA Base ahora mismo, contando a los que aún no han dicho que sí?", MEMBERS, "personas con acceso al negocio"),
    ("en", "who's got a key to QA Base right now, including anyone who hasn't said yes yet?", MEMBERS, "members of a business"),
    ("en", "Tom deleted the email with his access by mistake, get him a fresh one", MEMBERS, "people with access to a business"),
    ("en", "Tom's backed out of the job, scrap the access I offered him", MEMBERS, "pending invitations of a business"),
    ("es", "a Marina mejor dale permisos de administradora", MEMBERS, "miembros del negocio"),
    ("en", "what are you charging me for QA Base every month?", "billing.subscription.list", "what my businesses pay"),
    ("en", "If I upgrade the restaurant to a paid plan, do I get more messages with you here?", "base.assistant.usage", "my messages with the assistant"),
    ("en", "How many more questions can I ask you this month before you cut me off?", "base.assistant.usage", "messages left with the assistant"),
]

#: Of those, what names the tool by no word of its own: only the search reaches it.
ONLY_SEARCHED = {
    "give me the full rundown on QA Base",
    "we've rebranded, QA Base is now called The Crossing Tavern",
    "¿quién tiene llave de QA Base ahora mismo, contando a los que aún no han dicho que sí?",
    "who's got a key to QA Base right now, including anyone who hasn't said yes yet?",
}

#: Every thing the panel's tools are of, as a search names it. A new one is named here, in both languages, so that the
#: search knows it by its name.
THINGS = {
    "accounts.apikey": ("API keys", "claves de API"),
    "accounts.browser_trust": ("trusted browsers", "navegadores de confianza"),
    "accounts.preferences": ("account preferences", "preferencias de la cuenta"),
    "accounts.profile": ("my profile", "mi perfil"),
    "accounts.session": ("open sessions", "sesiones abiertas"),
    "apps.app": ("apps in the catalogue", "apps del catálogo"),
    "base.assistant": ("my messages with the assistant", "mis mensajes con el asistente"),
    "billing.invoice": ("invoices", "facturas"),
    "billing.order": ("my orders", "mis pedidos"),
    "billing.payment_method": ("payment method", "método de pago"),
    "billing.plan": ("cancel the plan", "cancelar el plan"),
    "billing.product": ("tablet dock", "dock de la tablet"),
    "billing.promo": ("promo code", "código promocional"),
    "billing.store": ("store", "tienda"),
    "billing.subscription": ("subscriptions", "suscripciones"),
    "billing.tax": ("tax", "impuestos"),
    "billing.vat_check": ("check a VAT number", "comprobar el NIF-IVA"),
    "hubs.address": ("web address of a new business", "dirección web de un negocio nuevo"),
    "hubs.billing_profile": ("billing details", "datos fiscales"),
    "hubs.business": ("business details", "detalles del negocio"),
    "hubs.business_type": ("types of business", "tipos de negocio"),
    "hubs.custom_domain": ("custom domain", "dominio propio"),
    "hubs.data_copy": ("copies of the data of a business", "copias de los datos del negocio"),
    "hubs.invitation": ("invitations", "invitaciones"),
    "hubs.member": ("members of a business", "miembros del negocio"),
    "hubs.ownership": ("ownership transfer", "traspaso de la propiedad"),
    "hubs.plan": ("plans on sale", "planes en venta"),
    "hubs.sector": ("sectors", "sectores"),
    "hubs.usage": ("usage of a business", "uso del negocio"),
}
#: The documentation search is offered in every turn (``base.assistant.ALWAYS``): no search looks for it.
OFFERED_ALWAYS = {"assistant.docs"}


@pytest.fixture
def account():
    return get_user_model().objects.create_user(email="lena@example.com", password=None, first_name="Lena")


def thing(name: str) -> str:
    return name.rpartition(".")[0]


def found(query: str, language: str) -> list[str]:
    return [op.name for op in assistant.found(assistant.role_catalog("account"), query, language)]


def offered_after(context, said: str, query: str) -> list[str]:
    """The tools of the round after the model, asked ``said``, searches for ``query``, as a turn makes it."""
    search = {"call_id": "s1", "name": shared.tool_name(SEARCH), "arguments": json.dumps({"query": query})}
    function = {"name": search["name"], "arguments": search["arguments"]}
    asked = {"role": "assistant", "content": "", "tool_calls": [{"id": "s1", "type": "function", "function": function}]}
    op = get("base.assistant.turn")
    plan = op(context, op.input(messages=[{"role": "user", "content": said}, asked], pending=[search]))
    return [tool["name"] for tool in plan.model_dump(mode="json")["tools"]]


@pytest.mark.parametrize(("language", "said", "tool", "query"), ANSWERED_UNREAD)
def test_what_was_answered_unread_is_found_and_offered_by_searching_for_it(account, language, said, tool, query):
    assert tool in found(query, language)[:NEAR]
    assert shared.tool_name(tool) in offered_after(ctx_for(account, language), said, query)


@pytest.mark.parametrize(
    ("language", "said", "tool"), [row[:3] for row in ANSWERED_UNREAD if row[1] not in ONLY_SEARCHED]
)
def test_what_names_its_tool_is_offered_it_at_once(language, said, tool):
    offered = [op.name for op in assistant.relevant(assistant.role_catalog("account"), [said], language)]

    assert tool in offered


def test_every_thing_of_the_panel_is_named_for_the_search():
    assert {thing(name) for name in assistant.role_catalog("account")} - OFFERED_ALWAYS == set(THINGS)


@pytest.mark.parametrize("language", ["en", "es"])
@pytest.mark.parametrize("named", sorted(THINGS))
def test_a_search_for_a_thing_by_its_name_finds_a_tool_of_it(named, language):
    query = THINGS[named][language == "es"]
    nearest = found(query, language)[:NEAR]

    assert named in {thing(name) for name in nearest}, (query, nearest)


@pytest.mark.parametrize(
    ("language", "query"),
    [
        ("es", "miembros del negocio"),
        ("es", "personas con acceso al negocio"),
        ("es", "quién tiene acceso a un negocio"),
        ("en", "who has access to the business"),
        ("en", "people with access to a business"),
    ],
)
def test_a_search_for_who_is_in_a_business_finds_its_people_first(language, query):
    assert found(query, language)[0] == MEMBERS


@pytest.mark.parametrize(
    ("language", "query", "tool"),
    [
        ("en", "pending invitations of a business", MEMBERS),
        ("en", "full business details", "hubs.business.get"),
        ("es", "detalles del negocio", "hubs.business.get"),
    ],
)
def test_a_search_for_what_is_of_one_business_finds_it_near_the_top(language, query, tool):
    assert tool in found(query, language)[:NEAR]


@pytest.mark.parametrize("name", ["cancel", "change_role", "remove", "resend"])
def test_what_is_done_to_a_person_of_a_business_says_where_its_id_is(name):
    """It takes the person's id, which only the business's people give: without it, the model asked for an email."""
    assert shared.tool_name(MEMBERS) in shared.description(get(f"hubs.member.{name}"))


def test_the_list_of_businesses_says_where_the_rest_of_one_is():
    """Its rows were taken for all there is to know of a business, and a person's name for one of its names."""
    said = shared.description(get("hubs.business.list"))

    assert shared.tool_name("hubs.business.get") in said
    assert shared.tool_name(MEMBERS) in said
    assert "person" in get("hubs.business.list").input.model_json_schema()["properties"]["search"]["description"]


def test_a_search_by_the_name_of_a_tool_finds_it_first():
    """A description that names the tool of something sends the model to search for it by that name."""
    for name in (MEMBERS, "hubs.business.get"):
        assert found(shared.tool_name(name), "es")[0] == name


def test_the_documentation_is_not_where_the_panels_own_lists_are():
    said = shared.description(get("assistant.docs.search"))

    assert "sectors" in said.partition("Not for")[2]


def test_the_examples_of_the_search_look_for_who_is_in_a_business_and_invite_nobody():
    """The model copied an example as its query: asked who had access, it searched how to invite someone."""
    said = shared.description(get(SEARCH))

    assert "access to a business" in said
    assert "invite" not in said


def test_the_invitations_of_the_account_say_where_those_it_sent_are():
    assert shared.tool_name(MEMBERS) in shared.description(get("hubs.invitation.list_mine"))


def test_a_business_not_among_the_subscriptions_is_said_to_cost_nothing():
    assert "not listed" in shared.description(get("billing.subscription.list"))


@pytest.mark.parametrize("sells", [True, False])
class TestTheInstructions:
    def rule(self, sells: bool, words: str) -> str:
        text = assistant_instructions.instructions(language="en", account=assistant.Account("Lena"), screens={}, sells=sells)
        return next(rule for rule in " ".join(text.split()).split(" - ") if words in rule)

    def test_neither_that_there_is_none_nor_that_it_is_not_its_own_is_said_before_searching(self, sells):
        rule = self.rule(sells, shared.tool_name(SEARCH))
        before_searching, _, _ = rule.partition("before you search for it")

        assert "there is none" in before_searching
        assert "not yours" in before_searching
        assert "cannot be done" in before_searching

    def test_what_the_account_has_is_answered_with_the_tool_that_reads_it(self, sells):
        assert "the list of businesses" in self.rule(sells, "Read before you answer")

    def test_the_people_of_a_business_are_the_panels(self, sells):
        rule = self.rule(sells, "inside a business")

        assert "people" in rule.partition("inside a business")[0]
        assert "people" not in rule.partition("inside a business")[2]
