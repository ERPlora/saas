"""Data: the paid plans include more assistant messages a month, and Free keeps its 30.

From Starter up each plan doubles the one below; ``payment-test`` reads as Starter. A figure moves only while it still
reads the one before: what staff set in the admin is theirs. Reverse: back to the figure before while it still reads
this migration's. Idempotent; a database without the rows is left as it is. Frozen in literals: a migration is history.
"""

from django.db import migrations

#: slug → (the figure before, the figure from here).
MESSAGES = {
    "starter": (300, 500),
    "standard": (600, 1000),
    "pro": (1000, 2000),
    "enterprise": (3000, 4000),
    "max": (3000, 8000),
    "payment-test": (300, 500),
}


def _move(apps, source: int, target: int) -> None:
    Plan = apps.get_model("hubs", "Plan")
    for slug, figures in MESSAGES.items():
        Plan.objects.filter(slug=slug, assistant_messages_per_month=figures[source]).update(
            assistant_messages_per_month=figures[target]
        )


def give_more_assistant_messages(apps, schema_editor):
    _move(apps, 0, 1)


def give_back_the_messages_before(apps, schema_editor):
    _move(apps, 1, 0)


class Migration(migrations.Migration):

    dependencies = [
        ("hubs", "0043_plan_copy_without_whatsapp"),
    ]

    operations = [
        migrations.RunPython(give_more_assistant_messages, give_back_the_messages_before),
    ]
