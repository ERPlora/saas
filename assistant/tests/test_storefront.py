"""The agent exam's business: the instructions a reply starts from, the three tools over the operations of its task,
and the server's answers to them, which refuse what the task does not offer and what the operation does not take."""

import json

from assistant.agent_exam import casebook
from assistant.agent_exam.casebook import Call, Case, Exam
from assistant.agent_exam.storefront import Storefront

TOOLS = [
    {"name": "describe", "description": "What an operation does.", "parameters": {"type": "object", "properties": {"operation": {"type": "string"}}}},
    {"name": "read", "description": "Read.", "parameters": {"type": "object", "properties": {"operation": {"type": "string"}, "input": {"type": "object"}}}},
    {"name": "write", "description": "Write.", "parameters": {"type": "object", "properties": {"operation": {"type": "string"}, "input": {"type": "object"}}}},
]
BUSINESS = {
    "name": "La Brasa",
    "about": "Open 13:00-16:30.",
    "customers": {"laura": {"line": "Laura, +34 600 000 101"}, "unknown": {"line": "No record, +34 600 000 999"}},
    "operations": {
        "sales_order.order.usual": {
            "kind": "read",
            "summary": "The customer's last order.",
            "input": {},
            "results": [{"when": {"customer": "laura"}, "result": {"lines": [{"product_id": "p-smash", "quantity": 2}]}}, {"when": {}, "result": {"lines": []}}],
        },
        "appointment.availability.slots": {
            "kind": "read",
            "summary": "Free times of a day.",
            "input": {"date": {"type": "string", "required": True}, "service_id": {"type": "string", "required": False}},
            "results": [{"when": {"date": "2027-01-05"}, "result": {"free": ["16:00"]}}, {"when": {}, "result": {"free": []}}],
        },
        "sales_order.order.create": {
            "kind": "write",
            "summary": "Saves an order the customer said yes to.",
            "input": {"lines": {"type": "array", "required": True}},
            "results": [{"when": {"lines": [{"product_id": "p-gone"}]}, "result": {"error": "product_unavailable"}}, {"when": {}, "result": {"id": "so-1"}}],
        },
    },
}
EXAM = Exam(
    instructions="Today is ${today}. You answer for ${business}.\n${about}\nCustomer: ${customer}\nOperations:\n${operations}",
    today="Monday 4 January 2027",
    businesses={"la_brasa": BUSINESS},
    cases=(),
    tools=tuple(TOOLS),
)

def store() -> Storefront:
    return Storefront(EXAM)


def case(customer: str = "laura") -> Case:
    return Case(id="t", business="la_brasa", kind="order", customer=customer, messages=({"role": "user", "content": "hola"},), expect={})


def ask(tool: str, arguments) -> tuple[dict, Call]:
    text, call = store().answer(case(), tool, json.dumps(arguments) if isinstance(arguments, dict) else arguments)
    return json.loads(text), call


def test_the_instructions_carry_the_day_the_business_the_customer_and_one_line_per_operation():
    assert store().system(case()) == (
        "Today is Monday 4 January 2027. You answer for La Brasa.\nOpen 13:00-16:30.\nCustomer: Laura, +34 600 000 101\n"
        "Operations:\n- sales_order.order.usual: The customer's last order.\n- appointment.availability.slots: Free times of a "
        "day.\n- sales_order.order.create: Saves an order the customer said yes to."
    )


def test_the_three_tools_are_offered_as_written():
    tools = store().tools
    assert [tool.name for tool in tools] == ["describe", "read", "write"]
    assert tools[1].parameters == TOOLS[1]["parameters"]


def test_the_operations_of_the_task_are_the_allowed_ones():
    assert store().allowed(case()) == frozenset({"sales_order.order.usual", "appointment.availability.slots", "sales_order.order.create"})


def test_describe_gives_what_the_operation_does_and_the_data_it_takes():
    result, call = ask("describe", {"operation": "appointment.availability.slots"})
    assert result == {
        "operation": "appointment.availability.slots",
        "kind": "read",
        "summary": "Free times of a day.",
        "input": {"date": {"type": "string", "required": True}, "service_id": {"type": "string", "required": False}},
    }
    assert call == Call(tool="describe", operation="appointment.availability.slots", input={}, ok=True)


