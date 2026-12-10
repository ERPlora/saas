"""The migrations of billing are reversible, seed today's tax data and match the models.

The round trip runs inside the test's transaction (Postgres DDL is transactional), so it leaves the
test database as it found it.
"""

import pytest
from django.core.management import call_command
from django.db import connection
from django.db.migrations.loader import MigrationLoader

BILLING_TABLES = {
    "billing_taxcategory",
    "billing_taxrule",
    "billing_fiscalpolicy",
    "billing_companyconfig",
    "billing_vatcheck",
}


def _tables():
    return set(connection.introspection.table_names())


def test_every_operation_of_billing_can_be_reversed():
    loader = MigrationLoader(None, ignore_no_migrations=True)
    migrations = [
        migration
        for (app, _), migration in loader.disk_migrations.items()
        if app == "billing"
    ]

    assert migrations
    assert all(
        operation.reversible
        for migration in migrations
        for operation in migration.operations
    )


@pytest.mark.django_db
def test_billing_migrates_to_zero_and_back_with_its_data():
    from billing.models import CompanyConfig, TaxRule

    call_command("migrate", "billing", "zero", verbosity=0)
    assert _tables().isdisjoint(BILLING_TABLES)

    _immediately()
    call_command("migrate", "billing", verbosity=0)
    assert BILLING_TABLES <= _tables()
    assert TaxRule.objects.filter(country_code="ES", region_code="").exists()
    assert CompanyConfig.objects.get().tax_id == "B27593136"


@pytest.mark.django_db
def test_the_models_and_the_migrations_agree():
    """``makemigrations --check`` exits non-zero when a model changed without its migration."""
    call_command("makemigrations", "billing", "--check", "--dry-run", verbosity=0)


def test_the_seed_migration_carries_its_own_data():
    """A migration describes a date: it cannot change meaning the day ``billing/seed.py`` changes."""
    import ast
    from pathlib import Path

    from django.conf import settings

    source = (Path(settings.BASE_DIR) / "billing" / "migrations" / "0002_seed_tax_data.py").read_text(encoding="utf-8")
    imported = {
        node.module for node in ast.walk(ast.parse(source)) if isinstance(node, ast.ImportFrom) and node.module
    } | {alias.name for node in ast.walk(ast.parse(source)) if isinstance(node, ast.Import) for alias in node.names}

    assert not {name for name in imported if name.startswith("billing")}


@pytest.mark.django_db
def test_the_spanish_regime_values_become_english_and_back():
    from billing.models import CompanyConfig

    call_command("migrate", "billing", "0002", verbosity=0)
    CompanyConfig.objects.update(vat_regime="recargo")

    call_command("migrate", "billing", verbosity=0)
    assert CompanyConfig.objects.values_list("vat_regime", flat=True).get() == "equivalence_surcharge"

    call_command("migrate", "billing", "0002", verbosity=0)
    assert CompanyConfig.objects.values_list("vat_regime", flat=True).get() == "recargo"
    call_command("migrate", "billing", verbosity=0)


def _immediately():
    """Rows written by the test fire their foreign keys now, so the migration may alter their tables."""
    with connection.cursor() as cursor:
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")


@pytest.mark.django_db
def test_going_back_before_discounts_is_refused_while_a_code_gives_one():
    from billing.models import Discount, PromoCode

    given = Discount.objects.create(name="Testers", percent_off=100, duration="repeating", duration_in_months=6)
    PromoCode.objects.create(code="testers", discount=given)
    _immediately()

    with pytest.raises(RuntimeError, match="give a discount"):
        call_command("migrate", "billing", "0011", verbosity=0)

    # Going back undid the migrations after 0012 before 0012 refused: the row is read without their columns.
    assert PromoCode.objects.values_list("code", "discount").get() == ("testers", given.pk)


@pytest.mark.django_db
def test_without_codes_of_a_discount_the_trial_codes_go_back_and_forth():
    from billing.models import PromoCode

    PromoCode.objects.create(code="canary", trial_days=30)
    _immediately()

    call_command("migrate", "billing", "0011", verbosity=0)
    with connection.cursor() as cursor:
        cursor.execute("SELECT code, trial_days FROM billing_promocode")
        assert cursor.fetchall() == [("canary", 30)]
        columns = {column.name for column in connection.introspection.get_table_description(cursor, "billing_promocode")}
    assert "discount_id" not in columns

    call_command("migrate", "billing", verbosity=0)
    assert PromoCode.objects.values_list("code", "trial_days", "discount").get() == ("canary", 30, None)


def _insert_without(table: str, new_columns: set[str], source_id, **replaced) -> None:
    """A copy of row ``source_id`` written as the code before ``new_columns`` writes it: every other column, with a
    new id (and ``replaced`` values), so the database fills the new ones."""
    with connection.cursor() as cursor:
        columns = [
            column.name
            for column in connection.introspection.get_table_description(cursor, table)
            if column.name not in new_columns | {"id"} | set(replaced)
        ]
        names = ", ".join(["id", *replaced, *columns])
        values = ", ".join(["gen_random_uuid()", *(["%s"] * len(replaced)), *columns])
        cursor.execute(
            f"INSERT INTO {table} ({names}) SELECT {values} FROM {table} WHERE id = %s",
            [*replaced.values(), source_id],
        )


@pytest.mark.django_db
def test_rows_the_code_before_discounts_writes_still_go_in(shop):
    """During a deploy the previous release still records invoices and promo codes used: its INSERTs carry none of
    the new columns, and the database fills them (``db_default``) instead of refusing the row."""
    from billing.models import Invoice, InvoiceLine, PromoCode, PromoRedemption

    invoice = Invoice.objects.create(stripe_invoice_id="in_old", business_name="Old", net_cents=100, total_cents=100)
    line = InvoiceLine.objects.create(invoice=invoice, position=1, net_cents=100, total_cents=100)
    used = PromoRedemption.objects.create(promo=PromoCode.objects.create(code="old", trial_days=30), hub=shop)
    other = PromoCode.objects.create(code="older", trial_days=30)

    _insert_without("billing_invoiceline", {"discount_cents"}, line.id, position=2)
    _insert_without("billing_promoredemption", {"stripe_subscription_id", "discount_ends_at"}, used.id, promo_id=other.id)

    assert InvoiceLine.objects.get(invoice=invoice, position=2).discount_cents == 0
    assert PromoRedemption.objects.get(promo=other).stripe_subscription_id == ""
