# `videos`, the YouTube video of each app by language, which the Hub registers. Its default is also the database's: the
# Hub that is running while this deploys does not know the column and leaves it out of its INSERT.

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("apps", "0002_module"),
    ]

    operations = [
        migrations.AddField(
            model_name="app",
            name="videos",
            field=models.JSONField(db_default={}, default=dict),
        ),
    ]
