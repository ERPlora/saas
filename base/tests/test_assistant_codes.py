"""ASSISTANT-F25 · Every value of a closed list the panel's assistant reads, in what its tools take and in what they
answer, comes with the name the panel's screens give it: told only ``hub_manager`` and ``hub_accountant``, the model
called «Gerente» and «Contable» what the screens call «Encargado» and «Gestoría».

The guard reads every tool on every surface, so a new list of codes fails here until its schema says whose names they
are (``choices_of``) or ``UNSAID`` says why no screen names them.
"""

import json
from collections.abc import Iterator

import pytest
from django.utils import translation
from live.assistant import SCREEN_NAMES, screen_name
from live.assistant.fields import CHOICES_OF
from live.assistant.tools import input_schema, output_schema
from live.operations import get as get_operation

from assistant.tests.conftest import answering, fake_provider, openai_key, provider
from assistant.tests.doors import frames
from base import assistant, assistant_codes
from base.tests.test_assistant_turn import account, ask, model_requests, post_turn, signed_in
from hubs.tests.conftest import create_business, ctx_for, make_user, plans

# Fixtures shared with other test files: pytest finds them by name in this module.
__all__ = ["account", "answering", "fake_provider", "make_user", "openai_key", "plans", "provider", "signed_in"]

ROLES = {
    "en": "hub_admin «Admin», hub_manager «Manager», hub_employee «Employee», hub_accountant «Accountant»",
    "es": "hub_admin «Administrador», hub_manager «Encargado», hub_employee «Empleado», hub_accountant «Gestoría»",
}

#: The lists some of whose values no screen writes as a word, by app (or tool) and datum, and why.
UNSAID = {
    ("accounts", "sort"): "the columns a list is ordered by",
    ("hubs", "sort"): "the columns a list is ordered by",
    ("billing", "sort"): "the columns a list is ordered by",
    ("hubs", "actions"): "what the row's buttons do; the tools that do it are named in the description",
    ("billing", "actions"): "what the row's buttons do",
    ("hubs", "kind"): "when a copy of the data was made: the page says only its date and size",
    ("billing", "pay_blocked_reason"): "why the row offers no «Pay»: the page shows another button in its place",
    ("billing", "type"): "R1 to R4, the tax agency's own codes, which the page writes as they are",
    ("billing", "applies_to.kind"): "always «plans»",
    ("billing", "sold_intervals.*"): "how each plan is sold, by the plan's slug, beside its monthly and yearly prices",
    ("billing", "source"): "whether a module comes with the plan or was bought apart",
    ("billing", "treatment"): "how a fee is taxed, beside its rate and amounts: no screen reads it",
    ("billing", "vat_status"): "what is known of a VAT number, beside the tax it leads to: no screen reads it",
    ("billing.vat_check.run", "status"): "a VAT number checked in its own country and not in VIES: no screen reads it",
    ("assistant", "lang"): "the language a piece of the documentation is written in",
}


def tools() -> dict:
    """Every tool of the panel's assistant, on any of its surfaces, by name."""
    return {
        name: op
        for surface in assistant.SURFACES
        for name, op in assistant.role_catalog(assistant.ROLES[0], surface=surface).items()
    }


def closed_lists(prop: dict, defs: dict, path: str = "", mark: str | None = None) -> Iterator[tuple]:
    """``(path, values, choices_of mark)`` of every closed list of the schema ``prop``, at any depth."""
    if "$ref" in prop:
        prop = {**defs[prop["$ref"].rsplit("/", 1)[-1]], **{key: v for key, v in prop.items() if key != "$ref"}}
    mark = prop.get(CHOICES_OF, mark)
    values = [code for code in prop.get("enum", [prop.get("const")]) if code]  # an empty one is no value
    if values:
        yield path, values, mark
    for branch in [*prop.get("anyOf", []), *prop.get("oneOf", [])]:
        yield from closed_lists(branch, defs, path, mark)
    for name, inner in prop.get("properties", {}).items():
        yield from closed_lists(inner, defs, f"{path}.{name}".lstrip("."), None)
    if isinstance(prop.get("items"), dict):
        yield from closed_lists(prop["items"], defs, path, mark)
    if isinstance(prop.get("additionalProperties"), dict):
        yield from closed_lists(prop["additionalProperties"], defs, f"{path}.*", None)


def unsaid_as(op, path: str) -> tuple[str, str] | None:
    """The entry of ``UNSAID`` for the datum at ``path`` of ``op``, or ``None``."""
    names = path.split(".")
    keys = ((op.name, path), (op.app_label, ".".join(names[-2:])), (op.app_label, names[-1]))
    return next((key for key in keys if key in UNSAID), None)


