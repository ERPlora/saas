"""ASSISTANT-F25 · What the card of every write of the panel's assistant reads: the panel's screen where the change is
seen, and each datum by the name and in the words that screen uses, never by the code's name nor by a raw code.

``CARDS`` holds the whole card of every write in Spanish, so a new write (or a new datum of one) fails here until
somebody writes down what a person will read on it.
"""

import json
from pathlib import Path

import pytest
from live.assistant.fields import generated_title
from live.assistant.tools import input_schema, risk
from live.operations import get as get_operation

from assistant.tests.conftest import answering, fake_provider, openai_key, provider
from assistant.tests.doors import frames
from base import assistant
from base.tests.test_assistant_rows import LISTED_BY, account, conversation, world
from base.tests.test_assistant_turn import ask, post_turn, signed_in, types
from hubs.models import BusinessType, Hub
from hubs.queries.access_control import host_of
from hubs.tests.conftest import ctx_for, make_user, plans

# Fixtures shared with other test files: pytest finds them by name in this module.
__all__ = [
    "account", "answering", "fake_provider", "make_user", "openai_key", "plans", "provider", "signed_in", "world",
]

pytestmark = pytest.mark.django_db

ROOT = Path(__file__).resolve().parents[2]
#: The words the chat itself has for the data it knows by name (``card.ts``), unless their app titles them.
CHAT_WORDS = {
    language: json.loads((ROOT / f"packages/ui/src/components/Assistant/locales/{language}.json").read_text())[
        "assistant"
    ]["card"]["fields"]
    for language in ("en", "es")
}
#: A row of ``world``, picked as ``LISTED_BY`` says; the card says it by its name.
ROW = object()
SESSION = {
    "id": 42, "device": "windows", "browser": "Chrome", "browser_version": "131", "app_version": None,
    "ip": "203.0.113.7",
}

