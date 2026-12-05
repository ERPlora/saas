"""0039: every business type already in the database gets the phrase its industry page reads it with.

Every deploy runs ``seed_taxonomy``, which only creates the missing rows: the rows production seeded before business
types had a phrase stay without one unless a migration writes it.
"""

import json
from importlib import import_module
from io import StringIO

import pytest
from django.apps import apps as global_apps
from django.core.management import call_command

from hubs.management.commands.seed_taxonomy import TAXONOMY_FILE
from hubs.models import BusinessType
from hubs.tests.data_migrations import _imported_modules, _SchemaEditor

pytestmark = pytest.mark.django_db


def migration():
    return import_module("hubs.migrations.0039_business_types_read_inside_a_sentence")


def forwards():
    migration().write_the_phrases(global_apps, _SchemaEditor())


def phrases() -> dict[str, tuple[str, str]]:
    return {code: (en, es) for code, en, es in BusinessType.objects.values_list("code", "phrase_en", "phrase_es")}


@pytest.fixture
def seeded_before():
    """The taxonomy as production keeps it: seeded before business types had a phrase."""
    call_command("seed_taxonomy", stdout=StringIO())
    BusinessType.objects.update(phrase_en="", phrase_es="")


def test_every_business_type_already_seeded_gets_the_phrase_the_seed_writes(seeded_before):
    forwards()

    rows = json.loads(TAXONOMY_FILE.read_text(encoding="utf-8"))["activities"]
    assert phrases() == {row["code"]: (row["phrase_en"], row["phrase_es"]) for row in rows}


def test_a_type_staff_created_in_the_admin_is_left_without_one(seeded_before):
    """The page calls it «your business» until staff write its phrase."""
    BusinessType.objects.create(code="kiosk", name_en="Kiosk")

    forwards()

    assert phrases()["kiosk"] == ("", "")


def test_it_can_be_run_twice_and_reads_nothing_of_the_code(seeded_before):
    forwards()
    forwards()

    assert phrases()["law_firm"] == ("law firm", "despacho de abogados")
    assert not [name for name in _imported_modules(migration()) if name.startswith("hubs")]
