"""The agent's own policy and rows of usage: how hard its model thinks for a normal reply and for a deep one, on each
policy (the middle and the high effort to start with; the database default keeps valid the row the previous release
writes during the deploy), and the mode ``agent`` of the rows of usage, apart from the assistant's ``server`` and
``browser``. Going back drops the two columns and leaves the agent's rows of usage as they are."""

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('assistant', '0019_model_reasoning'),
    ]

    operations = [
        migrations.AddField(
            model_name='airoutingpolicy',
            name='deep_effort',
            field=models.CharField(choices=[('low', 'Low'), ('medium', 'Medium'), ('high', 'High')], db_default='high', default='high', max_length=8, verbose_name='reasoning in Deep'),
        ),
        migrations.AddField(
            model_name='airoutingpolicy',
            name='normal_effort',
            field=models.CharField(choices=[('low', 'Low'), ('medium', 'Medium'), ('high', 'High')], db_default='medium', default='medium', max_length=8, verbose_name='reasoning in Normal'),
        ),
        migrations.AlterField(
            model_name='assistantusage',
            name='mode',
            field=models.CharField(choices=[('server', 'Server'), ('browser', 'API'), ('agent', 'Agent')], db_default='server', default='server', help_text="Who runs the tools: the server or the person's browser through the API for the Hub's assistant, or the agent.", max_length=16, verbose_name='mode'),
        ),
    ]
