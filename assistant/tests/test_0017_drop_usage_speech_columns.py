"""``0017_drop_usage_speech_columns``: the two columns that counted dictations and characters read aloud leave the table.

Nothing reads or writes them any more, so their data is not kept. Going back re-creates both as they were: the same
type, no nulls, a default of zero and the CHECK that keeps them positive.

The tests migrate inside the test's transaction (Postgres DDL is transactional), so the rollback restores everything.
"""

import pytest
from django.db import connection
from django.utils import timezone

from assistant.tests.conftest import migrate, table_columns

pytestmark = pytest.mark.django_db

BEFORE = [("assistant", "0016_usage_without_speech")]
AFTER = [("assistant", "0017_drop_usage_speech_columns")]
COLUMNS = ("transcriptions", "speech_characters")
TABLE = "assistant_assistantusage"


@pytest.fixture
def before():
    return migrate(BEFORE)


def column_types_and_nulls():
    """Each column's type and whether it accepts nulls, as the information schema reports them."""
    with connection.cursor() as cursor:
        cursor.execute(
            "select column_name, data_type, is_nullable from information_schema.columns where table_name = %s",
            [TABLE],
        )
        return {name: (data_type, is_nullable) for name, data_type, is_nullable in cursor.fetchall()}


def check_definitions():
    """The definitions of the CHECK constraints on the usage table."""
    with connection.cursor() as cursor:
        cursor.execute(
            "select pg_get_constraintdef(oid) from pg_constraint where conrelid = %s::regclass and contype = 'c'",
            [TABLE],
        )
        return {definition for (definition,) in cursor.fetchall()}


def add_usage_row(apps):
    user = apps.get_model("accounts", "User").objects.create(email="usage@example.com")
    apps.get_model("assistant", "AssistantUsage").objects.create(
        user_id=user.pk, month=timezone.now().date().replace(day=1), messages=3
    )


def test_the_two_columns_leave_the_table(before):
    assert set(COLUMNS) <= set(table_columns(TABLE))

    migrate(AFTER)

    assert not set(COLUMNS) & set(table_columns(TABLE))


def test_the_rest_of_the_usage_keeps_its_rows(before):
    add_usage_row(before)

    after = migrate(AFTER)

    assert after.get_model("assistant", "AssistantUsage").objects.get().messages == 3


def test_the_way_back_re_creates_both_columns_as_they_were(before):
    migrate(AFTER)

    migrate(BEFORE)

    columns = table_columns(TABLE)
    assert {name: columns[name].default for name in COLUMNS} == {name: "0" for name in COLUMNS}

    types_and_nulls = column_types_and_nulls()
    assert {name: types_and_nulls[name] for name in COLUMNS} == {
        "transcriptions": ("integer", "NO"),
        "speech_characters": ("bigint", "NO"),
    }

    checks = {definition for definition in check_definitions() if any(name in definition for name in COLUMNS)}
    assert checks == {"CHECK ((transcriptions >= 0))", "CHECK ((speech_characters >= 0))"}
