"""What the model is told of a value of a closed list before it sends one: beside its code, the name the panel's screens
give it, the one the card of the write and the results of the tools say (``live.assistant.screen_name``). Told only
``hub_manager``, it asked «¿Gerente o Administrador?» of a role the card then called «Encargado»."""

from functools import cache

from django.utils import translation
from live.assistant import screen_name
from live.assistant.fields import CHOICES_OF, resolved
from live.assistant.tools import input_schema
from live.operations import Operation

from base import assistant


def _names(op: Operation, datum: str, prop: dict) -> str:
    """The values of the closed list ``prop`` of ``datum`` its screens name, each with its name in the active language."""
    said = {code: screen_name(op, datum, prop.get(CHOICES_OF), code) for code in prop.get("enum", []) if code != ""}
    return ", ".join(f"{code} «{name}»" for code, name in said.items() if name is not None)


@cache
def tool_spec(op: Operation, language: str) -> dict:
    """``op`` as the gateway takes a tool, with the values of its closed lists named in ``language``."""
    spec = assistant.tool_spec(op)
    schema = input_schema(op)
    properties = dict(spec["parameters"].get("properties", {}))
    with translation.override(language):
        for datum, prop in schema.get("properties", {}).items():
            names = _names(op, datum, resolved(prop, schema.get("$defs", {})))
            if names:
                own = properties[datum].get("description", "")
                told = f"Say each value to the person only by its name on the screens, never by another word: {names}."
                properties[datum] = {**properties[datum], "description": f"{own} {told}".strip()}
    return {**spec, "parameters": {**spec["parameters"], "properties": properties}}
