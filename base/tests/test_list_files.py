"""A list as a file: the CSV the panel's spreadsheets open (its mark, its separators by language, no cell that runs), an
Excel whose amounts and days are figures and days, and a PDF that reads as a document."""

import csv
import datetime as dt
import io
from decimal import Decimal

import openpyxl
from pypdf import PdfReader

from base import list_files
from base.list_files import Money, Table


def table(rows, *, columns=("Negocio", "Total", "Fecha"), language="es", title="Facturas", lines=()) -> Table:
    return Table(title=title, lines=list(lines), columns=list(columns), rows=[list(row) for row in rows], language=language)


def csv_rows(content: bytes, delimiter: str) -> list[list[str]]:
    assert content.startswith("﻿".encode())
    return list(csv.reader(io.StringIO(content.decode("utf-8-sig")), delimiter=delimiter))


def sheet(content: bytes):
    return openpyxl.load_workbook(io.BytesIO(content)).active


def pdf_text(content: bytes) -> str:
    return "\n".join(page.extract_text() for page in PdfReader(io.BytesIO(content)).pages)


class TestTheTextOfACell:
    def test_a_text_a_spreadsheet_would_run_is_kept_as_text(self):
        for text in ("=1+1", "+34 600", "-2", "@SUM(A1)", "\tx", "\rx"):
            assert list_files.text_cell(text) == f"'{text}"

    def test_any_other_text_is_left_as_it_is(self):
        assert list_files.text_cell("Bar Pepe") == "Bar Pepe"


class TestTheCsv:
    def test_in_spanish_semicolons_and_a_decimal_comma_as_excel_expects(self):
        content = list_files.csv_file(table([["Bar", Money(123456, "EUR"), dt.date(2026, 12, 8)]]))

        assert csv_rows(content, ";") == [["Negocio", "Total", "Fecha"], ["Bar", "1234,56", "2026-12-08"]]

    def test_in_english_commas_and_a_decimal_point(self):
        content = list_files.csv_file(table([["Bar", Money(1250, "EUR"), None]], language="en"))

        assert csv_rows(content, ",") == [["Negocio", "Total", "Fecha"], ["Bar", "12.50", ""]]

    def test_moments_times_yes_or_no_and_figures(self):
        row = [dt.datetime(2026, 12, 8, 10, 30), dt.time(9, 5), True, False, 3, Decimal("2.5")]
        content = list_files.csv_file(table([row], columns=list("abcdef"), language="en"))

        assert csv_rows(content, ",")[1] == ["2026-12-08 10:30", "09:05", "Yes", "No", "3", "2.5"]

    def test_yes_or_no_in_the_files_language(self):
        content = list_files.csv_file(table([[True, False]], columns=["a", "b"]))

        assert csv_rows(content, ";")[1] == ["Sí", "No"]

    def test_no_header_nor_cell_runs_as_a_formula(self):
        content = list_files.csv_file(table([["=HYPERLINK(\"x\")"]], columns=["+Total"]))

        assert csv_rows(content, ";") == [["'+Total"], ["'=HYPERLINK(\"x\")"]]

    def test_the_document_the_panels_own_exports_share(self):
        content = list_files.csv_document(["A", "B"], [["1", "x;y"]], ";")

        assert csv_rows(content, ";") == [["A", "B"], ["1", "x;y"]]

    def test_the_separators_of_each_language(self):
        assert list_files.csv_separators("es") == (";", ",")
        assert list_files.csv_separators("en") == (",", ".")


