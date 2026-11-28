"""The scan the guardrails of an app run over its code: every logging call that passes one of the app's secrets.

A logging call is a call of one of ``logging``'s levels on any logger (``logger.info(…)``); a secret is named by a
variable or an attribute anywhere inside one of its arguments.
"""

import ast
from collections.abc import Collection

LOG_CALLS = {"debug", "info", "warning", "error", "exception", "critical"}


def logged_secrets(source: str, secrets: Collection[str]) -> list[str]:
    found = []
    for call in filter(is_log_call, ast.walk(ast.parse(source))):
        for argument in [*call.args, *(keyword.value for keyword in call.keywords)]:
            names = (name_of(inner) for inner in ast.walk(argument))
            found += [f"line {call.lineno}: logs {name}" for name in names if name in secrets]
    return found


def is_log_call(node: ast.AST) -> bool:
    return isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in LOG_CALLS


def name_of(node: ast.AST) -> str | None:
    """The name a variable or an attribute reads."""
    if isinstance(node, ast.Name):
        return node.id
    return node.attr if isinstance(node, ast.Attribute) else None
