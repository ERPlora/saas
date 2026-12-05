"""The name each business type reads inside a sentence of its industry page, and the phrases of the rows already seeded.

The taxonomy's name is a label to pick from a list («IT Services», «Installer (Plumbing, Electric, HVAC)»), so the page
wrote «for your it services» or «tu despacho abogados». Each type now carries the name as it reads after «your» and
«tu». Every deploy runs ``seed_taxonomy`` without ``--update``, so the rows production already has get their phrase
here; a type staff created in the admin keeps none, and its page says «your business» until staff write it.

Reverse: the two columns go away with their copy.
"""

from django.db import migrations, models
from django.utils import timezone

#: code -> (English, Spanish), as ``hubs/data/taxonomy.json`` writes them.
PHRASES = {
    "auto_services": ("auto services business", "negocio de servicios de automoción"),
    "car_dealership": ("car dealership", "concesionario"),
    "car_rental": ("car rental business", "empresa de alquiler de vehículos"),
    "car_repair": ("car repair shop", "taller mecánico"),
    "cleaning_company": ("cleaning company", "empresa de limpieza"),
    "construction_company": ("construction company", "constructora"),
    "home_services": ("home services business", "empresa de servicios del hogar"),
    "installer": ("installation business", "empresa de instalaciones"),
    "maintenance_company": ("maintenance company", "empresa de mantenimiento"),
    "driving_school": ("driving school", "autoescuela"),
    "online_courses": ("online course business", "academia online"),
    "school": ("school", "centro educativo"),
    "training_center": ("training center", "centro de formación"),
    "clinic": ("clinic", "clínica"),
    "dental_clinic": ("dental clinic", "clínica dental"),
    "medical_lab": ("medical laboratory", "laboratorio clínico"),
    "psychology": ("psychology or coaching practice", "consulta de psicología o coaching"),
    "bakery": ("bakery", "panadería"),
    "bar": ("bar", "bar"),
    "cafeteria": ("café", "cafetería"),
    "catering": ("catering business", "empresa de catering"),
    "fast_food": ("fast food restaurant", "restaurante de comida rápida"),
    "food_delivery": ("food delivery business", "negocio de comida a domicilio"),
    "food_truck": ("food truck", "food truck"),
    "ice_cream_shop": ("ice cream shop", "heladería"),
    "kebab_shop": ("kebab shop", "local de kebab"),
    "pizzeria": ("pizzeria", "pizzería"),
    "pub": ("pub", "pub"),
    "restaurant": ("restaurant", "restaurante"),
    "sushi_restaurant": ("sushi restaurant", "restaurante de sushi"),
    "tapas_bar": ("tapas bar", "bar de tapas"),
    "hostel": ("hostel", "albergue"),
    "hotel": ("hotel", "hotel"),
    "tour_operator": ("tour operator", "operador turístico"),
    "travel_agency": ("travel agency", "agencia de viajes"),
    "vacation_rental": ("vacation rental", "apartamento turístico"),
    "delivery_services": ("delivery company", "empresa de mensajería"),
    "logistics_company": ("logistics company", "empresa logística"),
    "transport_company": ("transport company", "empresa de transporte"),
    "warehouse": ("warehouse", "almacén"),
    "assembly": ("assembly line", "línea de montaje"),
    "carpentry": ("carpentry workshop", "carpintería"),
    "food_workshop": ("artisan food workshop", "obrador artesano"),
    "manufacturing": ("factory", "fábrica"),
    "barber_shop": ("barbershop", "barbería"),
    "beauty_center": ("beauty center", "centro de estética"),
    "gym": ("gym", "gimnasio"),
    "hair_salon": ("hair salon", "peluquería"),
    "massage_therapy": ("massage therapy practice", "centro de masajes"),
    "physiotherapy": ("physiotherapy clinic", "clínica de fisioterapia"),
    "spa": ("spa", "spa"),
    "tattoo_studio": ("tattoo studio", "estudio de tatuajes"),
    "vet_clinic": ("veterinary clinic", "clínica veterinaria"),
    "accounting_firm": ("accounting firm", "asesoría fiscal y contable"),
    "consulting": ("consulting firm", "consultoría"),
    "it_services": ("IT services company", "empresa de servicios informáticos"),
    "law_firm": ("law firm", "despacho de abogados"),
    "marketing_agency": ("marketing agency", "agencia de marketing"),
    "property_management": ("property management company", "administración de fincas"),
    "real_estate_agency": ("real estate agency", "agencia inmobiliaria"),
    "vacation_rental_mgmt": ("vacation rental management company", "empresa de gestión de apartamentos turísticos"),
    "butcher_shop": ("butcher shop", "carnicería"),
    "electronics_retail": ("electronics store", "tienda de electrónica"),
    "fashion_retail": ("clothing store", "tienda de ropa"),
    "fruit_shop": ("fruit and vegetable shop", "frutería"),
    "pet_shop": ("pet store", "tienda de mascotas"),
    "pharmacy": ("pharmacy", "farmacia"),
    "supermarket": ("supermarket", "supermercado"),
    "tobacco_shop": ("tobacco shop", "estanco"),
    "wholesale_distributor": ("wholesale distributor", "distribuidora mayorista"),
}


def write_the_phrases(apps, schema_editor):
    BusinessType = apps.get_model("hubs", "BusinessType")
    now = timezone.now()
    for code, (english, spanish) in PHRASES.items():
        BusinessType.objects.filter(code=code).update(phrase_en=english, phrase_es=spanish, updated_at=now)


class Migration(migrations.Migration):

    dependencies = [
        ("hubs", "0038_service_types_start_from_invoicing"),
    ]

    operations = [
        migrations.AddField(
            model_name="businesstype",
            name="phrase_en",
            field=models.CharField(
                blank=True,
                help_text="How the name reads after «your» on its industry page: «hair salon», «IT services company».",
                max_length=200,
                verbose_name="name in a sentence (English)",
            ),
        ),
        migrations.AddField(
            model_name="businesstype",
            name="phrase_es",
            field=models.CharField(
                blank=True,
                help_text="How the name reads after «tu» on its industry page: «peluquería», «empresa de limpieza».",
                max_length=200,
                verbose_name="name in a sentence (Spanish)",
            ),
        ),
        migrations.RunPython(write_the_phrases, migrations.RunPython.noop),
    ]
