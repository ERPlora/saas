"""The business a model answers for in the agent exam, and the server behind its tools.

The model gets the three tools the agent has: ``describe`` an operation of its task, ``read`` and ``write`` through
one. The server answers from ``exam.json`` as the Hub would: an operation outside the business's task is refused, so is
a read made through ``write`` (or the other way round), data the operation does not take and data it needs that is
missing; otherwise the answer is the first of the operation's ``results`` whose ``when`` fits the input, with the
customer the server pinned (never one the model names), and one with an ``error`` (a time already taken) is not taken.
Every call is kept for the grading; one the server could not read keeps what the model sent (``_raw``).
"""

import json
from string import Template
from typing import Any

from assistant.agent_exam.casebook import Call, Case, Exam, fits
from assistant.providers.base import ToolSpec

TOOLS = ("describe", "read", "write")


class Storefront:
    def __init__(self, exam: Exam):
        self.exam = exam
        self.tools = [ToolSpec(name=tool["name"], description=tool["description"], parameters=tool["parameters"]) for tool in exam.tools]

    def operations(self, case: Case) -> dict[str, dict]:
        return self.exam.businesses[case.business]["operations"]

    def allowed(self, case: Case) -> frozenset[str]:
        return frozenset(self.operations(case))

    def system(self, case: Case) -> str:
        """The instructions of the case's reply: the exam's own, with the day, the business, the customer and its
        operations, one line each."""
        business = self.exam.businesses[case.business]
        lines = "\n".join(f"- {name}: {operation['summary']}" for name, operation in business["operations"].items())
        return Template(self.exam.instructions).substitute(
            today=self.exam.today,
            business=business["name"],
            about=business["about"],
            customer=business["customers"][case.customer]["line"],
            operations=lines,
        )

    def answer(self, case: Case, tool: str, arguments: str) -> tuple[str, Call]:
        """``(the tool's result as JSON, the call as it is kept)``."""
        try:
            given = json.loads(arguments or "{}")
        except ValueError:
            given = None
        if not isinstance(given, dict) or not isinstance(given.get("input", {}), dict):
            return reply({"error": "invalid_arguments"}), Call(tool=tool, operation="", input={"_raw": arguments}, ok=False)
        name, data = str(given.get("operation") or ""), given.get("input") or {}
        result, ok = self.result(case, tool, name, data)
        return reply(result), Call(tool=tool, operation=name, input={} if tool == "describe" else data, ok=ok)

    def result(self, case: Case, tool: str, name: str, data: dict) -> tuple[dict, bool]:
        operation = self.operations(case).get(name)
        if tool not in TOOLS:
            return {"error": "unknown_tool", "tools": list(TOOLS)}, False
        if operation is None:
            return {"error": "operation_not_allowed", "operations": sorted(self.operations(case))}, False
        if tool == "describe":
            return {"operation": name, "kind": operation["kind"], "summary": operation["summary"], "input": operation["input"]}, True
        if tool != operation["kind"]:
            return {"error": "wrong_tool", "use": operation["kind"]}, False
        unknown = sorted(set(data) - set(operation["input"]))
        missing = [field for field, spec in operation["input"].items() if spec.get("required") and field not in data]
        if unknown or missing:
            return {"error": "invalid_input", "unknown": unknown, "missing": missing, "fields": operation["input"]}, False
        seen = {**data, "customer": case.customer}
        found = next(item["result"] for item in operation["results"] if fits(item["when"], seen))
        return found, "error" not in found


def reply(result: Any) -> str:
    return json.dumps(result, ensure_ascii=False)
