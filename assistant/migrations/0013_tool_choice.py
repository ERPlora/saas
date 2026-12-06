"""Each model says whether it accepts a forced tool. The models that call tools do, except Qwen 3.7 Plus: it reasons by
default, and then its API refuses a forced tool. A model that calls no tools cannot be forced to call one."""

from django.db import migrations, models

#: Reasons by default, and refuses a forced tool while it does.
REASONS_BY_DEFAULT = ("qwen3.7-plus",)


def mark_the_ones_that_refuse(apps, schema_editor):
    models_ = apps.get_model("assistant", "AIModel").objects.using(schema_editor.connection.alias)
    models_.filter(supports_tools=False).update(supports_tool_choice=False)
    models_.filter(model_id__in=REASONS_BY_DEFAULT).update(supports_tool_choice=False)


class Migration(migrations.Migration):
    dependencies = [
        ("assistant", "0012_prompt_cache"),
    ]

    operations = [
        migrations.AddField(
            model_name="aimodel",
            name="supports_tool_choice",
            field=models.BooleanField(
                default=True,
                help_text=(
                    "Off for a model that refuses to be made to call a given tool, such as one that reasons by "
                    "default: a turn that needs an answer of a fixed shape skips it."
                ),
                verbose_name="forced tool",
            ),
        ),
        migrations.RunPython(mark_the_ones_that_refuse, migrations.RunPython.noop),
    ]
