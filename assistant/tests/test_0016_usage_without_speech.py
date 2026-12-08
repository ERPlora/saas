"""``0016_usage_without_speech``: the usage of the assistant stops counting dictations and characters read aloud.

The deploy migrates before the tasks of the previous release stop, and they still read and write the two columns: the
columns stay, with a database default, and only the model forgets them. Their ``DROP COLUMN`` is the contract step, a
later release.

The tests migrate inside the test's transaction (Postgres DDL is transactional), so the rollback restores everything.
"""

import pytest
from django.db import connection
from django.db.migrations.loader import MigrationLoader
from django.utils import timezone

from assistant.tests.conftest import migrate, table_columns

pytestmark = pytest.mark.django_db

BEFORE = [("assistant", "0015_claude_sees_images")]
AFTER = [("assistant", "0016_usage_without_speech")]
COLUMNS = ("transcriptions", "speech_characters")
TABLE = "assistant_assistantusage"


@pytest.fixture
def before():
    """The state before 0016, as production has it: the columns with no database default.

    Migrating back from the head goes through 0017, whose reverse gives the columns a default of zero that the
    previous state never had, so the fixture takes it away again.
    """
    apps = migrate(BEFORE)
    with connection.cursor() as cursor:
        for name in COLUMNS:
            cursor.execute(f"ALTER TABLE {TABLE} ALTER COLUMN {name} DROP DEFAULT")
    return apps


def model_fields(apps):
    return {field.name for field in apps.get_model("assistant", "AssistantUsage")._meta.get_fields()}


def row_of(apps, **speech):
    user = apps.get_model("accounts", "User").objects.create(email=f"{len(speech)}@example.com")
    return apps.get_model("assistant", "AssistantUsage").objects.create(
        user_id=user.pk, month=timezone.now().date().replace(day=1), messages=3, **speech
    )


def test_before_the_migration_the_columns_have_no_database_default(before):
    columns = table_columns(TABLE)

    assert all(columns[name].default is None for name in COLUMNS)


def test_the_two_columns_stay_and_get_a_database_default_of_zero(before):
    migrate(AFTER)

    columns = table_columns(TABLE)
    assert set(COLUMNS) <= set(columns)
    assert all(columns[name].default == "0" for name in COLUMNS)


def test_the_model_no_longer_has_them(before):
    after = migrate(AFTER)

    assert not set(COLUMNS) & model_fields(after)


def test_a_row_the_new_code_writes_is_valid_without_them(before):
    after = migrate(AFTER)

    row = row_of(after)

    with connection.cursor() as cursor:
        cursor.execute(f"select transcriptions, speech_characters from {TABLE} where id = %s", [row.pk])
        assert cursor.fetchone() == (0, 0)


def test_what_the_previous_release_counted_is_kept(before):
    row_of(before, transcriptions=7, speech_characters=900)

    migrate(AFTER)

    with connection.cursor() as cursor:
        cursor.execute(f"select transcriptions, speech_characters from {TABLE} where messages = 3")
        assert cursor.fetchone() == (7, 900)


def test_the_way_back_gives_the_model_its_two_fields_again_with_what_was_counted(before):
    row_of(before, transcriptions=7, speech_characters=900)
    migrate(AFTER)

    back = migrate(BEFORE)

    kept = back.get_model("assistant", "AssistantUsage").objects.get(messages=3)
    assert (kept.transcriptions, kept.speech_characters) == (7, 900)


def test_every_operation_can_be_reversed():
    migration = MigrationLoader(None, ignore_no_migrations=True).disk_migrations[AFTER[0]]

    assert all(operation.reversible for operation in migration.operations)
