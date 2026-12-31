"""Whether each model thinks before it answers. The models kept before it keep their provider's default; the database
default keeps valid the model the previous release adds during the deploy. Going back drops the column."""

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('assistant', '0018_usage_mode'),
    ]

    operations = [
        migrations.AddField(
            model_name='aimodel',
            name='reasoning',
            field=models.CharField(choices=[('default', "Provider's default"), ('off', 'Off'), ('on', 'On')], db_default='default', default='default', help_text="Whether it thinks before it answers. The provider's default sends nothing; a value the model does not take is not sent, and it answers as by default.", max_length=8, verbose_name='reasoning'),
        ),
    ]
