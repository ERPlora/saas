"""The agent's policy starts with what the exam of models chose: GPT-6 Luna answering, with Claude Haiku 5.5 as its
fallback, when the gateway keeps them (available, of an enabled provider); without GPT-6 Luna, Haiku 5.5 alone; without
either, nothing is written and the staff choose in the admin.

It runs once, at the deploy, and only on a policy with no model yet: a choice the staff made is kept, and they change it
afterwards in the admin («Model of the agent»). It creates no model, since one the gateway does not keep has no prices.
Going back leaves the choice as it is."""

from django.db import migrations

LUNA = "gpt-6-luna"
HAIKU = "claude-haiku-5-5"


def start_with_the_exam_choice(apps, schema_editor):
    alias = schema_editor.connection.alias
    policies = apps.get_model("assistant", "AIRoutingPolicy").objects.using(alias)
    usable = apps.get_model("assistant", "AIModel").objects.using(alias).filter(is_available=True, provider__is_enabled=True)
    if policies.filter(slot="agent", active_model__isnull=False).exists():
        return
    luna = usable.filter(model_id=LUNA).order_by("created_at").first()
    haiku = usable.filter(model_id=HAIKU).order_by("created_at").first()
    answering, fallback = (luna, haiku) if luna is not None else (haiku, None)
    if answering is not None:
        policies.update_or_create(slot="agent", defaults={"active_model": answering, "fallback_model": fallback})


class Migration(migrations.Migration):

    dependencies = [
        ("assistant", "0020_agent_policy_and_usage"),
    ]

    operations = [
        migrations.RunPython(start_with_the_exam_choice, migrations.RunPython.noop),
    ]
