"""The order of a list a person sorts by one of its columns (``base/ordering.py``)."""

import typing

import pytest
from django.db.models import F
from django.db.models.functions import Lower

from base.ordering import order_for, sorts


def test_the_sorts_of_a_list_are_each_column_both_ways_and_nothing_else():
    assert typing.get_args(sorts("name", "date")) == ("name", "-name", "date", "-date")


def test_an_ascending_sort_closes_with_the_id_ascending_and_the_empty_values_last():
    assert order_for("name", {"name": ("hub__name",)}) == [
        F("hub__name").asc(nulls_last=True),
        F("id").asc(nulls_last=True),
    ]


def test_a_leading_minus_reads_the_list_backwards_ties_included_and_the_empty_values_still_last():
    assert order_for("-seen", {"seen": ("last_opened_at", "name")}) == [
        F("last_opened_at").desc(nulls_last=True),
        F("name").desc(nulls_last=True),
        F("id").desc(nulls_last=True),
    ]


def test_a_column_may_be_an_expression():
    assert order_for("-name", {"name": (Lower("name"),)}) == [
        Lower("name").desc(nulls_last=True),
        F("id").desc(nulls_last=True),
    ]


def test_a_sort_the_list_does_not_declare_is_refused():
    with pytest.raises(KeyError):
        order_for("password", {"name": ("name",)})