#: Each write → the screen its card names and, in the order of the card, each datum: what the model sends, what the
#: card calls it (``None``: it goes first and says itself) and what it says. A datum with ``None`` never shows.
CARDS = {
    "accounts.apikey.revoke": ("Cuenta", {"id": (ROW, None, "Zapier")}),
    "accounts.browser_trust.revoke": ("Cuenta", {}),
    "accounts.preferences.update": ("Cuenta", {
        "theme_mode": ("dark", "Apariencia", "Oscuro"),
        "transparency": (True, "Efectos de transparencia", True),
        "language": ("en", "Idioma", "English"),
        "hub_alerts": (False, "Avisos de mis negocios", False),
    }),
    "accounts.profile.update": ("Cuenta", {
        "first_name": ("Lena", "Nombre", "Lena"),
        "last_name": ("García", "Apellidos", "García"),
    }),
    "accounts.session.close": ("Cuenta", {"id": (42, None, "PC con Windows, Chrome 131, 203.0.113.7")}),
    "accounts.session.close_others": ("Cuenta", {}),
    "billing.plan.cancel": ("Tienda", {"hub_id": (ROW, "Negocio", "Bar Lena")}),
    "billing.plan.keep": ("Tienda", {"hub_id": (ROW, None, "Bar Lena")}),
    "billing.vat_check.run": ("Facturación", {
        "vat_number": ("812871812", "NIF-IVA", "812871812"),
        "country": ("de", "País", "Alemania"),
    }),
    "hubs.billing_profile.update": ("Facturación", {
        "hub_id": (ROW, None, "Bar Lena"),
        "billing_name": ("Atocha SL", "Razón social", "Atocha SL"),
        "tax_id": ("B12345674", "NIF", "B12345674"),
        "billing_address": ("Calle Mayor 1", "Dirección", "Calle Mayor 1"),
        "billing_city": ("Madrid", "Ciudad", "Madrid"),
        "billing_postal_code": ("28001", "Código postal", "28001"),
        "billing_country": ("ES", "País", "España"),
        "billing_email": ("a@example.com", "Correo de facturación", "a@example.com"),
        "same_as_business": (False, "Igual que el negocio", False),
    }),
    "hubs.business.change_address": ("Negocios", {
        "id": (ROW, "Negocio", "Bar Lena"),
        "slug": ("bar-lena-2", "Dirección web", host_of("bar-lena-2")),
    }),
    "hubs.business.check": ("Negocios", {"id": (ROW, None, "Bar Lena")}),
    "hubs.business.create": ("Negocios", {
        "name": ("Café Triana", "Nombre", "Café Triana"),
        "country": ("ES", "País", "España"),
        "business_type": ("cafeteria", "Tipo de negocio", "Cafetería"),
        "slug": ("cafe-triana", "Dirección web", host_of("cafe-triana")),
    }),
    "hubs.business.delete": ("Negocios", {"id": (ROW, "Negocio", "Bar Lena"), "confirm_name": ("Bar Lena", None, None)}),
    "hubs.business.restore": ("Negocios", {"id": (ROW, None, "Bar Lena")}),
    "hubs.business.update": ("Negocios", {
        "id": (ROW, None, "Bar Lena"),
        "name": ("Bar Lena 2", "Nombre", "Bar Lena 2"),
        "country": ("PT", "País", "Portugal"),
        "language": ("en", "Idioma", "English"),
        "timezone": ("Atlantic/Canary", "Zona horaria", "Canarias (hora de Europa occidental)"),
    }),
    "hubs.custom_domain.remove": ("Negocios", {"id": (ROW, None, "Bar Lena")}),
    "hubs.custom_domain.request": ("Negocios", {
        "id": (ROW, None, "Bar Lena"),
        "domain": ("www.barlena.es", "Dominio propio", "www.barlena.es"),
    }),
    "hubs.invitation.accept": ("Negocios", {"id": (ROW, None, "Café Luna")}),
    "hubs.invitation.decline": ("Negocios", {"id": (ROW, None, "Café Luna")}),
    "hubs.member.cancel": ("Negocios", {"id": (ROW, None, "marina@example.com")}),
    "hubs.member.change_role": ("Negocios", {
        "id": (ROW, None, "marina@example.com"),
        "role": ("hub_manager", "Rol", "Encargado"),
    }),
    "hubs.member.invite": ("Negocios", {
        "hub_id": (ROW, None, "Bar Lena"),
        "email": ("ana@example.com", "Correo", "ana@example.com"),
        "role": ("hub_employee", "Rol", "Empleado"),
        "message": ("Hola", "Mensaje", "Hola"),
    }),
    "hubs.member.remove": ("Negocios", {"id": (ROW, None, "Tom Ruiz")}),
    "hubs.member.resend": ("Negocios", {"id": (ROW, None, "marina@example.com")}),
    "hubs.ownership.accept": ("Negocios", {"id": (ROW, None, "Café Sol")}),
    "hubs.ownership.cancel": ("Negocios", {"id": (ROW, None, "tom@example.com")}),
    "hubs.ownership.decline": ("Negocios", {"id": (ROW, None, "Café Sol")}),
    "hubs.ownership.transfer": ("Negocios", {
        "hub_id": (ROW, "Negocio", "Bar Lena"),
        "member_id": (ROW, "Ofrecido a", "Tom Ruiz"),
    }),
}  # fmt: skip


def writes() -> dict:
    """Every write of the panel's assistant, on any of its surfaces, by name."""
    return {
        name: op
        for surface in assistant.SURFACES
        for name, op in assistant.role_catalog(assistant.ROLES[0], surface=surface).items()
        if op.kind == "command"
    }


@pytest.fixture
def cafeteria(db):
    return BusinessType.objects.create(code="cafeteria", name_en="Cafeteria", name_es="Cafetería")


def drawn(account, world, write: str, language: str) -> dict:
    """The card of ``write`` with every datum of ``CARDS``, after the model listed the rows it picks."""
    ctx = ctx_for(account, language)
    arguments, listed = {}, [{"role": "tool", "tool_call_id": "s", "content": json.dumps({"rows": [SESSION]})}]
    for datum, (sent, _label, _said) in CARDS[write][1].items():
        if sent is ROW:
            read, data, row, _words = LISTED_BY[write, datum]
            listed += conversation(ctx, read, {key: str(world[value]) for key, value in data.items()})
            sent = str(world[row])
        arguments[datum] = sent
    return assistant.card(get_operation(write), arguments, ctx, listed)


