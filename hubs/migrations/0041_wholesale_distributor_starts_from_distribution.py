"""Data: the wholesale distributor already in the database starts from the distribution template and says what it does.

A wholesale distributor that signs up gets the Hub's «Distribution» template (sales orders, customers, price lists,
inventory, invoicing and taxes, no point of sale). Its old description promised delivery routes, commissions and grouped
invoicing, which that template does not do. Every deploy runs ``seed_taxonomy`` without ``--update``, so the row
production already has keeps no vertical and the old description until this migration rewrites them. What staff changed
in the admin is kept, field by field.

Reverse: the row goes back to no template and its first description, unless staff changed them since.
"""

from django.db import migrations
from django.utils import timezone

CODE = "wholesale_distributor"

#: field -> (what production was seeded with, what ``hubs/data/taxonomy.json`` writes now).
FIELDS = {
    "vertical": ("", "distribution"),
    "description_en": (
        "B2B wholesale distributor with customer price lists, delivery routes, warehouse management, commission "
        "tracking, and grouped invoicing",
        "B2B wholesale distributor with sales orders taken by sales reps, customers with their own price list, "
        "inventory, and invoicing",
    ),
    "description_es": (
        "Distribuidor mayorista B2B con listas de precios por cliente, rutas de reparto, gestión de almacén, comisiones "
        "y facturación agrupada",
        "Distribuidor mayorista B2B con pedidos de venta tomados por comerciales, clientes con su tarifa, inventario y "
        "facturación",
    ),
}


def _rewrite(apps, *, back: bool) -> None:
    BusinessType = apps.get_model("hubs", "BusinessType")
    now = timezone.now()
    for field, (seeded, written) in FIELDS.items():
        was, becomes = (written, seeded) if back else (seeded, written)
        BusinessType.objects.filter(code=CODE, **{field: was}).update(**{field: becomes, "updated_at": now})


def start_from_distribution(apps, schema_editor):
    _rewrite(apps, back=False)


def start_from_no_template(apps, schema_editor):
    _rewrite(apps, back=True)


class Migration(migrations.Migration):

    dependencies = [
        ("hubs", "0040_business_types_named_with_de"),
    ]

    operations = [
        migrations.RunPython(start_from_distribution, start_from_no_template),
    ]
