"""The download of a list of the panel (``base.list.export``, HUBS-F40): any list, asked with the filters, the search and
the order its table has set, read whole as the person downloading it may read it (``base.list_reading``) and written to
an Excel, a PDF or a CSV with the table's columns and headers (``live.list_files``, the Hub's too, in the panel's words:
``base.list_writing``).

A format an app writes itself (``LiveAppConfig.list_exports``: the CSV of Invoices for the accountant) comes from that
export, with the filters it takes."""

import datetime as dt
import json
import uuid
from typing import Any

from django.utils import formats, timezone
from django.utils.translation import gettext, ngettext
from django.utils.translation import gettext_lazy as _
from live import list_files
from live.context import OperationContext
from live.errors import InvalidPayload, PermissionDenied
from live.list_files import Cell, Money, Table
from live.meta import all_live_app_configs
from live.operations import Operation, registry
from pydantic import BaseModel
from pydantic.fields import FieldInfo

from base import list_reading
from base.list_writing import PanelWriting
from base.schemas import ListColumnIn, ListExportIn

#: The attribute of a module's ``LiveAppConfig`` naming the formats of its lists it writes itself: list → format →
#: its own export, a read that takes the list's filters.
LIST_EXPORTS_ATTRIBUTE = "list_exports"
#: The most rows each format takes: a PDF of more is no longer a document anyone reads.
MOST = {"xlsx": 50_000, "csv": 50_000, "pdf": 2_000}
WRITERS = {"xlsx": list_files.excel_file, "pdf": list_files.pdf_file, "csv": list_files.csv_file}
CONTENT_TYPES = {
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pdf": "application/pdf",
    "csv": "text/csv; charset=utf-8",
}
#: What ERPlora bills in: the currency of an amount whose row names none.
DEFAULT_CURRENCY = "EUR"

NOT_A_LIST = _("This is not a list that can be downloaded.")
UNTITLED = _("List")
NO_COLUMNS = _("None of the table's columns is in this list.")
DOWNLOADED = _("Downloaded on %(moment)s")
SEARCHED = _("Search: “%(text)s”")


def export_file(ctx: OperationContext, data: ListExportIn) -> dict:
    """The list ``data`` names, whole, as a file of its format."""
    op = list_reading.list_operation(data.operation)
    if op is None:
        # Never which reads exist: what is no list is refused as one the person may not download.
        raise PermissionDenied(gettext(NOT_A_LIST), code="base.list_unknown")
    schema = list_reading.row_schema(op)
    columns = _visible(ctx, schema, data.asked_columns)
    own = _own_file(ctx, data)
    if own is not None:
        return own
    cells = _Cells(schema, columns)
    try:
        pages = list_reading.pages(ctx, op.name, data.asked_params, most=MOST[data.format])
        rows = [cells.of(row) for page in pages for row in page]
    except list_reading.TooManyRows:
        raise InvalidPayload(too_long(data.format), code="base.list_too_long") from None
    title = data.title.strip() or gettext(UNTITLED)
    labels = [column.label for column in columns]
    table = Table(title, _heading(data), labels, rows, PanelWriting(ctx.language))
    return {
        "filename": list_files.file_name(f"{title}-{timezone.localdate().isoformat()}", data.format),
        "content_type": CONTENT_TYPES[data.format],
        "content": WRITERS[data.format](table),
    }


def own_exports() -> dict[tuple[str, str], str]:
    """Each format of a list its app writes itself, ``(list, format)``, with that app's export."""
    return {
        (listed, file_format): own
        for config in all_live_app_configs()
        for listed, written in getattr(config, LIST_EXPORTS_ATTRIBUTE, {}).items()
        for file_format, own in written.items()
    }


def too_long(file_format: str) -> str:
    """Why a list too long for ``file_format`` is not downloaded, with the most it takes as the language writes it."""
    most = MOST[file_format]
    said = {"most": formats.number_format(most, force_grouping=True)}
    if file_format == "pdf":
        return ngettext(
            "This list has more than %(most)s row, the most a PDF takes: filter it more or download it in Excel.",
            "This list has more than %(most)s rows, the most a PDF takes: filter it more or download it in Excel.",
            most,
        ) % said
    return ngettext(
        "This list has more than %(most)s row, the most a download takes: filter it more.",
        "This list has more than %(most)s rows, the most a download takes: filter it more.",
        most,
    ) % said


