"""Data: six business types already in the database get their Spanish name with its «de».

The taxonomy was seeded with «Despacho Abogados», «Empresa Limpieza» or «Tienda Mascotas». Every deploy runs
``seed_taxonomy`` without ``--update``, so the rows production already has keep that name until this migration
rewrites it. A name staff changed in the admin is kept.

Reverse: the six go back to the name they were seeded with, unless staff changed them since.
"""

from django.db import migrations
from django.utils import timezone

#: code -> (the name it was seeded with, the name ``hubs/data/taxonomy.json`` writes now).
SPANISH_NAMES = {
    "beauty_center": ("Centro Estética / Belleza", "Centro de estética / belleza"),
    "cleaning_company": ("Empresa Limpieza", "Empresa de limpieza"),
    "law_firm": ("Despacho Abogados", "Despacho de abogados"),
    "maintenance_company": ("Empresa Mantenimiento / SAT", "Empresa de mantenimiento / SAT"),
    "pet_shop": ("Tienda Mascotas", "Tienda de mascotas"),
    "vacation_rental_mgmt": ("Gestión Apartamentos Turísticos", "Gestión de apartamentos turísticos"),
}


def _rename(apps, *, back: bool) -> None:
    BusinessType = apps.get_model("hubs", "BusinessType")
    now = timezone.now()
    for code, (seeded, fixed) in SPANISH_NAMES.items():
        was, becomes = (fixed, seeded) if back else (seeded, fixed)
        BusinessType.objects.filter(code=code, name_es=was).update(name_es=becomes, updated_at=now)


def add_the_de(apps, schema_editor):
    _rename(apps, back=False)


def drop_the_de(apps, schema_editor):
    _rename(apps, back=True)


class Migration(migrations.Migration):

    dependencies = [
        ("hubs", "0039_business_types_read_inside_a_sentence"),
    ]

    operations = [
        migrations.RunPython(add_the_de, drop_the_de),
    ]
