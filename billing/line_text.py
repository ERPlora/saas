"""Stripe's text of an invoice line, read in a page: «1 × Starter (a €29.99/mes)» has its price in the English format
whatever the customer's language. The line itself keeps Stripe's text, which is what the platform hub invoices."""

import re

from base.money import format_euros

#: «€29.99», «€4,199.90»; any other way of writing an amount is left as it comes.
_STRIPE_AMOUNT = re.compile(r"€(\d{1,3}(?:,\d{3})+|\d+)(\.\d{2})?(?![.,]?\d)")


def line_text(description: str) -> str:
    """``description`` with its price as the active language writes it."""
    return _STRIPE_AMOUNT.sub(
        lambda price: format_euros(price[1].replace(",", "") + (price[2] or "")), description
    )
