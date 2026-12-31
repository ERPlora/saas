"""The agent's own rows of usage: the mode ``agent``, apart from the assistant's ``server`` and ``browser``. Only the
choices change, so no row is written; going back leaves the agent's rows as they are."""

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('assistant', '0019_model_reasoning'),
    ]

    operations = [
        migrations.AlterField(
            model_name='assistantusage',
            name='mode',
            field=models.CharField(choices=[('server', 'Server'), ('browser', 'API'), ('agent', 'Agent')], db_default='server', default='server', help_text="Who runs the tools: the server or the person's browser through the API for the Hub's assistant, or the agent.", max_length=16, verbose_name='mode'),
        ),
    ]
