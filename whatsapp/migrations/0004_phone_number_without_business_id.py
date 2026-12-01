# Meta's window, opened without Facebook's SDK, never says the business portfolio: door 11 asks Meta for the account
# and the number only, so the field leaves the model and its column stays (expand/contract).
#
# The deploy migrates before the tasks of the previous release stop, and they still read and write the column: it
# keeps its data and gets a database default (`db_default`), so a row the new code writes without it is valid. Its
# DROP COLUMN is the contract step, a later release.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('whatsapp', '0003_usage_cap_announced_usage'),
    ]

    operations = [
        migrations.AlterField(
            model_name='phonenumber',
            name='business_id',
            field=models.CharField(
                blank=True, default='', db_default='', max_length=50, verbose_name='Meta business portfolio'
            ),
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.RemoveField(model_name='phonenumber', name='business_id'),
            ],
        ),
    ]
