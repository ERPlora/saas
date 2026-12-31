# The agent's capacity levels are paid modules: a row with ``agent_replies_per_month`` above 0 is a level, not an app.
# Every module already in a database reads 0 (an app). The column has a database default, so a module the code before
# it writes during a deploy is still valid.

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("apps", "0005_app_flow_videos"),
    ]

    operations = [
        migrations.AddField(
            model_name="module",
            name="agent_replies_per_month",
            field=models.PositiveIntegerField(
                db_default=0,
                default=0,
                help_text=(
                    "Above 0, this is a capacity level of the agent, not an app: the business gets these replies a "
                    "month instead of its plan's when they are more. 0 = an app."
                ),
                verbose_name="agent replies a month",
            ),
        ),
    ]
