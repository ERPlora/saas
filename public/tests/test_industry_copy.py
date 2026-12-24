"""The copy of ``/industries/<slug>/`` (``public/industry_copy.py``), written from a business type, its apps and the
entry plan, without a request."""

from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace

import pytest
from django.utils import translation

from public.industry_copy import _answer, _headline, _lead, _offer, _subject, faq_items, how_apps_turn_on

FREE_PLAN = SimpleNamespace(name="Free", price_monthly=Decimal("0"))
PAID_PLAN = SimpleNamespace(name="Basic", price_monthly=Decimal("29.99"))


def _apps(*ids: str) -> list[dict[str, str]]:
    return [{"id": app_id, "name": app_id.title()} for app_id in ids]


@pytest.fixture(autouse=True)
def english():
    with translation.override("en"):
        yield


def test_a_type_is_named_by_its_phrase_and_without_one_it_is_a_business():
    assert _subject(SimpleNamespace(phrase="hair salon")) == "hair salon"
    assert _subject(SimpleNamespace(phrase="")) == "business"


@pytest.mark.parametrize(
    ("app_ids", "expected"),
    [
        ((), "point_of_sale"),
        (("sale", "appointment"), "appointments"),
        (("sale", "table"), "tables"),
        (("sale", "inventory"), "point_of_sale"),
        (("invoice", "appointment"), "erp"),
    ],
)
def test_the_offer_follows_the_apps_made_for_the_type(app_ids, expected):
    assert _offer(_apps(*app_ids)) == expected


@pytest.mark.parametrize(
    ("chosen", "expected"),
    [
        ("appointments", "Appointment and POS software for your bar"),
        ("erp", "ERP software for your bar"),
        ("tables", "POS and ERP software for your bar"),
        ("point_of_sale", "POS and ERP software for your bar"),
    ],
)
def test_the_headline_is_the_buyers_question_for_the_offer(chosen, expected):
    assert _headline("bar", chosen) == expected


def test_the_lead_drops_the_count_without_a_catalogue_and_the_price_without_a_plan():
    first = _answer("bar", "tables")

    bare = _lead(first, 0, None)

    assert bare.startswith(first)
    assert "in the catalogue" not in bare
    assert "Plans start at" not in bare


def test_the_lead_states_the_catalogue_size_and_the_entry_price():
    full = _lead(_answer("bar", "tables"), 12, PAID_PLAN)

    assert "12 in the catalogue" in full
    assert "Plans start at" in full


def test_a_free_entry_plan_is_announced_as_free_in_the_lead():
    assert "The Free plan is free and permanent, with no card." in _lead(_answer("bar", "tables"), 3, FREE_PLAN)


def test_the_faq_answers_fit_price_verifactu_start_devices_and_change_in_that_order():
    keys = [item["key"] for item in faq_items("bar", _apps("sale", "table"), PAID_PLAN)]

    assert keys == ["fit", "price", "verifactu", "start", "devices", "change"]


def test_without_a_plan_the_faq_asks_nothing_about_the_price():
    keys = [item["key"] for item in faq_items("bar", [], None)]

    assert keys == ["fit", "verifactu", "start", "devices", "change"]


def test_the_start_answer_ends_by_saying_how_apps_turn_on():
    start = next(item for item in faq_items("bar", _apps("sale"), PAID_PLAN) if item["key"] == "start")

    assert start["answer"].endswith(how_apps_turn_on())
