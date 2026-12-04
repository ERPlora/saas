"""ASSISTANT-F25 · The card of a write over a row of the panel (a person of a business, an invitation, an API key, an
ownership offer) names that row as the read the model listed it with said it, never by its id: «Cancel invitation in
Businesses: marina@example.com». With two invitations pending, a card that only said «Cancel invitation» did not say
whose it was (saas#785)."""

import json

import pytest
from live.assistant.fields import is_uuid, resolved
from live.assistant.tools import input_schema
from live.operations import get as get_operation

from accounts.models import ApiKey
from assistant.tests.conftest import answering, fake_provider, openai_key, provider
from assistant.tests.doors import frames
from base import assistant
from base.assistant_rows import words_of
from base.tests.test_assistant_turn import account, ask, post_turn, signed_in, types
from hubs.models import HubMember, HubOwnershipTransfer
from hubs.schemas.ownership import OwnershipTransferIn
from hubs.services import ownership
from hubs.tests.conftest import add_member, create_business, ctx_for, make_user, plans

# Fixtures shared with other test files: pytest finds them by name in this module.
__all__ = ["account", "answering", "fake_provider", "make_user", "openai_key", "plans", "provider", "signed_in"]

pytestmark = pytest.mark.django_db

Role = HubMember.Role


def conversation(ctx, read: str, data: dict) -> list[dict]:
    """The conversation after the model listed rows with ``read`` (``data``): its call and its result, as the turn runs
    and keeps a read."""
    arguments = json.dumps(data)
    told = assistant.shared.run_tool(ctx, get_operation(read), arguments)
    assert told.outcome == "ok", told.content
    return [
        ask("Show me what there is"),
        called("r1", assistant.shared.tool_name(read), arguments),
        {"role": "tool", "tool_call_id": "r1", "content": told.content},
    ]


def called(call_id: str, name: str, arguments: str) -> dict:
    """The model's message that calls the tool ``name`` with ``arguments``."""
    call = {"id": call_id, "type": "function", "function": {"name": name, "arguments": arguments}}
    return {"role": "assistant", "content": "", "tool_calls": [call]}


@pytest.fixture
def world(account, make_user):
    """Lena's bar, with Marina's pending invitation, Tom (an admin) and the bar offered to him; her API key; Olga's
    invitation of Lena to Café Luna; and Pau's offer of Café Sol to Lena, one of its people."""
    bar = create_business(account, name="Bar Lena")
    marina = make_user("marina@example.com")
    tom = make_user("tom@example.com", first_name="Tom", last_name="Ruiz")
    invited = add_member(bar, marina, Role.EMPLOYEE, accepted=False, invited_by=account)
    admin = add_member(bar, tom, Role.ADMIN)
    ownership.ownership_transfer(ctx_for(account), OwnershipTransferIn(hub_id=bar.id, member_id=admin.id))
    key = ApiKey.objects.create(user=account, name="Zapier", prefix="erpk_liv", key_hash="0" * 64)
    olga = make_user("olga@example.com", first_name="Olga")
    luna = create_business(olga, name="Café Luna")
    invitation = add_member(luna, account, Role.EMPLOYEE, accepted=False, invited_by=olga)
    pau = make_user("pau@example.com", first_name="Pau")
    sol = create_business(pau, name="Café Sol")
    lena_at_sol = add_member(sol, account, Role.ADMIN)
    ownership.ownership_transfer(ctx_for(pau), OwnershipTransferIn(hub_id=sol.id, member_id=lena_at_sol.id))
    return {
        "bar": bar.id,
        "marina": invited.id,
        "tom": admin.id,
        "transfer": HubOwnershipTransfer.objects.get(hub=bar).id,
        "key": key.id,
        "invitation": invitation.id,
        "offer": HubOwnershipTransfer.objects.get(hub=sol).id,
    }


