"""0046: the business types already in the database describe only what the apps do.

Every deploy runs ``seed_taxonomy``, which only creates the missing rows: the rows production seeded keep their old
descriptions unless a migration rewrites them. What staff changed in the admin is theirs.
"""

from importlib import import_module
from io import StringIO

import pytest
from django.apps import apps as global_apps
from django.core.management import call_command

from hubs.models import BusinessType
from hubs.tests.data_migrations import _imported_modules, _SchemaEditor

pytestmark = pytest.mark.django_db

FIELDS = ("description_en", "description_es")


def migration():
    return import_module("hubs.migrations.0046_business_types_say_what_the_apps_do")


def forwards():
    migration().say_what_the_apps_do(global_apps, _SchemaEditor())


def backwards():
    migration().say_what_they_said(global_apps, _SchemaEditor())


def rows() -> dict[str, tuple[str, str]]:
    return {code: (en, es) for code, en, es in BusinessType.objects.values_list("code", *FIELDS)}


@pytest.fixture
def seeded_now() -> dict[str, tuple[str, str]]:
    """What the seed writes today; the database left as production keeps it, seeded before."""
    call_command("seed_taxonomy", stdout=StringIO())
    today = rows()
    for field, copies in migration().DESCRIPTIONS.items():
        for code, (seeded, _written) in copies.items():
            BusinessType.objects.filter(code=code).update(**{field: seeded})
    return today


def test_every_type_already_seeded_gets_what_the_seed_writes(seeded_now):
    assert "odontograma" in rows()["dental_clinic"][1]

    forwards()

    assert rows() == seeded_now
    assert "odontograma" not in rows()["dental_clinic"][1]


def test_a_type_with_nothing_of_its_own_to_say_is_left_without_a_description(seeded_now):
    forwards()

    assert rows()["vacation_rental"] == ("", "")


def test_what_staff_changed_in_the_admin_is_kept_both_ways(seeded_now):
    BusinessType.objects.filter(code="hotel").update(description_es="Hotel rural con encanto")

    forwards()
    assert rows()["hotel"] == (seeded_now["hotel"][0], "Hotel rural con encanto")

    backwards()
    assert rows()["hotel"][1] == "Hotel rural con encanto"
    assert rows()["hotel"][0] == migration().DESCRIPTIONS["description_en"]["hotel"][0]


def test_going_back_gives_the_rows_production_had(seeded_now):
    before = rows()

    forwards()
    backwards()

    assert rows() == before


def test_it_can_be_run_twice_and_reads_nothing_of_the_code(seeded_now):
    forwards()
    forwards()

    assert rows() == seeded_now
    assert not [name for name in _imported_modules(migration()) if name.startswith("hubs")]
