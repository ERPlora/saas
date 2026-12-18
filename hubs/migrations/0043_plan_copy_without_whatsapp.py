"""Data: Enterprise's card stops promising more WhatsApp messages.

Meta charges each business for its own WhatsApp messages, so no plan gives more of them. Only Enterprise's description
said so, in both languages, since 0020. Each column moves only while it still reads 0020's words: what staff wrote in
the admin is theirs. Reverse: back to 0020's words while it still reads this migration's. Idempotent; a database
without the row is left as it is. Frozen in literals: a migration is history.
"""

from django.db import migrations

#: column → (0020's words, the words from here).
ENTERPRISE = {
    "description_en": (
        "Twice the database throughput of Pro and more assistant and WhatsApp messages, for businesses with many "
        "devices and users, with support agreed in contract.",
        "Twice the database throughput of Pro and more assistant messages, for businesses with many devices and "
        "users, with support agreed in contract.",
    ),
    "description_es": (
        "El doble de capacidad de base de datos que Pro y más mensajes del asistente y de WhatsApp, para negocios "
        "con muchos dispositivos y usuarios, con soporte acordado en contrato.",
        "El doble de capacidad de base de datos que Pro y más mensajes del asistente, para negocios con muchos "
        "dispositivos y usuarios, con soporte acordado en contrato.",
    ),
}


def _rewrite(apps, source: int, target: int) -> None:
    Plan = apps.get_model("hubs", "Plan")
    for column, words in ENTERPRISE.items():
        Plan.objects.filter(slug="enterprise", **{column: words[source]}).update(**{column: words[target]})


def stop_promising_whatsapp_messages(apps, schema_editor):
    _rewrite(apps, 0, 1)


def give_back_the_words_before(apps, schema_editor):
    _rewrite(apps, 1, 0)


class Migration(migrations.Migration):

    dependencies = [
        ("hubs", "0042_plan_without_whatsapp_messages"),
    ]

    operations = [
        migrations.RunPython(stop_promising_whatsapp_messages, give_back_the_words_before),
    ]
