"""Stripe's text of an invoice line, read in a page. Stripe translates its words to the payer's language but writes
the price and the date the English way whatever that language is: «1 × Starter (a €29.99/mes)», «Tiempo restante en
Starter después del 04 Dec 2026». The line itself keeps Stripe's text, which is what the platform hub invoices."""

import re
from datetime import date

from django.utils import translation
from django.utils.formats import date_format

from base.money import format_euros

#: «€29.99», «€4,199.90»; any other way of writing an amount is left as it comes.
_STRIPE_AMOUNT = re.compile(r"€(\d{1,3}(?:,\d{3})+|\d+)(\.\d{2})?(?![.,]?\d)")
_STRIPE_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
#: «04 Dec 2026».
_STRIPE_DATE = re.compile(rf"\b(\d{{1,2}}) ({'|'.join(_STRIPE_MONTHS)}) (\d{{4}})\b")


def _day(found: re.Match) -> str:
    day = date(int(found[3]), _STRIPE_MONTHS.index(found[2]) + 1, int(found[1]))
    return date_format(day, "DATE_FORMAT")


def line_text(description: str, language: str) -> str:
    """``description`` with its price and its dates as ``language`` writes them."""
    with translation.override(language):
        priced = _STRIPE_AMOUNT.sub(
            lambda price: format_euros(price[1].replace(",", "") + (price[2] or "")), description
        )
        return _STRIPE_DATE.sub(_day, priced)
