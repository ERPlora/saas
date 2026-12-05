"""0040: the business types already in the database get their Spanish name with its «de».

Every deploy runs ``seed_taxonomy``, which only creates the missing rows: the rows production seeded with
«Despacho Abogados» keep it unless a migration rewrites them. A name staff changed in the admin is theirs.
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
from hubs.tests.test_taxonomy_spanish_names import FIRST_SEEDED

pytestmark = pytest.mark.django_db


def migration():
    return import_module("hubs.migrations.0040_business_types_named_with_de")


def forwards():
    migration().add_the_de(global_apps, _SchemaEditor())


def backwards():
    migration().drop_the_de(global_apps, _SchemaEditor())


def spanish_names() -> dict[str, str]:
    return dict(BusinessType.objects.values_list("code", "name_es"))


def seed_names() -> dict[str, str]:
    return {row["code"]: row["name_es"] for row in json.loads(TAXONOMY_FILE.read_text(encoding="utf-8"))["activities"]}


@pytest.fixture
def seeded_before():
    """The taxonomy as production keeps it: seeded before the names had their «de»."""
    call_command("seed_taxonomy", stdout=StringIO())
    for code, name in FIRST_SEEDED.items():
        BusinessType.objects.filter(code=code).update(name_es=name)


def test_every_business_type_seeded_without_its_de_gets_the_name_the_seed_writes(seeded_before):
    forwards()

    assert spanish_names() == seed_names()


def test_a_name_staff_changed_in_the_admin_is_kept_both_ways(seeded_before):
    BusinessType.objects.filter(code="law_firm").update(name_es="Bufete de abogados")

    forwards()
    assert spanish_names()["law_firm"] == "Bufete de abogados"

    backwards()
    assert spanish_names()["law_firm"] == "Bufete de abogados"


def test_going_back_gives_the_first_seeded_names_back(seeded_before):
    forwards()
    backwards()

    assert {code: spanish_names()[code] for code in FIRST_SEEDED} == FIRST_SEEDED


def test_it_can_be_run_twice_and_reads_nothing_of_the_code(seeded_before):
    forwards()
    forwards()

    assert spanish_names() == seed_names()
    assert not [name for name in _imported_modules(migration()) if name.startswith("hubs")]
