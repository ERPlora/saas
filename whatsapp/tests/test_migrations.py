"""``0005_sends_not_counted``: WhatsApp messages are not counted any more, because Meta bills the business for them.

The deploy migrates before the tasks of the previous release stop, and they still count a send in the month's counter
and write the month it took: the table and the column stay, and only the model forgets them. The column gets a
database default; the table loses its foreign key to the business. Their ``DROP`` is the contract step, a later release.

The tests migrate inside the test's transaction (Postgres DDL is transactional), so the rollback restores everything.
"""

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

pytestmark = pytest.mark.django_db

BEFORE = [("whatsapp", "0004_phone_number_without_business_id")]
AFTER = [("whatsapp", "0005_sends_not_counted")]


def migrate(target):
    """The migrations up to ``target`` and their historical models."""
    with connection.cursor() as cursor:
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
    MigrationExecutor(connection).migrate(target)
    return MigrationExecutor(connection).loader.project_state(target).apps


def month_default():
    with connection.cursor() as cursor:
        columns = connection.introspection.get_table_description(cursor, "whatsapp_send")
    return next(c.default for c in columns if c.name == "month")


def usage_foreign_keys() -> list[str]:
    with connection.cursor() as cursor:
        constraints = connection.introspection.get_constraints(cursor, "whatsapp_usage")
    return [name for name, constraint in constraints.items() if constraint["foreign_key"]]


@pytest.fixture
def before(whatsapp_on, business):
    return migrate(BEFORE)


def test_the_month_of_a_send_stays_with_a_database_default(before):
    migrate(AFTER)

    assert month_default() == "''::character varying"


def test_the_counter_stays_without_its_foreign_key_to_the_business(before):
    assert usage_foreign_keys()

    migrate(AFTER)

    assert usage_foreign_keys() == []


def test_the_model_no_longer_has_them(before):
    after = migrate(AFTER)

    assert "month" not in {field.name for field in after.get_model("whatsapp", "Send")._meta.get_fields()}
    with pytest.raises(LookupError):
        after.get_model("whatsapp", "Usage")


def test_a_send_the_new_code_writes_is_valid_without_its_month(before, business):
    after = migrate(AFTER)

    after.get_model("whatsapp", "Send").objects.create(hub_id=business.pk, idempotency_key="k-1")

    with connection.cursor() as cursor:
        cursor.execute("select month from whatsapp_send where idempotency_key = 'k-1'")
        assert cursor.fetchone() == ("",)


def test_the_way_back_keeps_what_was_counted_and_forgets_the_rows_of_deleted_businesses(before, business):
    Usage = before.get_model("whatsapp", "Usage")
    Usage.objects.create(hub_id=business.pk, month="2026-12", used=7)
    migrate(AFTER)
    with connection.cursor() as cursor:
        cursor.execute(
            "insert into whatsapp_usage (id, hub_id, month, used, updated_at)"
            " values (gen_random_uuid(), gen_random_uuid(), '2026-12', 3, now())"
        )

    back = migrate(BEFORE)

    assert list(back.get_model("whatsapp", "Usage").objects.values_list("hub_id", "used")) == [(business.pk, 7)]
    assert usage_foreign_keys()