class TestTheExcel:
    def test_its_header_stays_and_its_amounts_days_and_moments_are_what_they_are(self):
        moment = dt.datetime(2026, 12, 8, 10, 30)
        content = list_files.excel_file(table([["Bar", Money(1250, "EUR"), moment]]))

        ws = sheet(content)
        assert ws.title == "Facturas"
        assert ws.freeze_panes == "A2"
        assert [cell.value for cell in ws[1]] == ["Negocio", "Total", "Fecha"]
        assert all(cell.font.bold for cell in ws[1])
        name, total, when = ws[2]
        assert name.value == "Bar"
        assert (total.value, total.number_format) == (12.5, '#,##0.00"\xa0€"')
        assert when.value == moment
        assert when.is_date

    def test_an_amount_carries_its_currency_where_its_language_writes_it(self):
        english = sheet(list_files.excel_file(table([["Bar", Money(1250, "EUR"), None]], language="en")))
        dollars = sheet(list_files.excel_file(table([["Bar", Money(1250, "USD"), None]], language="en")))

        assert english["B2"].number_format == '"€"#,##0.00'
        assert dollars["B2"].number_format == '#,##0.00 "USD"'

    def test_a_day_a_time_a_figure_and_a_yes_or_no(self):
        row = [dt.date(2026, 12, 8), dt.time(9, 5), 3, True]
        ws = sheet(list_files.excel_file(table([row], columns=list("abcd"), language="en")))

        day, time, figure, yes = ws[2]
        assert (day.value.date(), day.is_date) == (dt.date(2026, 12, 8), True)
        assert time.value == dt.time(9, 5)
        assert (figure.value, figure.data_type) == (3, "n")
        assert yes.value == "Yes"

    def test_a_text_that_would_run_stays_text(self):
        ws = sheet(list_files.excel_file(table([["=1+1"]], columns=["=A1"])))

        assert [(cell.value, cell.data_type) for cell in (ws["A1"], ws["A2"])] == [("=A1", "s"), ("=1+1", "s")]

    def test_a_character_excel_refuses_is_left_out(self):
        ws = sheet(list_files.excel_file(table([["Bar\x07 Pepe"]], columns=["Negocio"])))

        assert ws["A2"].value == "Bar Pepe"

    def test_a_title_excel_refuses_as_a_sheet_name_is_made_one_it_takes(self):
        ws = sheet(list_files.excel_file(table([], title="Ventas: 2026/12 [todas] *muy* largas y más")))

        assert ws.title == "Ventas- 2026-12 -todas- -muy- l"


class TestThePdf:
    def test_it_reads_as_a_document_with_its_title_its_lines_and_its_cells_in_its_language(self):
        rows = [["Panadería López", Money(123456, "EUR"), dt.date(2026, 12, 8)]]
        content = list_files.pdf_file(table(rows, lines=["Descargado el 8/12/2026", "Año: 2026"]))

        text = pdf_text(content)
        assert content.startswith(b"%PDF")
        for said in ("Facturas", "Descargado el 8/12/2026", "Año: 2026", "Negocio", "Panadería López", "1.234,56", "08/12/2026"):
            assert said in text

    def test_its_header_repeats_on_every_page(self):
        content = list_files.pdf_file(table([[f"Bar {n}", Money(n, "EUR"), None] for n in range(120)]))

        pages = [page.extract_text() for page in PdfReader(io.BytesIO(content)).pages]
        assert len(pages) > 1
        assert all("Negocio" in page for page in pages)

    def test_with_many_columns_the_page_lies_down(self):
        narrow = PdfReader(io.BytesIO(list_files.pdf_file(table([], columns=list("abcdefg"))))).pages[0]
        wide = PdfReader(io.BytesIO(list_files.pdf_file(table([], columns=list("abcdefgh"))))).pages[0]

        assert narrow.mediabox.width < narrow.mediabox.height
        assert wide.mediabox.width > wide.mediabox.height


class TestTheNames:
    def test_a_files_name_without_what_a_computer_refuses(self):
        assert list_files.file_name('Facturas: "2026"/12', "xlsx") == "Facturas- -2026-12.xlsx"

    def test_a_long_name_is_cut(self):
        assert list_files.file_name("x" * 300, "pdf") == "x" * 100 + ".pdf"
