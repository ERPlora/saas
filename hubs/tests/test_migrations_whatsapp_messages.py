"""``0042_plan_without_whatsapp_messages``: the plans stop counting WhatsApp messages, because Meta bills the business.

The deploy migrates before the tasks of the previous release stop, and they still read the column to stop a send at the
plan's figure: the column stays, with a database default, and only the model forgets it. Its ``DROP COLUMN`` is the
contract step, a later release.

The tests migrate inside the test's transaction (Postgres DDL is transactional), so the rollback restores everything.
"""

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

pytestmark = pytest.mark.django_db

BEFORE = [("hubs", "0041_wholesale_distributor_starts_from_distribution")]
AFTER = [("hubs", "0042_plan_without_whatsapp_messages")]
COLUMN = "whatsapp_messages_per_month"
#: The catalogue's figures of the day this migration runs (``0012``, ``0013``).
FIGURES = {
    "free": 30,
    "starter": 150,
    "standard": 300,
    "payment-test": 150,
    "pro": 500,
    "enterprise": 800,
    "max": 800,
}


def migrate(target):
    """The migrations up to ``target`` and their historical models."""
    with connection.cursor() as cursor:
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
    MigrationExecutor(connection).migrate(target)
    return MigrationExecutor(connection).loader.project_state(target).apps


def column():
    with connection.cursor() as cursor:
        columns = connection.introspection.get_table_description(cursor, "hubs_plan")
    return next((c for c in columns if c.name == COLUMN), None)


def figures() -> dict[str, int]:
    with connection.cursor() as cursor:
        cursor.execute(f"select slug, {COLUMN} from hubs_plan")
        return dict(cursor.fetchall())


@pytest.fixture
def before(plans):
    return migrate(BEFORE)


def test_the_column_stays_with_a_database_default_of_zero(before):
    assert column().default is None

    migrate(AFTER)

    assert column().default == "0"


def test_the_model_no_longer_has_it(before):
    after = migrate(AFTER)

    assert COLUMN not in {field.name for field in after.get_model("hubs", "Plan")._meta.get_fields()}


def test_a_plan_the_new_code_writes_is_valid_without_it(before):
    after = migrate(AFTER)

    after.get_model("hubs", "Plan").objects.create(slug="new-plan", name_en="New", price_monthly=0)

    assert figures()["new-plan"] == 0


def test_what_the_previous_release_reads_is_kept_both_ways(before):
    assert figures() == FIGURES

    migrate(AFTER)
    assert figures() == FIGURES

    back = migrate(BEFORE)
    assert dict(back.get_model("hubs", "Plan").objects.values_list("slug", COLUMN)) == FIGURES
