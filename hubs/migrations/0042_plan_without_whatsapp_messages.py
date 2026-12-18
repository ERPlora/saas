# The plans stop counting WhatsApp messages, because Meta bills the business for them: the field leaves the model and
# its column stays (expand/contract).
#
# The deploy migrates before the tasks of the previous release stop, and they still read the column to stop a send at
# the plan's figure: it keeps its data and gets a database default (`db_default`), so a plan the new code writes
# without it is valid. Its DROP COLUMN is the contract step, a later release.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('hubs', '0041_wholesale_distributor_starts_from_distribution'),
    ]

    operations = [
        migrations.AlterField(
            model_name='plan',
            name='whatsapp_messages_per_month',
            field=models.PositiveIntegerField(
                default=0,
                db_default=0,
                help_text='WhatsApp messages a business may send each month (0 = none).',
                verbose_name='WhatsApp messages a month',
            ),
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.RemoveField(model_name='plan', name='whatsapp_messages_per_month'),
            ],
        ),
    ]
