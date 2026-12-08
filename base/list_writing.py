"""How the panel writes the words of a list's file (``live.list_files.Writing``): an amount in euros as its screens
write it (``base.money``), another currency's code after the figure, and a figure, a day, a moment or a time with
Django's short formats, in the language of the person who downloads it."""

import datetime as dt
from dataclasses import dataclass
from decimal import Decimal

from django.utils import formats, translation
from live.list_files import Figure, Moment, Money

from base.money import format_euros

EURO = "EUR"


@dataclass(frozen=True)
class PanelWriting:
    language: str

    def units(self, value: Money) -> Decimal:
        return Decimal(value.cents).scaleb(-2)

    def money(self, value: Money) -> str:
        with translation.override(self.language):
            if value.currency == EURO:
                return format_euros(self.units(value))
            return f"{formats.number_format(self.units(value), 2, force_grouping=True)} {value.currency}"

    def money_format(self, currency: str) -> str:
        """Excel's format of an amount with two decimals: the euro where the language writes it, another currency's
        code after the figure."""
        if currency != EURO:
            return f'#,##0.00 "{currency}"'
        with translation.override(self.language):
            before, _, after = format_euros(1).partition(formats.number_format(1, 2))
        return f"{_literal(before)}#,##0.00{_literal(after)}"

    def figure(self, value: Figure) -> str:
        with translation.override(self.language):
            return formats.number_format(value, force_grouping=True)

    def moment(self, value: Moment) -> str:
        with translation.override(self.language):
            if isinstance(value, dt.datetime):
                return formats.date_format(value, "SHORT_DATETIME_FORMAT")
            if isinstance(value, dt.time):
                return formats.time_format(value, "TIME_FORMAT")
            return formats.date_format(value, "SHORT_DATE_FORMAT")


def _literal(text: str) -> str:
    """``text`` as a literal of an Excel format."""
    return f'"{text}"' if text else ""
