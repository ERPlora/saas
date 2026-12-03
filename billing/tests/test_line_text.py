"""``line_text``: Stripe's text of an invoice line with its price written as the reader's language writes it."""

import pytest
from django.utils import translation

from billing.line_text import line_text


@pytest.mark.parametrize(
    ("stripe", "spanish"),
    [
        ("1 × ERPlora Hub - Starter (a €29.99/mes)", "1 × ERPlora Hub - Starter (a 29,99\xa0€/mes)"),
        ("1 × Max (a €4,199.90/año)", "1 × Max (a 4.199,90\xa0€/año)"),
        ("Tiempo no usado en Starter después del 10 oct 2026", "Tiempo no usado en Starter después del 10 oct 2026"),
        ("Ajuste (a €29,99/mes)", "Ajuste (a €29,99/mes)"),
        ("1 × Starter (a 29,99 €/mes)", "1 × Starter (a 29,99 €/mes)"),
    ],
)
def test_the_price_inside_the_text_reads_in_spanish(stripe, spanish):
    with translation.override("es"):
        assert line_text(stripe) == spanish


def test_in_english_stripes_text_stays_as_it_is():
    with translation.override("en"):
        assert line_text("1 × Max (at €4,199.90 / year)") == "1 × Max (at €4,199.90 / year)"