#: Each datum of a write of the panel's assistant that names a row by its id: the read the model lists that row with
#: (its data, by the rows of ``world``), the row it picks and how the card says it.
LISTED_BY = {
    ("accounts.apikey.revoke", "id"): ("accounts.apikey.list", {}, "key", "Zapier"),
    ("billing.plan.cancel", "hub_id"): ("hubs.business.list", {}, "bar", "Bar Lena"),
    ("billing.plan.keep", "hub_id"): ("hubs.business.list", {}, "bar", "Bar Lena"),
    ("hubs.billing_profile.update", "hub_id"): ("hubs.business.list", {}, "bar", "Bar Lena"),
    ("hubs.business.change_address", "id"): ("hubs.business.list", {}, "bar", "Bar Lena"),
    ("hubs.business.check", "id"): ("hubs.business.list", {}, "bar", "Bar Lena"),
    ("hubs.business.delete", "id"): ("hubs.business.list", {}, "bar", "Bar Lena"),
    ("hubs.business.restore", "id"): ("hubs.business.list", {}, "bar", "Bar Lena"),
    ("hubs.business.update", "id"): ("hubs.business.list", {}, "bar", "Bar Lena"),
    ("hubs.custom_domain.remove", "id"): ("hubs.business.list", {}, "bar", "Bar Lena"),
    ("hubs.custom_domain.request", "id"): ("hubs.business.list", {}, "bar", "Bar Lena"),
    ("hubs.invitation.accept", "id"): ("hubs.invitation.list_mine", {}, "invitation", "Café Luna"),
    ("hubs.invitation.decline", "id"): ("hubs.invitation.list_mine", {}, "invitation", "Café Luna"),
    ("hubs.member.cancel", "id"): ("hubs.member.list", {"hub_id": "bar"}, "marina", "marina@example.com"),
    ("hubs.member.change_role", "id"): ("hubs.member.list", {"hub_id": "bar"}, "marina", "marina@example.com"),
    ("hubs.member.invite", "hub_id"): ("hubs.business.list", {}, "bar", "Bar Lena"),
    ("hubs.member.remove", "id"): ("hubs.member.list", {"hub_id": "bar"}, "tom", "Tom Ruiz"),
    ("hubs.member.resend", "id"): ("hubs.member.list", {"hub_id": "bar"}, "marina", "marina@example.com"),
    ("hubs.ownership.accept", "id"): ("hubs.business.list", {}, "offer", "Café Sol"),
    ("hubs.ownership.cancel", "id"): ("hubs.business.get", {"id": "bar"}, "transfer", "tom@example.com"),
    ("hubs.ownership.decline", "id"): ("hubs.business.list", {}, "offer", "Café Sol"),
    ("hubs.ownership.transfer", "hub_id"): ("hubs.business.list", {}, "bar", "Bar Lena"),
    ("hubs.ownership.transfer", "member_id"): ("hubs.member.list", {"hub_id": "bar"}, "tom", "Tom Ruiz"),
}


def is_record(prop: dict, defs: dict) -> bool:
    """Whether a datum's schema ``prop`` takes a row's id."""
    prop = resolved(prop, defs)
    return any(resolved(branch, defs).get("format") == "uuid" for branch in (prop, *prop.get("anyOf", [])))


def rows_taken() -> set[tuple[str, str]]:
    """Each datum of a write of the panel's assistant, on any of its surfaces, that takes a row's id."""
    writes = {
        op.name: op
        for surface in assistant.SURFACES
        for op in assistant.role_catalog(assistant.ROLES[0], surface=surface).values()
        if op.kind == "command"
    }
    taken = set()
    for name, op in writes.items():
        schema = input_schema(op)
        defs = schema.get("$defs", {})
        taken |= {(name, datum) for datum, prop in schema.get("properties", {}).items() if is_record(prop, defs)}
    return taken


def test_every_write_over_a_row_says_how_its_card_names_it():
    """A new write that takes a row's id enters ``LISTED_BY``, so its card is shown naming that row."""
    assert set(LISTED_BY) == rows_taken()


