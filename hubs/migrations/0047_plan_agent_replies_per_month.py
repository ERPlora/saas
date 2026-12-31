"""The agent's own quota on each plan: ``Plan.agent_replies_per_month``, apart from the assistant's messages.

The column is new, so every row already in production reads 0 (no agent) after ``AddField``; ``RunPython`` gives the
plans of the catalogue their figure, frozen here as literals (a migration is history). Free has no agent; Starter and
Pro include the 1,000 tier, Standard and Enterprise the 2,000 one and Max the 5,000 one (Pro and Enterprise stay a tier
below what they could, for the database they keep); ``payment-test`` reads as Starter. Only a row that exists is
written, and a plan staff added keeps 0. The column has a database default, so a row the code before it writes without
the column is valid during a deploy.

Reverse: the column goes (``RunPython`` has nothing to undo). Idempotent; a database without the rows is left as it is.
"""

from django.db import migrations, models

#: slug → agent replies a month.
AGENT_REPLIES = {
    "starter": 1000,
    "standard": 2000,
    "pro": 1000,
    "enterprise": 2000,
    "max": 5000,
    "payment-test": 1000,
}


def give_agent_replies(apps, schema_editor):
    Plan = apps.get_model("hubs", "Plan")
    for slug, replies in AGENT_REPLIES.items():
        Plan.objects.filter(slug=slug).update(agent_replies_per_month=replies)


class Migration(migrations.Migration):

    dependencies = [
        ("hubs", "0046_business_types_say_what_the_apps_do"),
    ]

    operations = [
        migrations.AddField(
            model_name="plan",
            name="agent_replies_per_month",
            field=models.PositiveIntegerField(
                db_default=0,
                default=0,
                help_text="Replies the AI agent may give for a business each month (0 = no agent).",
                verbose_name="AI agent replies a month",
            ),
        ),
        migrations.RunPython(give_agent_replies, migrations.RunPython.noop),
    ]
