"""What a turn of the panel's assistant offers along with a write that acts on a record by its id: the read that gives
that id. Offered alone, the model calls that read without its schema, fails and answers in text without the card."""

from live.assistant import description, tool_name
from live.operations import Operation


def id_sources(tools: dict[str, Operation], op: Operation) -> list[str]:
    """The reads of ``tools`` that give the ``id`` ``op`` acts on: the lists of its records (its app and entity, an
    action that starts with «list») and the reads its description names, for an id another read gives («by its id: the
    `pending_transfer` of `hubs__business__get`»); none for a read or a write that takes no ``id``."""
    if op.kind != "command" or "id" not in op.input.model_fields:
        return []
    thing = op.name.rsplit(".", 1)[0]
    said = description(op)
    return [
        name
        for name, read in tools.items()
        if read.kind == "query" and (_lists(name, thing) or f"`{tool_name(name)}`" in said)
    ]


def _lists(name: str, thing: str) -> bool:
    """Whether the read ``name`` lists the records of ``thing`` (an app and entity)."""
    entity, action = name.rsplit(".", 1)
    return entity == thing and action.startswith("list")


def with_id_sources(tools: dict[str, Operation], offered: list[Operation], places: int) -> list[Operation]:
    """``offered`` with each write's ``id_sources`` right after it, in ``places``: a write whose read does not fit gives
    its place to the next tool. Its last tool, the search of the rest, stays last."""
    *ranked, search = offered
    kept: list[Operation] = []
    for op in ranked:
        taken = {kept_op.name for kept_op in kept}
        group = [op, *(tools[name] for name in id_sources(tools, op) if name not in taken and name != op.name)]
        if op.name not in taken and len(kept) + len(group) <= places:
            kept.extend(group)
    return [*kept, search]
