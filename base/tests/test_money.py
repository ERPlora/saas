"""``format_euros``: an amount in euros as the active language writes it, the same the panel's ``formatMoney`` writes."""

from decimal import Decimal

import pytest
from django.template import Context, Template
from django.utils import translation

from base.money import format_euros

NBSP = "\xa0"


@pytest.mark.parametrize(
    ("amount", "english", "spanish"),
    [
        (Decimal("29.99"), "€29.99", f"29,99{NBSP}€"),
        (Decimal("0"), "€0.00", f"0,00{NBSP}€"),
        (108, "€108.00", f"108,00{NBSP}€"),
        (11.9, "€11.90", f"11,90{NBSP}€"),
        (Decimal("1099.90"), "€1,099.90", f"1.099,90{NBSP}€"),
        (Decimal("-36.29"), "-€36.29", f"-36,29{NBSP}€"),
    ],
)
def test_an_amount_is_written_as_the_active_language_writes_it(amount, english, spanish):
    with translation.override("en"):
        assert format_euros(amount) == english
    with translation.override("es"):
        assert format_euros(amount) == spanish


@pytest.mark.parametrize(
    ("amount", "english", "spanish"),
    [
        (Decimal("0.00"), "€0", f"0{NBSP}€"),
        (12400, "€12,400", f"12.400{NBSP}€"),
        (Decimal("29.90"), "€29.90", f"29,90{NBSP}€"),
    ],
)
def test_a_price_list_leaves_out_the_cents_of_a_whole_amount(amount, english, spanish):
    template = Template("{% load money %}{{ amount|euros }}")
    with translation.override("en"):
        assert format_euros(amount, trim_cents=True) == template.render(Context({"amount": amount})) == english
    with translation.override("es"):
        assert format_euros(amount, trim_cents=True) == template.render(Context({"amount": amount})) == spanish
