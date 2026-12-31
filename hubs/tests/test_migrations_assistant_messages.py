"""The assistant messages a month the data migration 0044 gives the paid plans: from Starter up each plan doubles the
one below, ``payment-test`` reads as Starter and Free keeps its 30. A figure moves only while it still reads the one
before: what staff set in the admin is theirs, both ways."""

from importlib import import_module

import pytest
from django.apps import apps as global_apps
from django.core.management import call_command

from hubs.tests.conftest import catalogue_apps
from hubs.tests.data_migrations import CATALOGUE_0013, MESSAGES_0044, _imported_modules, _SchemaEditor, _snapshot

MORE_MESSAGES = "0044_more_assistant_messages"
#: The figures every plan had before 0044: the ones 0012 gave and 0013 seeded.
MESSAGES_BEFORE = {slug: row["assistant_messages_per_month"] for slug, row in CATALOGUE_0013.items()}
#: The figures every plan has after it.
MESSAGES_AFTER = {**MESSAGES_BEFORE, **{slug: row["assistant_messages_per_month"] for slug, row in MESSAGES_0044.items()}}
MOVED = sorted(MESSAGES_0044)
STAFF_FIGURE = 777


def _more_messages():
    return import_module(f"hubs.migrations.{MORE_MESSAGES}")


def _forward():
    _more_messages().give_more_assistant_messages(global_apps, _SchemaEditor())


def _backward():
    _more_messages().give_back_the_messages_before(global_apps, _SchemaEditor())


def _messages_of(Plan) -> dict[str, int]:
    return {plan.slug: plan.assistant_messages_per_month for plan in Plan.objects.all()}


def test_free_is_the_only_plan_left_as_it_was():
    assert set(MESSAGES_BEFORE) - set(MOVED) == {"free"}
    assert MESSAGES_AFTER["free"] == MESSAGES_BEFORE["free"] == 30


@pytest.mark.django_db
class TestThePaidPlansGetMoreAssistantMessages:
    @pytest.fixture
    def plans_before(self, plans):
        from hubs.models import Plan

        for slug, messages in MESSAGES_BEFORE.items():
            Plan.objects.filter(slug=slug).update(assistant_messages_per_month=messages)
        return Plan

    def test_each_paid_plan_gets_its_new_figure_and_free_keeps_its_30(self, plans_before):
        _forward()

        assert _messages_of(plans_before) == MESSAGES_AFTER

    def test_nothing_but_the_messages_moves(self, plans_before):
        before = _snapshot(plans_before)

        _forward()

        after = _snapshot(plans_before)
        assert after == {
            slug: {**row, "assistant_messages_per_month": MESSAGES_AFTER[slug]} for slug, row in before.items()
        }

    @pytest.mark.parametrize("slug", MOVED)
    def test_a_figure_staff_set_is_theirs(self, plans_before, slug):
        plans_before.objects.filter(slug=slug).update(assistant_messages_per_month=STAFF_FIGURE)

        _forward()

        assert _messages_of(plans_before) == {**MESSAGES_AFTER, slug: STAFF_FIGURE}

    def test_reversing_gives_back_the_figures_before(self, plans_before):
        _forward()
        _backward()

        assert _messages_of(plans_before) == MESSAGES_BEFORE

    @pytest.mark.parametrize("slug", MOVED)
    def test_reversing_keeps_what_staff_set_after_it(self, plans_before, slug):
        _forward()
        plans_before.objects.filter(slug=slug).update(assistant_messages_per_month=STAFF_FIGURE)

        _backward()

        assert _messages_of(plans_before) == {**MESSAGES_BEFORE, slug: STAFF_FIGURE}

    def test_it_is_idempotent_and_survives_a_database_without_the_rows(self, plans_before):
        _forward()
        _forward()
        assert _messages_of(plans_before) == MESSAGES_AFTER

        plans_before.objects.all().delete()
        for _ in range(2):
            _forward()
            _backward()

        assert not plans_before.objects.exists()

    def test_the_catalogue_the_migrations_leave_carries_the_new_figures(self):
        from hubs.models import Plan

        assert _messages_of(Plan) == MESSAGES_AFTER


def test_it_is_frozen_and_reads_nothing_of_the_code():
    messages = _more_messages().MESSAGES

    assert [name for name in _imported_modules(_more_messages()) if name.startswith("hubs")] == []
    assert {slug: before for slug, (before, _) in messages.items()} == {slug: MESSAGES_BEFORE[slug] for slug in MOVED}
    assert {slug: new for slug, (_, new) in messages.items()} == {slug: MESSAGES_AFTER[slug] for slug in MOVED}


@pytest.mark.django_db
def test_hubs_migrates_back_before_0044_and_forward_again():
    """``migrate hubs 0043`` and back: the plans read the figures before, then the new ones."""
    Plan = catalogue_apps().get_model("hubs", "Plan")

    call_command("migrate", "hubs", "0043", verbosity=0)
    assert _messages_of(Plan) == MESSAGES_BEFORE

    call_command("migrate", "hubs", verbosity=0)
    assert _messages_of(Plan) == MESSAGES_AFTER
