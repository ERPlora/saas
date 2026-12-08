"""A list as a file for the person who downloads it, in the three formats a list of the panel offers: a CSV (the standard
library, with the mark Excel needs, the separators Excel expects in its language and no cell a spreadsheet would run),
an Excel (openpyxl), whose amounts and days are figures and days the spreadsheet shows in its reader's language, and a
PDF (ReportLab), a table that reads as a document: its title, what it was downloaded with, and its headers again on
every page.

Each cell comes as what it is: a text, a figure, an amount (``Money``), a day, a moment, a time or a yes or no."""

import csv
import datetime as dt
import io
import re
import types
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from decimal import Decimal
from functools import cache
from typing import Any
from xml.sax.saxutils import escape

import openpyxl
from django.utils import formats, translation
from django.utils.translation import pgettext_lazy
from openpyxl.cell import WriteOnlyCell
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Font
from openpyxl.styles.numbers import BUILTIN_FORMATS
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, TableStyle
from reportlab.platypus import Table as Grid

from base.money import format_euros

YES = pgettext_lazy("list file", "Yes")
NO = pgettext_lazy("list file", "No")
#: The mark that makes Excel read a CSV as UTF-8: without it, «Panadería» opens as «PanaderÃ­a».
BOM = "﻿"
#: What makes a spreadsheet read a cell as a formula (CSV injection, OWASP).
FORMULA_STARTS = ("=", "+", "-", "@", "\t", "\r")
#: Above these many columns a PDF's page is landscape.
PORTRAIT_COLUMNS = 7
#: What Excel refuses in a sheet's name, and how long one can be.
REFUSED_IN_SHEET = re.compile(r"[\[\]:*?/\\]+")
SHEET_LENGTH = 31
#: What some computer refuses in a file's name, and how long a name grows before its extension.
REFUSED_IN_FILE = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')
NAME_LENGTH = 100
COLUMN_WIDTH = 18
#: Excel's own formats for a day, a moment and a time: it writes them as its reader's computer does.
DAY_FORMAT, MOMENT_FORMAT, TIME_FORMAT = BUILTIN_FORMATS[14], BUILTIN_FORMATS[22], BUILTIN_FORMATS[20]
#: The fonts ReportLab ships with itself (Bitstream Vera): every letter of the panel's languages, the € too.
FONT, BOLD_FONT = "Vera", "VeraBd"
MARGIN = 12 * mm


@dataclass(frozen=True)
class Money:
    """An amount in cents of ``currency``: 1250 is 12.50 €."""

    cents: int
    currency: str

    @property
    def units(self) -> Decimal:
        return Decimal(self.cents).scaleb(-2)


Cell = str | int | float | Decimal | bool | Money | dt.date | dt.datetime | dt.time | None


@dataclass(frozen=True)
class Table:
    title: str
    #: What a PDF says under its title: when it was downloaded, and each filter it was downloaded with.
    lines: list[str]
    columns: list[str]
    rows: list[list[Cell]]
    language: str


def text_cell(value: str) -> str:
    """A text that a spreadsheet cannot run as a formula."""
    return f"'{value}" if value.startswith(FORMULA_STARTS) else value


def file_name(text: str, extension: str) -> str:
    """``text`` as a file's name, with a dash for what no computer takes, cut short, and ``extension``."""
    return f"{REFUSED_IN_FILE.sub('-', text)[:NAME_LENGTH].strip('-. ')}.{extension}"


def sheet_name(text: str) -> str:
    """``text`` as Excel takes a sheet's name: a dash for what it refuses, 31 characters at most, and no apostrophe or
    space at its ends."""
    return REFUSED_IN_SHEET.sub("-", text)[:SHEET_LENGTH].strip("' ")


# --- CSV ---------------------------------------------------------------------------------------------------------------


def csv_separators(language: str) -> tuple[str, str]:
    """The column separator and the decimal mark Excel expects in ``language``: «;» and «,» where the decimals take a
    comma (Spanish), «,» and «.» elsewhere."""
    decimal = formats.get_format("DECIMAL_SEPARATOR", lang=language)
    return (";" if decimal == "," else ","), decimal


