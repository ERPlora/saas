"""``0017_drop_usage_speech_columns``: the two columns that counted dictations and characters read aloud leave the table.

Nothing reads or writes them any more, so their data is not kept. Going back re-creates both with a default of zero.

The tests migrate inside the test's transaction (Postgres DDL is transactional), so the rollback restores everything.
"""

import pytest
from django.db import connection
from django.utils import timezone

from assistant.tests.conftest import migrate

pytestmark = pytest.mark.django_db

BEFORE = [("assistant", "0016_usage_without_speech")]
AFTER = [("assistant", "0017_drop_usage_speech_columns")]
COLUMNS = ("transcriptions", "speech_characters")
TABLE = "assistant_assistantusage"


@pytest.fixture
def before():
    return migrate(BEFORE)


def table_columns():
    with connection.cursor() as cursor:
        return {column.name: column for column in connection.introspection.get_table_description(cursor, TABLE)}


def add_usage_row(apps):
    user = apps.get_model("accounts", "User").objects.create(email="usage@example.com")
    apps.get_model("assistant", "AssistantUsage").objects.create(
        user_id=user.pk, month=timezone.now().date().replace(day=1), messages=3
    )


def test_the_two_columns_leave_the_table(before):
    assert set(COLUMNS) <= set(table_columns())

    migrate(AFTER)

    assert not set(COLUMNS) & set(table_columns())


def test_the_rest_of_the_usage_keeps_its_rows(before):
    add_usage_row(before)

    after = migrate(AFTER)

    assert after.get_model("assistant", "AssistantUsage").objects.get().messages == 3


def test_the_way_back_re_creates_both_columns_with_a_default_of_zero(before):
    migrate(AFTER)

    migrate(BEFORE)

    columns = table_columns()
    assert set(COLUMNS) <= set(columns)
    assert all(columns[name].default == "0" for name in COLUMNS)
