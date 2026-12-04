"""``line_text``: Stripe's text of an invoice line written whole in the invoice's language. Stripe translates the
words to the payer's language but writes the price and the date the English way, whatever that language is."""

import re

import pytest

from billing.line_text import line_text

#: What Stripe writes for each kind of line of ERPlora's invoices, as the payer's language reads it: a plan or a
#: module per period, with thousands, and the two lines a change of plan prorates (with quantities too).
STRIPES_SPANISH_TEXTS = (
    "1 × ERPlora Hub - Starter (a €29.99/mes)",
    "1 × ERPlora Hub - Business (a €4,199.90/año)",
    "2 × Inventario (a €10.00/mes)",
    "Tiempo no utilizado en ERPlora Hub - Starter después del 04 Dec 2026",
    "Tiempo restante en ERPlora Hub - Starter después del 04 Dec 2026",
    "Tiempo restante en 2 × Inventario después del 1 Sep 2027",
    "Período de prueba de ERPlora Hub - Starter",
)
_ENGLISH_MONTH = re.compile(
    r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December"
    r"|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\b"
)
_ENGLISH_PRICE = re.compile(r"€\s?\d")


def english_formats(text: str) -> list[str]:
    """The pieces of ``text`` written the English way: a month's name or a price with its € in front."""
    return _ENGLISH_MONTH.findall(text) + _ENGLISH_PRICE.findall(text)


@pytest.mark.parametrize("stripes_text", STRIPES_SPANISH_TEXTS)
def test_no_line_of_a_spanish_invoice_keeps_a_date_or_a_price_written_the_english_way(stripes_text):
    assert english_formats(line_text(stripes_text, "es")) == []


def test_the_check_sees_what_stripe_writes_the_english_way():
    assert english_formats("Tiempo restante en Starter después del 04 Dec 2026 (a €29.99/mes)") == ["Dec", "€2"]


@pytest.mark.parametrize(
    ("stripe", "spanish"),
    [
        ("1 × ERPlora Hub - Starter (a €29.99/mes)", "1 × ERPlora Hub - Starter (a 29,99\xa0€/mes)"),
        ("1 × Max (a €4,199.90/año)", "1 × Max (a 4.199,90\xa0€/año)"),
        (
            "Tiempo no utilizado en ERPlora Hub - Starter después del 04 Dec 2026",
            "Tiempo no utilizado en ERPlora Hub - Starter después del 4 de diciembre de 2026",
        ),
        (
            "Tiempo restante en 2 × Inventario después del 1 Sep 2027",
            "Tiempo restante en 2 × Inventario después del 1 de septiembre de 2027",
        ),
        ("Tiempo no usado en Starter después del 10 de octubre de 2026", "Tiempo no usado en Starter después del 10 de octubre de 2026"),
        ("Ajuste (a €29,99/mes)", "Ajuste (a €29,99/mes)"),
        ("1 × Starter (a 29,99 €/mes)", "1 × Starter (a 29,99 €/mes)"),
    ],
)
def test_the_price_and_the_date_inside_the_text_read_in_spanish(stripe, spanish):
    assert line_text(stripe, "es") == spanish


def test_in_english_the_price_stays_and_the_date_reads_as_english_writes_one():
    assert (
        line_text("Unused time on Max after 04 Dec 2026 (at €4,199.90 / year)", "en")
        == "Unused time on Max after Dec. 4, 2026 (at €4,199.90 / year)"
    )
