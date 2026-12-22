"""ASSISTANT-F25 · A write that acts on a record by its id comes with the read that gives that id: offered alone, the
model called the read without its schema, failed («hub_id: Field required») and answered in text without the card.

Asked «Tom no encuentra por ningún lado el correo para unirse a QA Base, ¿se lo repites?», a turn offered
``hubs.member.resend`` but not ``hubs.member.list``, where Tom's id is. Asked «I'm not giving QA Estudio to Pablo after
all; call off the offer», it offered ``hubs.ownership.cancel`` but not ``hubs.business.get``, where the offer is: the
model read only the people of the business and said no offer was open.
"""

import pytest
from live.assistant import asks_of

from base import assistant
from base.assistant_offer import id_sources

pytestmark = pytest.mark.django_db

SURFACES = ("web", "app")


def offered(surface: str, said: str, language: str) -> list[str]:
    return [op.name for op in assistant.relevant(assistant.role_catalog("account", surface=surface), [said], language)]


def missing_lists(surface: str, names: list[str]) -> list[tuple[str, str]]:
    """The writes by id among ``names`` whose list is in the catalogue and not among ``names``."""
    tools = assistant.role_catalog("account", surface=surface)
    return [
        (name, source)
        for name in names
        if name in tools
        for source in id_sources(tools, tools[name])
        if source not in names
    ]


def test_sending_an_invitation_again_comes_with_the_people_of_the_business():
    said = "Tom no encuentra por ningún lado el correo para unirse a QA Base, ¿se lo repites?"
    names = offered("app", said, "es")

    assert names.index("hubs.member.list") == names.index("hubs.member.resend") + 1


@pytest.mark.parametrize("surface", SURFACES)
def test_withdrawing_an_ownership_offer_comes_with_the_business_where_the_offer_is(surface):
    said = "I'm not giving QA Estudio to Pablo after all; call off the offer"
    names = offered(surface, said, "en")

    assert names.index("hubs.business.get") == names.index("hubs.ownership.cancel") + 1


@pytest.mark.parametrize(
    ("write", "source"),
    [
        ("hubs.member.resend", "hubs.member.list"),
        ("hubs.member.cancel", "hubs.member.list"),
        ("hubs.invitation.accept", "hubs.invitation.list_mine"),
        ("accounts.session.close", "accounts.session.list"),
        ("hubs.ownership.cancel", "hubs.business.get"),
        ("hubs.ownership.accept", "hubs.business.list"),
        ("hubs.ownership.decline", "hubs.business.list"),
        ("hubs.custom_domain.remove", "hubs.business.list"),
        ("hubs.custom_domain.request", "hubs.business.list"),
        ("hubs.business.create", "hubs.business_type.list"),
    ],
)
def test_the_source_of_an_id_is_the_read_that_gives_it(write, source):
    tools = assistant.role_catalog("account")

    assert id_sources(tools, tools[write]) == [source]


def test_a_read_or_a_write_without_an_id_brings_nothing():
    tools = assistant.role_catalog("account")

    assert id_sources(tools, tools["hubs.member.list"]) == []
    assert id_sources(tools, tools["billing.invoice.get"]) == []
    assert id_sources(tools, tools["hubs.member.invite"]) == []


@pytest.mark.parametrize("surface", SURFACES)
def test_every_write_by_id_has_a_read_that_gives_its_id(surface):
    """A write whose id is not in a list of its own records says in its description which read gives it."""
    tools = assistant.role_catalog("account", surface=surface)
    writes = [name for name, op in tools.items() if op.kind == "command" and "id" in op.input.model_fields]

    assert writes
    assert [name for name in writes if not id_sources(tools, tools[name])] == []


@pytest.mark.parametrize("surface", SURFACES)
@pytest.mark.parametrize("language", ["en", "es"])
def test_no_ask_is_offered_a_write_by_id_without_where_its_id_is(surface, language):
    """Every phrase people use to ask for any tool: what a turn offers for it never leaves a write by id alone, and the
    search stays last within the turn's tools."""
    tools = assistant.role_catalog("account", surface=surface)
    alone = {}
    for op in tools.values():
        for said in asks_of(op).get(language, ()):
            names = offered(surface, said, language)
            assert names[-1] == assistant.FIND_TOOLS and len(names) <= assistant.MAX_TOOLS
            assert len(set(names)) == len(names), said
            if missing := missing_lists(surface, names):
                alone[said] = missing
    assert alone == {}
