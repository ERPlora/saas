"""A row of the assistant's usage also per mode of the Hub's assistant: its server runs the tools, or the person's
browser does. The rows kept before it are of the server's, the only mode there was; the database default keeps valid
the row a task of the previous release writes during the deploy.

Going back joins the rows of both modes into one again, their figures added and the earliest mark of each mail kept,
so the constraints without the mode fit again.
"""

from django.db import migrations, models

FIGURES = (
    "messages",
    "tokens_input",
    "tokens_output",
    "tokens_cache_read",
    "tokens_cache_write",
    "tokens_embedding",
    "cost_usd",
)
MARKS = ("near_warned_at", "spent_warned_at")


def join_the_modes(apps, schema_editor):
    usage = apps.get_model("assistant", "AssistantUsage").objects.using(schema_editor.connection.alias)
    for row in usage.filter(mode="browser"):
        same = {"demo": row.demo} if row.demo else {"hub": row.hub_id, "user": row.user_id, "month": row.month}
        kept = usage.filter(mode="server", model=row.model, **same).first()
        if kept is None:
            continue
        for figure in FIGURES:
            setattr(kept, figure, getattr(kept, figure) + getattr(row, figure))
        for mark in MARKS:
            setattr(kept, mark, min(filter(None, (getattr(kept, mark), getattr(row, mark))), default=None))
        kept.save(update_fields=[*FIGURES, *MARKS])
        row.delete()


class Migration(migrations.Migration):

    dependencies = [
        ('assistant', '0017_drop_usage_speech_columns'),
    ]

    operations = [
        migrations.AlterModelOptions(
            name='assistantusage',
            options={'ordering': ['-month', 'hub__name', 'demo', 'user__email', 'model', 'mode'], 'verbose_name': 'assistant usage record', 'verbose_name_plural': 'assistant usage records'},
        ),
        migrations.RemoveConstraint(
            model_name='assistantusage',
            name='assistant_usage_one_per_model_month',
        ),
        migrations.RemoveConstraint(
            model_name='assistantusage',
            name='assistant_usage_one_per_demo_model',
        ),
        migrations.RemoveConstraint(
            model_name='assistantusage',
            name='assistant_usage_one_per_account_model_month',
        ),
        migrations.AddField(
            model_name='assistantusage',
            name='mode',
            field=models.CharField(choices=[('server', 'Server'), ('browser', 'API')], db_default='server', default='server', help_text="Who runs the tools of the Hub's assistant: its server, or the person's browser through the API.", max_length=16, verbose_name='mode'),
        ),
        migrations.RunPython(migrations.RunPython.noop, join_the_modes),
        migrations.AddConstraint(
            model_name='assistantusage',
            constraint=models.UniqueConstraint(condition=models.Q(('hub__isnull', False)), fields=('hub', 'month', 'model', 'mode'), name='assistant_usage_one_per_model_mode_month'),
        ),
        migrations.AddConstraint(
            model_name='assistantusage',
            constraint=models.UniqueConstraint(condition=models.Q(('demo', ''), _negated=True), fields=('demo', 'model', 'mode'), name='assistant_usage_one_per_demo_model_mode'),
        ),
        migrations.AddConstraint(
            model_name='assistantusage',
            constraint=models.UniqueConstraint(condition=models.Q(('user__isnull', False)), fields=('user', 'month', 'model', 'mode'), name='assistant_usage_one_per_account_model_mode_month'),
        ),
    ]