@pytest.mark.parametrize(("write", "datum"), sorted(LISTED_BY))
def test_the_card_names_the_row_the_model_picked_as_its_read_said_it_never_by_its_id(account, world, write, datum):
    read, data, row, words = LISTED_BY[write, datum]
    ctx = ctx_for(account, "es")
    listed = conversation(ctx, read, {key: str(world[value]) for key, value in data.items()})
    picked = str(world[row])

    card = assistant.card(get_operation(write), {datum: picked}, ctx, listed)

    assert [(field["name"], field["value"]) for field in card["fields"]] == [(datum, words)]
    assert picked not in json.dumps(card)


def test_a_row_no_read_listed_is_left_out_never_shown_by_its_id(account, world):
    ctx = ctx_for(account, "es")
    listed = conversation(ctx, "hubs.member.list", {"hub_id": str(world["bar"])})
    stranger = "0193b2a4-0000-7000-8000-000000000000"
    assert is_uuid(stranger)

    card = assistant.card(get_operation("hubs.member.cancel"), {"id": stranger}, ctx, listed)

    assert card["fields"] == [] and stranger not in json.dumps(card)


def test_what_a_message_that_is_no_read_says_names_nothing(account, world):
    """Only a tool's answer names a row: the person's own words (or the model's) that look like one name nothing."""
    ctx = ctx_for(account, "es")
    marina = str(world["marina"])
    said = json.dumps({"rows": [{"id": marina, "name": "Someone else"}]})
    written = [{"role": "user", "content": said}, {"role": "assistant", "content": said}]

    card = assistant.card(get_operation("hubs.member.cancel"), {"id": marina}, ctx, written)

    assert card["fields"] == []


def test_a_business_is_named_as_the_account_lists_it_now_never_as_the_conversation_said_it(account, world):
    """The account's own list, read for the card, says a business's name: an answer in the conversation that calls it
    otherwise (an old one, from before it was renamed) does not."""
    ctx = ctx_for(account, "es")
    bar = str(world["bar"])
    stale = [{"role": "tool", "tool_call_id": "r1", "content": json.dumps({"rows": [{"id": bar, "name": "Bar Viejo"}]})}]

    card = assistant.card(get_operation("hubs.business.delete"), {"id": bar}, ctx, stale)

    assert [field["value"] for field in card["fields"]] == ["Bar Lena"]


def test_the_card_a_turn_shows_names_the_person_of_the_invitation(signed_in, account, world, answering, fake_provider):
    """End to end: the model listed the bar's people in a round before and now cancels Marina's invitation."""
    listed = conversation(ctx_for(account), "hubs.member.list", {"hub_id": str(world["bar"])})
    cancel = {"call_id": "c1", "name": "hubs__member__cancel", "arguments": json.dumps({"id": str(world["marina"])})}
    messages = [*listed, ask("Forget Marina's invitation"), called("c1", cancel["name"], cancel["arguments"])]

    got = frames(post_turn(signed_in, {"messages": messages, "pending": [cancel]}))

    assert types(got) == ["confirm", "done"]
    card = got[0]["card"]
    assert [(field["name"], field["value"]) for field in card["fields"]] == [("id", "marina@example.com")]
    assert str(world["marina"]) not in json.dumps(card)


def test_the_card_of_an_offer_says_to_whom_in_the_persons_language(account, world):
    """The person a business is offered to goes second, so the card names their datum: never «Member Id»."""
    ctx = ctx_for(account, "es")
    listed = conversation(ctx, "hubs.member.list", {"hub_id": str(world["bar"])})
    offer = {"hub_id": str(world["bar"]), "member_id": str(world["tom"])}

    card = assistant.card(get_operation("hubs.ownership.transfer"), offer, ctx, listed)

    assert [(field["label"], field["value"]) for field in card["fields"]] == [
        ("Negocio", "Bar Lena"),
        ("Ofrecido a", "Tom Ruiz"),
    ]


def test_a_row_with_an_empty_name_is_said_by_what_it_carries_next():
    assert words_of({"id": "x", "name": "", "hub": {"id": "y", "name": "Café Luna"}}) == "Café Luna"