def nameless(schema_of) -> dict[tuple, set]:
    """The codes no screen's name is told for, in English or in Spanish: by tool and path. Under a free key (``*``)
    ``live`` tells none, whatever the schema marks."""
    found: dict[tuple, set] = {}
    for name, op in tools().items():
        schema = schema_of(op)
        for path, values, mark in closed_lists(schema, schema.get("$defs", {})):
            for language in ("en", "es"):
                with translation.override(language):
                    codes = {
                        code
                        for code in values
                        if path.endswith("*") or screen_name(op, path.rpartition(".")[2], mark, code) is None
                    }
                if codes:
                    found.setdefault((name, path), set()).update(codes)
    return found


@pytest.mark.parametrize("schema_of", [input_schema, output_schema])
def test_every_code_a_tool_takes_or_answers_has_the_name_its_screens_give_it(schema_of):
    missing = {
        f"{name} {path}": codes
        for (name, path), codes in nameless(schema_of).items()
        if unsaid_as(get_operation(name), path) is None
    }

    assert missing == {}


def test_what_no_screen_names_is_still_there():
    """An entry of ``UNSAID`` nothing needs any more would hide the next list that takes its name."""
    used = {
        unsaid_as(get_operation(name), path)
        for schema_of in (input_schema, output_schema)
        for name, path in nameless(schema_of)
    }

    assert used - {None} == set(UNSAID)


@pytest.mark.parametrize("language", ["en", "es"])
def test_every_list_a_tool_takes_is_told_with_its_names(language):
    """At any depth: a list inside an object a tool takes would be told without them."""
    untold = []
    for name, op in tools().items():
        parameters = assistant_codes.tool_spec(op, language)["parameters"]
        schema = input_schema(op)
        for path, values, mark in closed_lists(schema, schema.get("$defs", {})):
            with translation.override(language):
                names = [screen_name(op, path.rpartition(".")[2], mark, code) for code in values]
            told = parameters["properties"].get(path, {}).get("description", "")
            untold += [f"{name} {path} {said}" for said in names if said is not None and f"«{said}»" not in told]

    assert untold == []


@pytest.mark.parametrize("language", ["en", "es"])
@pytest.mark.parametrize("write", ["hubs.member.invite", "hubs.member.change_role"])
def test_the_roles_to_give_are_told_as_the_members_page_names_them(write, language):
    role = assistant_codes.tool_spec(get_operation(write), language)["parameters"]["properties"]["role"]

    assert role["enum"] == ["hub_admin", "hub_manager", "hub_employee", "hub_accountant"]
    assert role["description"] == (
        f"Say each value to the person only by its name on the screens, never by another word: {ROLES[language]}."
    )


def test_a_datum_keeps_its_own_description_before_the_names():
    country = assistant_codes.tool_spec(get_operation("hubs.business.create"), "es")["parameters"]["properties"]["country"]

    own, _, names = country["description"].partition(" Say each value")
    assert own == "ISO 3166-1 alpha-2 code of a country ERPlora serves (e.g. ES)."
    assert "ES «España»" in names


def test_a_tool_without_lists_is_told_as_it_is():
    op = get_operation("hubs.business.delete")

    assert assistant_codes.tool_spec(op, "es") == assistant.tool_spec(op)


@pytest.mark.django_db
def test_the_people_of_a_business_come_with_the_names_of_the_roles_to_give(account):
    bar = create_business(account, name="Bar Lena")

    told = assistant.shared.run_tool(
        ctx_for(account, "es"), get_operation("hubs.member.list"), json.dumps({"hub_id": str(bar.id)})
    )

    names = json.loads(told.content)[SCREEN_NAMES]
    assert names["invitable_roles"] == {
        "hub_admin": "Administrador", "hub_manager": "Encargado", "hub_employee": "Empleado", "hub_accountant": "Gestoría",
    }  # fmt: skip
    assert names["free_roles"] == {"hub_accountant": "Gestoría"}


@pytest.mark.django_db
def test_a_turn_sends_the_model_the_roles_by_their_names(signed_in, account, answering, fake_provider):
    account.language = "es"
    account.save(update_fields=["language"])

    frames(post_turn(signed_in, {"messages": [ask("Invita a mi encargada al bar")]}))

    sent = model_requests(fake_provider)[0].body["tools"]
    invite = next(tool["function"] for tool in sent if tool["function"]["name"] == "hubs__member__invite")
    assert ROLES["es"] in invite["parameters"]["properties"]["role"]["description"]
