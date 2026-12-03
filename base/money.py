"""An amount in euros as the active language writes it: «€29.99» in English, «29,99 €» in Spanish.

The panel's pages write theirs with ``formatMoney`` of ``@erplora/ui``, which gives the same text.
"""

from decimal import Decimal

from django.utils.formats import number_format
from django.utils.translation import pgettext


def format_euros(amount: Decimal | int | float | str, *, trim_cents: bool = False) -> str:
    """``trim_cents`` writes a whole amount without its cents («€108»), as a price list does."""
    value = Decimal(str(amount))
    decimals = 0 if trim_cents and value == value.to_integral_value() else 2
    text = pgettext("amount in euros", "€%(amount)s") % {
        "amount": number_format(abs(value), decimals, force_grouping=True)
    }
    return f"-{text}" if value < 0 else text
