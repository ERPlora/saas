"""0041: the wholesale distributor already in the database starts from the distribution template and describes what it does.

Every deploy runs ``seed_taxonomy``, which only creates the missing rows: the row production seeded keeps no vertical and
its old description, which promised delivery routes, commissions and grouped invoicing, unless a migration rewrites it.
What staff changed in the admin is theirs.
"""

from importlib import import_module
from io import StringIO

import pytest
from django.apps import apps as global_apps
from django.core.management import call_command

from hubs.models import BusinessType
from hubs.tests.data_migrations import _imported_modules, _SchemaEditor

pytestmark = pytest.mark.django_db

CODE = "wholesale_distributor"
FIELDS = ("vertical", "description_en", "description_es")

#: The row as production seeded it.
FIRST_SEEDED = {
    "vertical": "",
    "description_en": (
        "B2B wholesale distributor with customer price lists, delivery routes, warehouse management, commission "
        "tracking, and grouped invoicing"
    ),
    "description_es": (
        "Distribuidor mayorista B2B con listas de precios por cliente, rutas de reparto, gestión de almacén, comisiones "
        "y facturación agrupada"
    ),
}


def migration():
    return import_module("hubs.migrations.0041_wholesale_distributor_starts_from_distribution")


def forwards():
    migration().start_from_distribution(global_apps, _SchemaEditor())


def backwards():
    migration().start_from_no_template(global_apps, _SchemaEditor())


def rows() -> dict[str, dict[str, str]]:
    return {row["code"]: row for row in BusinessType.objects.values("code", *FIELDS)}


def distributor() -> dict[str, str]:
    return {field: rows()[CODE][field] for field in FIELDS}


@pytest.fixture
def seeded_now() -> dict[str, dict[str, str]]:
    """What the seed writes today; the database left as production keeps it, seeded before."""
    call_command("seed_taxonomy", stdout=StringIO())
    today = rows()
    BusinessType.objects.filter(code=CODE).update(**FIRST_SEEDED)
    return today


def test_the_wholesale_distributor_already_seeded_gets_what_the_seed_writes(seeded_now):
    forwards()

    assert distributor() == {field: seeded_now[CODE][field] for field in FIELDS}
    assert distributor()["vertical"] == "distribution"


def test_its_description_no_longer_promises_what_the_template_does_not_do(seeded_now):
    forwards()

    english, spanish = distributor()["description_en"], distributor()["description_es"]
    assert (english, spanish) != (FIRST_SEEDED["description_en"], FIRST_SEEDED["description_es"])
    assert not [word for word in ("route", "commission", "grouped") if word in english.lower()]
    assert not [word for word in ("ruta", "comisi", "agrupad") if word in spanish.lower()]


def test_every_other_type_is_left_as_it_was(seeded_now):
    forwards()

    after = rows()
    assert {code: row for code, row in after.items() if code != CODE} == {
        code: row for code, row in seeded_now.items() if code != CODE
    }


def test_what_staff_changed_in_the_admin_is_kept_both_ways(seeded_now):
    staff = {"vertical": "invoicing", "description_es": "Mayorista de bebidas con reparto propio"}
    BusinessType.objects.filter(code=CODE).update(**staff)

    forwards()
    assert distributor()["vertical"] == staff["vertical"]
    assert distributor()["description_es"] == staff["description_es"]
    assert distributor()["description_en"] == seeded_now[CODE]["description_en"]

    backwards()
    assert distributor() == {**FIRST_SEEDED, **staff}


def test_going_back_gives_the_row_production_had(seeded_now):
    forwards()
    backwards()

    assert distributor() == FIRST_SEEDED


def test_it_can_be_run_twice_and_reads_nothing_of_the_code(seeded_now):
    forwards()
    forwards()

    assert distributor() == {field: seeded_now[CODE][field] for field in FIELDS}
    assert not [name for name in _imported_modules(migration()) if name.startswith("hubs")]
