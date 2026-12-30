"""The agent's own quota on each plan, ``Plan.agent_replies_per_month``, and the figures migration 0047 gives it: Free
has no agent (0), Starter and Pro the 1,000 tier, Standard and Enterprise the 2,000 one, Max the 5,000 one and
``payment-test`` reads as Starter. The column is new, so a row already there reads 0 until the migration gives the
plans of the catalogue their figure; a plan staff added keeps 0 (HUBS-F41)."""

from decimal import Decimal
from importlib import import_module

import pytest
from django.apps import apps as global_apps
from django.core.management import call_command
from django.db import connection

from hubs.tests.conftest import catalogue_apps
from hubs.tests.data_migrations import _imported_modules, _SchemaEditor

AGENT_REPLIES = "0047_plan_agent_replies_per_month"
BEFORE = "0046_business_types_say_what_the_apps_do"
#: What every plan of the catalogue has after 0047.
REPLIES_0047 = {
    "free": 0,
    "starter": 1000,
    "standard": 2000,
    "pro": 1000,
    "enterprise": 2000,
    "max": 5000,
    "payment-test": 1000,
}


def _agent_replies():
    return import_module(f"hubs.migrations.{AGENT_REPLIES}")


def _forward():
    _agent_replies().give_agent_replies(global_apps, _SchemaEditor())


def _replies_of(Plan) -> dict[str, int]:
    return dict(Plan.objects.order_by("slug").values_list("slug", "agent_replies_per_month"))


@pytest.mark.django_db
class TestEachPlanGetsItsAgentReplies:
    @pytest.fixture
    def catalogue_without_replies(self, plans):
        from hubs.models import Plan

        Plan.objects.update(agent_replies_per_month=0)
        return Plan

    def test_each_plan_gets_its_figure_and_free_none(self, catalogue_without_replies):
        _forward()

        assert _replies_of(catalogue_without_replies) == REPLIES_0047

    def test_nothing_but_the_agent_replies_moves(self, catalogue_without_replies):
        fields = [field.name for field in catalogue_without_replies._meta.concrete_fields if field.name != "updated_at"]
        before = {plan.slug: {name: getattr(plan, name) for name in fields} for plan in catalogue_without_replies.objects.all()}

        _forward()

        after = {plan.slug: {name: getattr(plan, name) for name in fields} for plan in catalogue_without_replies.objects.all()}
        assert after == {slug: {**row, "agent_replies_per_month": REPLIES_0047[slug]} for slug, row in before.items()}

    def test_a_plan_staff_added_is_left_without_an_agent(self, catalogue_without_replies):
        catalogue_without_replies.objects.create(slug="staff-plan", name_en="Staff plan", price_monthly=Decimal("9.99"))

        _forward()

        assert catalogue_without_replies.objects.get(slug="staff-plan").agent_replies_per_month == 0

    def test_it_is_idempotent_and_survives_a_database_without_the_rows(self, catalogue_without_replies):
        _forward()
        _forward()
        assert _replies_of(catalogue_without_replies) == REPLIES_0047

        catalogue_without_replies.objects.all().delete()
        _forward()

        assert not catalogue_without_replies.objects.exists()

    def test_the_catalogue_the_migrations_leave_carries_its_figures(self):
        from hubs.models import Plan

        assert _replies_of(Plan) == REPLIES_0047

    def test_putting_the_catalogue_back_gives_the_figures_again(self):
        """A transactional test starts from a flushed database: ``put_the_catalogue_back`` runs this migration too."""
        from hubs.models import Plan
        from hubs.tests.conftest import put_the_catalogue_back

        Plan.objects.all().delete()
        put_the_catalogue_back()

        assert _replies_of(Plan) == REPLIES_0047


def test_it_is_frozen_and_reads_nothing_of_the_code():
    module = _agent_replies()

    assert [name for name in _imported_modules(module) if name.startswith("hubs")] == []
    assert {slug: replies for slug, replies in module.AGENT_REPLIES.items() if replies} == {
        slug: replies for slug, replies in REPLIES_0047.items() if replies
    }


@pytest.mark.django_db
def test_hubs_migrates_back_before_the_agent_replies_and_forward_again():
    """``migrate hubs 0046`` and back: the column goes and comes back with the figure of each plan, and a row written
    without it, as the code before the column writes, gets the database's 0 (no agent)."""
    from hubs.models import Plan

    call_command("migrate", "hubs", BEFORE, verbosity=0)
    with connection.cursor() as cursor:
        columns = {column.name for column in connection.introspection.get_table_description(cursor, "hubs_plan")}
    assert "agent_replies_per_month" not in columns

    call_command("migrate", "hubs", verbosity=0)
    catalogue_apps().get_model("hubs", "Plan").objects.create(slug="old-code", name_en="Old", price_monthly=0)

    assert _replies_of(Plan) == {**REPLIES_0047, "old-code": 0}
