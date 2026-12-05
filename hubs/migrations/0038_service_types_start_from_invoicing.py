"""Data: the service business types already in the database start from the invoicing template.

A consultancy, an installer or a cleaning company that signs up gets the Hub's «Invoicing» template (customers, taxes
and invoicing, no point of sale). The seed names their vertical, but every deploy runs it without ``--update``, so the
rows production already has keep none until this migration gives it to them. A vertical staff set in the admin is
kept, as the seed keeps it.

Reverse: those types go back to no template, unless staff changed them since.
"""

from django.db import migrations
from django.utils import timezone

SERVICE_TYPES = (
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
INVOICING = "invoicing"


def _set_vertical(apps, was: str, becomes: str) -> None:
    BusinessType = apps.get_model("hubs", "BusinessType")
    BusinessType.objects.filter(code__in=SERVICE_TYPES, vertical=was).update(
        vertical=becomes, updated_at=timezone.now()
    )


def start_from_invoicing(apps, schema_editor):
    _set_vertical(apps, was="", becomes=INVOICING)


def start_from_no_template(apps, schema_editor):
    _set_vertical(apps, was=INVOICING, becomes="")


class Migration(migrations.Migration):

    dependencies = [
        ("hubs", "0037_payers_lose_the_customer_of_another_account"),
    ]

    operations = [
        migrations.RunPython(start_from_invoicing, start_from_no_template),
    ]