def named(card: dict, language: str) -> list[tuple]:
    """Each datum of ``card`` as the chat writes it (``card.ts``): its name — none for the first of a normal write that
    says itself — and its value."""
    lines = []
    for index, field in enumerate(card["fields"]):
        alone = (
            index == 0
            and card["risk"] == "normal"
            and field["kind"] == "text"
            and not field.get("choice")
            and field["name"] not in {"first_name", "last_name"}
            and not str(field["value"]).isdigit()
        )
        word = field["label"] if field.get("titled") else CHAT_WORDS[language].get(field["name"], field["label"])
        lines.append((field["name"], None if alone else word, field["value"]))
    return lines


def test_every_write_and_every_datum_of_it_says_what_its_card_reads():
    taken = {name: set(input_schema(op).get("properties", {})) for name, op in writes().items()}

    assert {name: set(data) for name, (_screen, data) in CARDS.items()} == taken


@pytest.mark.parametrize("write", sorted(CARDS))
def test_the_card_names_the_screen_and_each_datum_as_the_panel_does(account, world, cafeteria, write):
    screen, data = CARDS[write]

    card = drawn(account, world, write, "es")

    assert card["app_name"] == screen
    assert named(card, "es") == [
        (name, label, said) for name, (_sent, label, said) in data.items() if (label, said) != (None, None)
    ]


@pytest.mark.parametrize("write", sorted(CARDS))
def test_the_english_card_names_no_datum_by_the_codes_name(account, world, cafeteria, write):
    """«Record», «Identifier», «Confirm Name»: a name that is the code's, or that says of no datum which it is."""
    generic = {CHAT_WORDS["en"]["id"], "Identifier", generated_title("id"), generated_title("confirm_name")}

    labels = {label for _name, label, _said in named(drawn(account, world, write, "en"), "en")}

    assert labels & generic == set()


def turned(signed_in, name: str, arguments: dict, said: str = "Do it", **extra) -> list[dict]:
    pending = {"call_id": "c1", "name": name, "arguments": json.dumps(arguments)}
    return frames(post_turn(signed_in, {"messages": [ask(said)], "pending": [pending], **extra}))


def test_a_business_type_that_is_not_of_the_list_goes_back_to_the_model_and_no_card_shows(
    signed_in, account, cafeteria, answering, fake_provider
):
    got = turned(signed_in, "hubs__business__create", {"name": "Café", "country": "ES", "business_type": "Cafetería"})

    assert "confirm" not in types(got)
    [told] = [json.loads(m["content"]) for m in got[-1]["append"] if m["role"] == "tool"]
    assert told["error"]["code"] == "invalid_payload"
    assert list(told["error"]["fields"]) == ["business_type"]


def test_the_business_type_the_card_says_is_the_one_saved(signed_in, account, cafeteria, answering, fake_provider):
    arguments = {"name": "Café Triana", "country": "ES", "business_type": "cafeteria"}
    [card] = [f["card"] for f in turned(signed_in, "hubs__business__create", arguments) if f["type"] == "confirm"]
    said = {field["name"]: field["value"] for field in card["fields"]}

    turned(
        signed_in,
        "hubs__business__create",
        arguments,
        decision={"call_id": "c1", "accepted": True, "typed": card["confirm_word"]},
    )

    assert said["business_type"] == "Cafeteria"
    assert Hub.objects.get(name="Café Triana").business_type == cafeteria


def test_deleting_still_sends_the_name_the_card_leaves_out(signed_in, account, world, answering, fake_provider):
    """The card hides ``confirm_name``; the write still gets it."""
    assert risk(get_operation("hubs.business.delete")) == "high"
    arguments = {"id": str(world["bar"]), "confirm_name": "Bar Lena"}
    turned(
        signed_in,
        "hubs__business__delete",
        arguments,
        decision={"call_id": "c1", "accepted": True, "typed": "CONFIRM"},
    )

    assert Hub.objects.get(pk=world["bar"]).status == Hub.Status.DELETING


def test_what_was_done_names_billing_too(signed_in, account, world, answering, fake_provider):
    """«Done: Change billing details in Billing», under the answer, as its card said."""
    arguments = {"hub_id": str(world["bar"]), "billing_name": "Atocha SL"}
    got = turned(
        signed_in,
        "hubs__billing_profile__update",
        arguments,
        decision={"call_id": "c1", "accepted": True, "typed": ""},
    )

    [done] = [frame for frame in got if frame["type"] == "executed"]
    assert (done["name"], done["app_name"], done["outcome"]) == ("hubs.billing_profile.update", "Billing", "ok")