def csv_document(header: list[str], lines: Iterable[list[str]], delimiter: str) -> bytes:
    """A CSV of ``header`` and ``lines`` in UTF-8 with its mark, separated by ``delimiter``."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=delimiter)
    writer.writerow(header)
    writer.writerows(lines)
    return (BOM + buffer.getvalue()).encode()


def csv_file(table: Table) -> bytes:
    with translation.override(table.language):
        delimiter, decimal = csv_separators(table.language)
        header = [text_cell(column) for column in table.columns]
        lines = [[_csv_cell(value, decimal) for value in row] for row in table.rows]
    return csv_document(header, lines, delimiter)


def _csv_cell(value: Cell, decimal: str) -> str:
    if value is None:
        return ""
    for kind, write in CSV_CELLS:
        if isinstance(value, kind):
            return write(value, decimal)
    return str(value)


def _csv_moment(value: dt.date | dt.time) -> str:
    """A moment as ``2026-12-08 10:30``, a day as ``2026-12-08`` and a time as ``10:30``: what any spreadsheet reads."""
    if isinstance(value, dt.datetime):
        return value.strftime("%Y-%m-%d %H:%M")
    if isinstance(value, dt.time):
        return value.strftime("%H:%M")
    return value.isoformat()


#: How each kind of cell is written in a CSV with the language's decimal mark, the first that fits; a yes or no before
#: a figure, since Python counts it as one.
CSV_CELLS: tuple[tuple[type | types.UnionType, Callable[[Any, str], str]], ...] = (
    (Money, lambda value, decimal: f"{value.units:.2f}".replace(".", decimal)),
    (bool, lambda value, _decimal: str(YES if value else NO)),
    (dt.date | dt.time, lambda value, _decimal: _csv_moment(value)),
    (float | Decimal, lambda value, decimal: str(value).replace(".", decimal)),
    (str, lambda value, _decimal: text_cell(value)),
)


# --- Excel -------------------------------------------------------------------------------------------------------------


def excel_file(table: Table) -> bytes:
    """The table as an Excel written row by row: a long list costs no more memory than a short one."""
    book = openpyxl.Workbook(write_only=True)
    sheet = book.create_sheet(sheet_name(table.title) or None)
    sheet.freeze_panes = "A2"
    for at in range(len(table.columns)):
        sheet.column_dimensions[get_column_letter(at + 1)].width = COLUMN_WIDTH
    with translation.override(table.language):
        sheet.append([_excel_text(sheet, column, bold=True) for column in table.columns])
        for row in table.rows:
            sheet.append([_excel_cell(sheet, value) for value in row])
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def _excel_text(sheet, text: str, *, bold: bool = False) -> WriteOnlyCell:
    """A text always as text, also one that starts like a formula, without what Excel refuses in a cell."""
    cell = WriteOnlyCell(sheet, value=ILLEGAL_CHARACTERS_RE.sub("", text))
    cell.data_type = "s"
    if bold:
        cell.font = Font(bold=True)
    return cell


def _excel_cell(sheet, value: Cell) -> WriteOnlyCell | None:
    """A figure as a number, an amount with the euro's format, a day, a moment or a time as one, a yes or no in words
    and a text always as text; nothing for an empty cell."""
    if value is None:
        return None
    if isinstance(value, Money):
        return _formatted(sheet, float(value.units), _money_format(value.currency))
    if isinstance(value, bool):
        return _excel_text(sheet, str(YES if value else NO))
    for kind, number_format in EXCEL_FORMATS:
        if isinstance(value, kind):
            return _formatted(sheet, value, number_format)
    return _excel_text(sheet, str(value))


#: Excel's format of a moment, a day, a time and a figure, the first that fits: a moment is a day too.
EXCEL_FORMATS: tuple[tuple[type | types.UnionType, str | None], ...] = (
    (dt.datetime, MOMENT_FORMAT),
    (dt.date, DAY_FORMAT),
    (dt.time, TIME_FORMAT),
    (int | float | Decimal, None),
)


def _formatted(sheet, value, number_format: str | None) -> WriteOnlyCell:
    cell = WriteOnlyCell(sheet, value=value)
    if number_format is not None:
        cell.number_format = number_format
    return cell


def _money_format(currency: str) -> str:
    """Excel's format of an amount with two decimals and its currency: the euro where the active language writes it
    (``base.money``), another currency's code after the figure."""
    if currency != "EUR":
        return f'#,##0.00 "{currency}"'
    before, _, after = format_euros(1).partition(formats.number_format(1, 2))
    return f"{_literal(before)}#,##0.00{_literal(after)}"


