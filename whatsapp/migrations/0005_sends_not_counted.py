# WhatsApp messages are not counted any more, because Meta bills the business for them: the month's counter (Usage)
# and the month a send took leave the model, and their table and column stay (expand/contract).
#
# The deploy migrates before the tasks of the previous release stop, and they still count a send in the table and write
# its month: the month gets a database default (`db_default`), so a send the new code writes without it is valid. The
# table loses its foreign key to the business: the code no longer knows it, so deleting a business with a row left in
# it would fail. Their DROP TABLE and DROP COLUMN are the contract step, a later release.
#
# Going back forgets the rows of businesses deleted since, or the foreign key would not come back.

from django.db import migrations, models


def forget_the_rows_of_deleted_businesses(apps, schema_editor):
    alias = schema_editor.connection.alias
    Hub = apps.get_model("hubs", "Hub")
    Usage = apps.get_model("whatsapp", "Usage")
    Usage.objects.using(alias).exclude(hub_id__in=Hub.objects.using(alias).values("id")).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('whatsapp', '0004_phone_number_without_business_id'),
    ]

    operations = [
        migrations.AlterField(
            model_name='send',
            name='month',
            field=models.CharField(
                db_default='',
                help_text='The month of the allowance it took, YYYY-MM.',
                max_length=7,
                verbose_name='month',
            ),
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.RemoveField(model_name='send', name='month'),
                migrations.DeleteModel(name='Usage'),
            ],
            database_operations=[
                migrations.AlterField(
                    model_name='usage',
                    name='hub',
                    field=models.ForeignKey(
                        db_constraint=False,
                        on_delete=models.CASCADE,
                        related_name='whatsapp_usage',
                        to='hubs.hub',
                        verbose_name='business',
                    ),
                ),
                migrations.RunPython(migrations.RunPython.noop, forget_the_rows_of_deleted_businesses),
            ],
        ),
    ]
