"""The usage of the assistant no longer counts dictations and characters read aloud: the browser recognizes what is
spoken and the device reads the answers, so no server hears a voice.

The deploy migrates before the tasks of the previous release stop, and they still read and write the two columns: each
keeps its data and gets a database default (``db_default``), so a row the new code writes without it is valid. Their
DROP COLUMN is the contract step, a later release.
"""

from django.db import migrations, models

USAGE = "assistantusage"


class Migration(migrations.Migration):

    dependencies = [
        ('assistant', '0015_claude_sees_images'),
    ]

    operations = [
        migrations.AlterField(
            model_name=USAGE,
            name='speech_characters',
            field=models.PositiveBigIntegerField(default=0, db_default=0, verbose_name='characters read aloud'),
        ),
        migrations.AlterField(
            model_name=USAGE,
            name='transcriptions',
            field=models.PositiveIntegerField(default=0, db_default=0, verbose_name='dictations'),
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.RemoveField(model_name=USAGE, name='speech_characters'),
                migrations.RemoveField(model_name=USAGE, name='transcriptions'),
            ],
        ),
    ]