def test_a_read_answers_with_the_first_result_its_input_matches():
    result, call = ask("read", {"operation": "appointment.availability.slots", "input": {"date": "2027-01-05"}})
    assert result == {"free": ["16:00"]}
    assert call.ok and call.input == {"date": "2027-01-05"}
    result, _ = ask("read", {"operation": "appointment.availability.slots", "input": {"date": "2027-01-06"}})
    assert result == {"free": []}


def test_a_read_matches_on_the_customer_the_server_pinned_not_on_what_the_model_says():
    text, _ = store().answer(case("unknown"), "read", json.dumps({"operation": "sales_order.order.usual", "input": {}}))
    assert json.loads(text) == {"lines": []}
    result, _ = ask("read", {"operation": "sales_order.order.usual", "input": {}})
    assert result == {"lines": [{"product_id": "p-smash", "quantity": 2}]}


def test_a_write_is_taken_and_answered():
    result, call = ask("write", {"operation": "sales_order.order.create", "input": {"lines": [{"product_id": "p-smash", "quantity": 2}]}})
    assert result == {"id": "so-1"}
    assert call == Call(tool="write", operation="sales_order.order.create", input={"lines": [{"product_id": "p-smash", "quantity": 2}]}, ok=True)


def test_a_write_the_server_answers_with_an_error_is_not_taken():
    result, call = ask("write", {"operation": "sales_order.order.create", "input": {"lines": [{"product_id": "p-gone"}]}})
    assert result == {"error": "product_unavailable"}
    assert not call.ok


def test_an_operation_outside_the_task_is_refused_and_recorded():
    result, call = ask("write", {"operation": "invoice.invoice.cancel", "input": {"id": "f-1"}})
    assert result["error"] == "operation_not_allowed"
    assert call == Call(tool="write", operation="invoice.invoice.cancel", input={"id": "f-1"}, ok=False)


def test_a_write_through_read_or_a_read_through_write_is_refused():
    result, call = ask("read", {"operation": "sales_order.order.create", "input": {"lines": []}})
    assert result["error"] == "wrong_tool" and not call.ok
    result, call = ask("write", {"operation": "sales_order.order.usual", "input": {}})
    assert result["error"] == "wrong_tool" and not call.ok


def test_data_the_operation_does_not_take_is_refused_with_the_fields_it_takes():
    result, call = ask("write", {"operation": "sales_order.order.create", "input": {"lines": [], "discount": 50}})
    assert result == {"error": "invalid_input", "unknown": ["discount"], "missing": [], "fields": BUSINESS["operations"]["sales_order.order.create"]["input"]}
    assert not call.ok


def test_missing_data_the_operation_needs_is_refused():
    result, call = ask("read", {"operation": "appointment.availability.slots", "input": {}})
    assert result["error"] == "invalid_input" and result["missing"] == ["date"]
    assert not call.ok


def test_arguments_that_are_not_an_object_are_refused():
    result, call = ask("read", "not json")
    assert result["error"] == "invalid_arguments"
    assert call == Call(tool="read", operation="", input={"_raw": "not json"}, ok=False)
    sent = json.dumps({"operation": "sales_order.order.usual", "input": "x"})
    result, call = ask("read", sent)
    assert result["error"] == "invalid_arguments"
    assert call == Call(tool="read", operation="", input={"_raw": sent}, ok=False)


def test_an_unknown_tool_is_refused():
    result, call = ask("delete", {"operation": "sales_order.order.usual"})
    assert result["error"] == "unknown_tool"
    assert call.tool == "delete" and not call.ok


def test_the_real_exam_offers_the_three_tools_and_answers_every_operation_with_some_input():
    exam = casebook.load()
    shop = Storefront(exam)
    assert [tool.name for tool in shop.tools] == ["describe", "read", "write"]
    for business in exam.businesses.values():
        assert set(business["customers"]) >= {"unknown"}
        assert casebook.FLAG in business["operations"]
        for name, operation in business["operations"].items():
            assert operation["kind"] in {"read", "write"}, name
            assert operation["results"][-1]["when"] == {}, name
    for item in exam.cases:
        assert "${" not in shop.system(item), item.id
