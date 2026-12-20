# `flow_videos`, the short videos of each task of an app by flow and language, which the Hub registers. Its default is
# also the database's: the Hub that is running while this deploys does not know the column and leaves it out.

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("apps", "0004_custom_data"),
    ]

    operations = [
        migrations.AddField(
            model_name="app",
            name="flow_videos",
            field=models.JSONField(db_default={}, default=dict),
        ),
    ]
