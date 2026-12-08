"""The words of a list's file in the panel: an amount in euros as its screens write it, another currency's code after
the figure, and a figure, a day, a moment or a time with the language's short formats, in the language of the person
who downloads it, whatever language is active when the file is written."""

import datetime as dt
import io
from decimal import Decimal

import openpyxl
from django.utils import translation
from live import list_files
from live.list_files import Money, Table
from pypdf import PdfReader

from base.list_writing import PanelWriting

SPANISH, ENGLISH = PanelWriting("es"), PanelWriting("en")


def test_an_amount_is_in_euros_and_cents():
    assert SPANISH.units(Money(1250, "EUR")) == Decimal("12.50")
    assert SPANISH.units(Money(-3629, "EUR")) == Decimal("-36.29")
    assert str(SPANISH.units(Money(3000, "EUR"))) == "30.00"


def test_an_amount_reads_as_the_panels_screens_write_it_in_the_persons_language():
    assert SPANISH.money(Money(123456, "EUR")) == "1.234,56\xa0€"
    assert ENGLISH.money(Money(1250, "EUR")) == "€12.50"
    assert ENGLISH.money(Money(123456, "USD")) == "1,234.56 USD"


def test_excels_format_of_an_amount_puts_the_euro_where_its_language_writes_it():
    assert SPANISH.money_format("EUR") == '#,##0.00"\xa0€"'
    assert ENGLISH.money_format("EUR") == '"€"#,##0.00'
    assert ENGLISH.money_format("USD") == '#,##0.00 "USD"'


def test_a_figure_has_the_languages_separators():
    assert SPANISH.figure(Decimal("1234.5")) == "1.234,5"
    assert ENGLISH.figure(12345) == "12,345"


def test_a_day_a_moment_and_a_time_read_with_the_languages_short_formats():
    assert SPANISH.moment(dt.datetime(2026, 12, 8, 10, 30)) == "08/12/2026 10:30"
    assert SPANISH.moment(dt.date(2026, 12, 8)) == "08/12/2026"
    assert SPANISH.moment(dt.time(9, 5)) == "09:05"


def test_its_words_are_the_persons_whatever_language_is_active():
    with translation.override("en"):
        assert SPANISH.money(Money(1250, "EUR")) == "12,50\xa0€"
        assert SPANISH.money_format("EUR") == '#,##0.00"\xa0€"'
        assert SPANISH.figure(Decimal("1.5")) == "1,5"
        assert SPANISH.moment(dt.date(2026, 12, 8)) == "08/12/2026"


def test_a_list_downloaded_in_the_panel_carries_its_words_and_its_csv_is_the_hubs():
    table = Table(
        title="Facturas",
        lines=["Descargado el 08/12/2026 10:30"],
        columns=["Negocio", "Total", "Fecha"],
        rows=[["Panadería López", Money(123456, "EUR"), dt.date(2026, 12, 8)]],
        writing=SPANISH,
    )

    text = "\n".join(page.extract_text() for page in PdfReader(io.BytesIO(list_files.pdf_file(table))).pages)
    for said in ("Facturas", "Descargado el 08/12/2026 10:30", "Panadería López", "1.234,56", "€", "08/12/2026"):
        assert said in text
    sheet = openpyxl.load_workbook(io.BytesIO(list_files.excel_file(table))).active
    assert (sheet["B2"].value, sheet["B2"].number_format) == (1234.56, '#,##0.00"\xa0€"')
    assert list_files.csv_file(table).decode("utf-8-sig") == "Negocio,Total,Fecha\nPanadería López,1234.56,2026-12-08\n"
