"""0038: the service business types already in the database start from the invoicing template.

Every deploy runs ``seed_taxonomy``, which only creates the missing rows: the rows production seeded before these types
had a vertical keep none unless a migration gives it to them.
"""

from importlib import import_module
from io import StringIO

import pytest
from django.apps import apps as global_apps
from django.core.management import call_command

from hubs.models import BusinessType
from hubs.tests.data_migrations import _imported_modules, _SchemaEditor

pytestmark = pytest.mark.django_db

SERVICES = (
    "accounting_firm",
    "consulting",
    "it_services",
    "law_firm",
    "marketing_agency",
    "construction_company",
    "home_services",
    "installer",
    "maintenance_company",
    "cleaning_company",
    "property_management",
    "real_estate_agency",
)


def migration():
    return import_module("hubs.migrations.0038_service_types_start_from_invoicing")


def forwards():
    migration().start_from_invoicing(global_apps, _SchemaEditor())


def backwards():
    migration().start_from_no_template(global_apps, _SchemaEditor())


def verticals() -> dict[str, str]:
    return dict(BusinessType.objects.values_list("code", "vertical"))


@pytest.fixture
def seeded_before() -> dict[str, str]:
    """The taxonomy as production keeps it: seeded when the service types had no vertical."""
    call_command("seed_taxonomy", stdout=StringIO())
    BusinessType.objects.filter(code__in=SERVICES).update(vertical="")
    return verticals()


def test_the_service_types_already_seeded_start_from_invoicing(seeded_before):
    forwards()

    after = verticals()
    assert {code: after[code] for code in SERVICES} == dict.fromkeys(SERVICES, "invoicing")


def test_every_other_type_keeps_its_vertical(seeded_before):
    forwards()

    after = verticals()
    assert {code: vertical for code, vertical in after.items() if code not in SERVICES} == {
        code: vertical for code, vertical in seeded_before.items() if code not in SERVICES
    }
    assert (after["restaurant"], after["bar"], after["hair_salon"]) == ("restaurant", "restaurant", "hair_salon")


def test_a_vertical_staff_chose_in_the_admin_is_kept(seeded_before):
    """As the seed does, a row staff edited stays as they left it."""
    BusinessType.objects.filter(code="property_management").update(vertical="restaurant")

    forwards()

    assert verticals()["property_management"] == "restaurant"


def test_going_back_leaves_the_service_types_without_a_template(seeded_before):
    BusinessType.objects.filter(code="property_management").update(vertical="restaurant")
    before = verticals()

    forwards()
    backwards()

    assert verticals() == before


def test_it_can_be_run_twice_and_reads_nothing_of_the_code(seeded_before):
    forwards()
    forwards()

    assert {verticals()[code] for code in SERVICES} == {"invoicing"}
    assert not [name for name in _imported_modules(migration()) if name.startswith("hubs")]
