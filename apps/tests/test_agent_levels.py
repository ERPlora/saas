"""The agent's capacity levels: the replies a month a business buys apart from its plan, sold as paid modules.

A level is a ``Module`` row with ``agent_replies_per_month`` above 0. It is not an app of the Hub's catalog, so neither
``Module.clean()`` nor the database check ``apps.E001`` asks the catalog for it. The migrations leave the two levels
sold apart (5,000 and 10,000 replies; the 1,000 and 2,000 of the plans come with them) off sale and without Stripe:
staff paste their Stripe prices in the admin and put them on sale, as with any module.
"""

from unittest import mock

import pytest
from django.core.exceptions import ValidationError
from django.db.migrations.recorder import MigrationRecorder

from apps.checks import check_module_slugs
from apps.models import Module

pytestmark = pytest.mark.django_db


def test_an_app_module_gives_no_agent_replies():
    assert Module().agent_replies_per_month == 0


def test_a_level_of_the_agent_is_not_an_app_of_the_catalog():
    """No app «agent_20000» was registered by the Hub, and the level is still valid."""
    Module(slug="agent_20000", agent_replies_per_month=20000).full_clean()


def test_a_slug_outside_the_catalog_is_still_refused_for_an_app_module():
    with pytest.raises(ValidationError) as error:
        Module(slug="agent_20000").full_clean()

    assert [item.code for item in error.value.error_dict["slug"]] == ["unknown_app"]


def test_e001_leaves_out_the_levels_of_the_agent():
    Module.objects.create(slug="agent_20000", agent_replies_per_month=20000)

    assert check_module_slugs(app_configs=None, databases=["default"]) == []


def test_e001_still_reports_an_app_module_without_its_app():
    Module.objects.create(slug="agent_20000", agent_replies_per_month=20000)
    Module.objects.create(slug="ghost")

    errors = check_module_slugs(app_configs=None, databases=["default"])

    assert [error.id for error in errors] == ["apps.E001"]
    assert "ghost" in errors[0].msg
    assert "agent_20000" not in errors[0].msg


def test_e001_waits_for_the_column_of_the_levels():
    """``migrate`` runs the check on a database that has the modules but not yet the column it filters by."""
    Module.objects.create(slug="ghost")

    with mock.patch.object(MigrationRecorder, "applied_migrations", return_value={("apps", "0002_module"): None}):
        assert check_module_slugs(app_configs=None, databases=["default"]) == []


def test_the_levels_sold_apart_are_born_off_sale_and_without_stripe():
    """Net prices in cents, the annual one ten months: what staff create in Stripe before putting them on sale."""
    levels = Module.objects.filter(agent_replies_per_month__gt=0).order_by("agent_replies_per_month")

    assert [
        (
            level.slug,
            level.agent_replies_per_month,
            level.price_monthly_cents,
            level.price_annual_cents,
            level.is_active,
            level.stripe_product_id,
            level.stripe_price_id_monthly,
            level.stripe_price_id_annual,
        )
        for level in levels
    ] == [
        ("agent_5000", 5000, 7999, 79990, False, "", "", ""),
        ("agent_10000", 10000, 14999, 149990, False, "", "", ""),
    ]
