"""The usage of the assistant no longer counts dictations and characters read aloud: the browser recognizes what is
spoken and the device reads the answers, so no server hears a voice.
"""

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('assistant', '0015_claude_sees_images'),
    ]

    operations = [
        migrations.RemoveField(
            model_name='assistantusage',
            name='speech_characters',
        ),
        migrations.RemoveField(
            model_name='assistantusage',
            name='transcriptions',
        ),
    ]
