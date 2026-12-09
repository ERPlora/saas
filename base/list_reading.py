"""Reading a list of the panel whole. A list is any registered read that answers a page of rows (``rows`` and ``total``)
and takes ``limit`` and ``offset``; it is called by its name with the context of whoever asks, so its permission and the
business that person may see apply as on its screen. Its pages are read one after the other with the filters, the
search and the order it is asked with, each row once: a row that a new one pushes to the next page is not read twice.
A list longer than the caller allows is refused by its first page, before the rest is read."""

import typing
from collections.abc import Iterator

import pydantic
from live.context import OperationContext
from live.errors import InvalidPayload
from live.operations import Operation, registry
from live.sensitive import required_permission
from pydantic import BaseModel
from pydantic.fields import FieldInfo

#: Rows asked per call: the most a list of the panel gives at once.
PAGE = 100
#: The paging of a list is the reader's own.
PAGING = frozenset({"limit", "offset"})


class TooManyRows(Exception):
    """The list holds ``total`` rows, more than the caller reads."""

    def __init__(self, total: int) -> None:
        super().__init__(total)
        self.total = total


def list_operation(name: str) -> Operation | None:
    """The registered read ``name`` when it is a list; ``None`` for any other name."""
    op = registry.get(name)
    if op is None or op.kind != "query" or not PAGING <= set(op.input.model_fields):
        return None
    fields = op.output.model_fields
    if "total" not in fields or "rows" not in fields:
        return None
    return op if _schema_in(fields["rows"].annotation) is not None else None


def row_schema(op: Operation) -> type[BaseModel]:
    """The schema of one row of the list ``op``."""
    schema = _schema_in(op.output.model_fields["rows"].annotation)
    if schema is None:
        raise ValueError(f"{op.name} is no list")
    return schema


def visible_columns(ctx: OperationContext, schema: type[BaseModel]) -> list[str]:
    """The fields of ``schema`` that ``ctx``'s person sees, in their order: none marked with a permission it lacks."""
    return [name for name, field in schema.model_fields.items() if ctx.has(required_permission(field))]


def field_at(schema: type[BaseModel], path: str) -> FieldInfo | None:
    """The field at the dotted ``path`` of ``schema``, through the schemas its fields hold (``X | None``,
    ``list[X]``); ``None`` where there is none."""
    field = None
    current: type[BaseModel] | None = schema
    for part in path.split("."):
        if current is None or part not in current.model_fields:
            return None
        field = current.model_fields[part]
        current = _schema_in(field.annotation)
    return field


def pages(ctx: OperationContext, name: str, params: dict, *, most: int) -> Iterator[list]:
    """Each page of the list ``name`` asked with ``params`` for ``ctx``'s person, without the rows already read;
    ``TooManyRows`` when it holds more than ``most``. The refusals of the list reach the caller as they are."""
    op = registry[name]
    asked = {key: value for key, value in params.items() if key not in PAGING}
    seen: set = set()
    offset = 0
    while True:
        page = op(ctx, input_of(op, {**asked, "limit": PAGE, "offset": offset}))
        if page.total > most:
            raise TooManyRows(page.total)
        yield [row for row in page.rows if _first_time(row, seen)]
        offset += PAGE
        if len(page.rows) < PAGE or offset >= page.total:
            return


def input_of(op: Operation, data: dict):
    """``data`` as ``op`` takes it; what it does not take is the caller's invalid payload, as a route answers it."""
    try:
        return op.input.model_validate(data)
    except pydantic.ValidationError as invalid:
        fields = {".".join(map(str, error["loc"])): error["msg"] for error in invalid.errors()}
        raise InvalidPayload(next(iter(fields.values())), code="invalid_payload", fields=fields) from None


def _first_time(row, seen: set) -> bool:
    key = getattr(row, "id", None)
    if key is None:
        return True
    if key in seen:
        return False
    seen.add(key)
    return True


def _schema_in(annotation) -> type[BaseModel] | None:
    """The schema ``annotation`` names: itself, or the one inside ``X | None`` or ``list[X]``."""
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return annotation
    for inner in typing.get_args(annotation):
        found = _schema_in(inner)
        if found is not None:
            return found
    return None
