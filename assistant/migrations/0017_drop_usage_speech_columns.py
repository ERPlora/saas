"""Drop the two usage columns that counted dictations and characters read aloud.

Migration 0016 already removed both fields from the model; this one removes the columns from the table. Going back
re-creates them with a default of zero, so the migration can be reversed.
"""

from django.db import migrations

TABLE = "assistant_assistantusage"


class Migration(migrations.Migration):

    dependencies = [
        ("assistant", "0016_usage_without_speech"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunSQL(
                    sql=[
                        f"ALTER TABLE {TABLE} DROP COLUMN transcriptions",
                        f"ALTER TABLE {TABLE} DROP COLUMN speech_characters",
                    ],
                    reverse_sql=[
                        f"ALTER TABLE {TABLE} ADD COLUMN transcriptions integer DEFAULT 0 NOT NULL "
                        "CHECK (transcriptions >= 0)",
                        f"ALTER TABLE {TABLE} ADD COLUMN speech_characters bigint DEFAULT 0 NOT NULL "
                        "CHECK (speech_characters >= 0)",
                    ],
                ),
            ],
            state_operations=[],
        ),
    ]