def _literal(text: str) -> str:
    """``text`` as a literal of an Excel format."""
    return f'"{text}"' if text else ""


# --- PDF ---------------------------------------------------------------------------------------------------------------


@cache
def _fonts() -> None:
    pdfmetrics.registerFont(TTFont(FONT, "Vera.ttf"))
    pdfmetrics.registerFont(TTFont(BOLD_FONT, "VeraBd.ttf"))


TITLE = ParagraphStyle("title", fontName=BOLD_FONT, fontSize=14, leading=18, spaceAfter=2 * mm)
LINE = ParagraphStyle("line", fontName=FONT, fontSize=8, leading=11, textColor=colors.HexColor("#555555"))
CELL = ParagraphStyle("cell", fontName=FONT, fontSize=8, leading=10)
FIGURE = ParagraphStyle("figure", parent=CELL, alignment=TA_RIGHT)
HEAD = ParagraphStyle("head", parent=CELL, fontName=BOLD_FONT)
HEAD_FIGURE = ParagraphStyle("head-figure", parent=HEAD, alignment=TA_RIGHT)
GRID = TableStyle(
    [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, 0), 0.8, colors.black),
        ("LINEBELOW", (0, 1), (-1, -1), 0.25, colors.HexColor("#cccccc")),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]
)


def pdf_file(table: Table) -> bytes:
    _fonts()
    page = landscape(A4) if len(table.columns) > PORTRAIT_COLUMNS else A4
    buffer = io.BytesIO()
    margins = {"leftMargin": MARGIN, "rightMargin": MARGIN, "topMargin": MARGIN, "bottomMargin": MARGIN}
    document = SimpleDocTemplate(buffer, pagesize=page, title=table.title, **margins)
    width = (page[0] - 2 * MARGIN) / max(len(table.columns), 1)
    with translation.override(table.language):
        figures = [_figures(table.rows, at) for at in range(len(table.columns))]
        header = [_paragraph(column, HEAD_FIGURE if figures[at] else HEAD) for at, column in enumerate(table.columns)]
        body = [[_paragraph(_pdf_text(value), FIGURE if _is_figure(value) else CELL) for value in row] for row in table.rows]
        heading = [_paragraph(table.title, TITLE), *(_paragraph(line, LINE) for line in table.lines)]
    grid = Grid([header, *body], colWidths=[width] * len(table.columns), repeatRows=1)
    grid.setStyle(GRID)
    document.build([*heading, Spacer(1, 4 * mm), grid])
    return buffer.getvalue()


def _paragraph(text: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(text), style)


def _figures(rows: list[list[Cell]], at: int) -> bool:
    """Whether the column ``at`` holds figures: its cells and its header go to the right."""
    cells = [row[at] for row in rows if at < len(row) and row[at] is not None]
    return bool(cells) and all(_is_figure(cell) for cell in cells)


def _is_figure(value: Cell) -> bool:
    return isinstance(value, Money | int | float | Decimal) and not isinstance(value, bool)


def _pdf_text(value: Cell) -> str:
    """A cell as the active language writes it: an amount with its currency, a day, a moment and a time in its short
    format, a figure with its separators."""
    if value is None:
        return ""
    for kind, write in PDF_CELLS:
        if isinstance(value, kind):
            return write(value)
    return str(value)


def _money_text(value: Money) -> str:
    if value.currency == "EUR":
        return format_euros(value.units)
    return f"{formats.number_format(value.units, 2, force_grouping=True)} {value.currency}"


#: How each kind of cell is written in a PDF, the first that fits: a yes or no before a figure, a moment before a day.
PDF_CELLS: tuple[tuple[type | types.UnionType, Callable[[Any], str]], ...] = (
    (Money, _money_text),
    (bool, lambda value: str(YES if value else NO)),
    (dt.datetime, lambda value: formats.date_format(value, "SHORT_DATETIME_FORMAT")),
    (dt.date, lambda value: formats.date_format(value, "SHORT_DATE_FORMAT")),
    (dt.time, lambda value: formats.time_format(value, "TIME_FORMAT")),
    (int | float | Decimal, lambda value: formats.number_format(value, force_grouping=True)),
)