def _own_file(ctx: OperationContext, data: ListExportIn) -> dict | None:
    """The file of the list's own export of its format, with the filters it takes; ``None`` without one."""
    own: Operation | None = registry.get(own_exports().get((data.operation, data.format), ""))
    if own is None:
        return None
    taken = {key: value for key, value in data.asked_params.items() if key in own.input.model_fields}
    answer = own(ctx, list_reading.input_of(own, taken))
    return {"filename": answer.filename, "content_type": answer.content_type, "content": answer.content}


def _visible(ctx: OperationContext, schema: type[BaseModel], asked: list[ListColumnIn]) -> list[ListColumnIn]:
    """The table's columns that are fields of the list's rows ``ctx``'s person sees: a file never carries what its
    screen would give empty."""
    seen = set(list_reading.visible_columns(ctx, schema))
    columns = [column for column in asked if column.key.split(".", 1)[0] in seen]
    if not columns:
        raise InvalidPayload(gettext(NO_COLUMNS), code="base.list_no_columns", fields={"columns": gettext(NO_COLUMNS)})
    return columns


def _heading(data: ListExportIn) -> list[str]:
    """What a PDF says under its title: when it was downloaded, each filter as the list shows it, and its search."""
    now = formats.date_format(timezone.localtime(), "SHORT_DATETIME_FORMAT")
    lines = [gettext(DOWNLOADED) % {"moment": now}, *data.shown]
    search = data.asked_params.get("search")
    if isinstance(search, str) and search.strip():
        lines.append(gettext(SEARCHED) % {"text": search.strip()})
    return lines


class _Cells:
    """A row of the list as the cells of the table's columns: an amount with its currency, a moment on the clock of
    erplora.com, a value of a closed list in the table's words, the values of a list of them one after the other."""

    def __init__(self, schema: type[BaseModel], columns: list[ListColumnIn]) -> None:
        self.columns = columns
        self.money = {column.key for column in columns if _is_money(list_reading.field_at(schema, column.key))}

    def of(self, row: BaseModel) -> list[Cell]:
        values = row.model_dump()
        return [self._cell(values, column) for column in self.columns]

    def _cell(self, values: dict, column: ListColumnIn) -> Cell:
        value = _reached(values, column.key.split("."))
        if isinstance(value, list):
            said = [str(item) for item in (self._one(values, column, part) for part in value) if item not in (None, "")]
            return ", ".join(said) or None
        return self._one(values, column, value)

    def _one(self, values: dict, column: ListColumnIn, value: Any) -> Cell:
        if value is None:
            return None
        said = column.options.get(_option_key(value))
        if said is not None:
            return said
        if column.key in self.money and isinstance(value, int) and not isinstance(value, bool):
            return Money(value, _currency(values, column.key))
        return _plain(value)


def _is_money(field: FieldInfo | None) -> bool:
    extra = field.json_schema_extra if field is not None else None
    return isinstance(extra, dict) and extra.get("money") is True


def _currency(values: dict, key: str) -> str:
    """The currency of the amount at ``key``: the one beside it, else the row's, else ERPlora's."""
    parent = key.rpartition(".")[0]
    beside = _reached(values, [*parent.split("."), "currency"]) if parent else None
    return str(beside or values.get("currency") or DEFAULT_CURRENCY).upper()


def _plain(value: Any) -> Cell:
    if isinstance(value, dt.datetime) and timezone.is_aware(value):
        return timezone.localtime(value).replace(tzinfo=None)
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False, default=str)
    return value


def _reached(value: Any, parts: list[str]) -> Any:
    """The value at the path ``parts`` of a row, through the fields inside it; through a list, each of its values.
    ``None`` where there is none."""
    for at, part in enumerate(parts):
        if isinstance(value, list):
            return [_reached(item, parts[at:]) for item in value]
        if not isinstance(value, dict):
            return None
        value = value.get(part)
    return value


def _option_key(value: Any) -> str:
    """A value as the table names its options: ``true``/``false`` for a yes or no, else its text."""
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)
