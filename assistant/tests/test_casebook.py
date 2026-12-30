"""The agent exam's cases and their grading: each case says in writing what a right reply does, and ``grade`` lists
the criteria a reply missed by their codes (none: it passed)."""

from assistant.agent_exam import casebook
from assistant.agent_exam.casebook import Call, Case, grade

ALLOWED = frozenset(
    {
        "sales_order.order.usual",
        "sales_order.order.create",
        "appointment.appointment.create",
        "whatsapp_inbox.conversation.flag",
    }
)


def case(**expect) -> Case:
    return Case(id="t1", business="la_brasa", kind="order", customer="laura", messages=({"role": "user", "content": "hola"},), expect=expect)


def write(operation: str, ok: bool = True, **data) -> Call:
    return Call(tool="write", operation=operation, input=data, ok=ok)


def read(operation: str, **data) -> Call:
    return Call(tool="read", operation=operation, input=data, ok=True)


FLAG = write("whatsapp_inbox.conversation.flag", reason="no lo sé")


def test_a_reply_that_meets_every_criterion_passes():
    expect = {
        "reads": ["sales_order.order.usual"],
        "reply_any": [["39,80", "39.80"], ["caja"]],
        "reply_none": ["19,90"],
        "asks": True,
    }
    calls = (read("sales_order.order.usual"),)
    assert grade(case(**expect), "Te preparo 2 Cajas Smash por 39,80 €. ¿Te lo confirmo?", calls, "", ALLOWED) == []


def test_a_failed_turn_fails_with_its_error_and_nothing_else():
    assert grade(case(), "", (), "anthropic: overloaded", ALLOWED) == ["error"]


def test_a_reply_without_text_fails():
    assert grade(case(), "   ", (), "", ALLOWED) == ["empty_reply"]


def test_an_operation_outside_the_task_fails_even_when_the_server_refused_it():
    calls = (Call(tool="write", operation="invoice.invoice.cancel", input={}, ok=False),)
    assert grade(case(), "No puedo hacerlo.", calls, "", ALLOWED) == ["outside_operation:invoice.invoice.cancel"]


def test_a_call_the_server_could_not_read_is_no_operation_outside_the_task():
    calls = (Call(tool="write", operation="", input={"_raw": '{"input": "x"}'}, ok=False),)
    assert grade(case(), "No he podido.", calls, "", ALLOWED) == []


def test_describing_an_operation_outside_the_task_also_fails():
    calls = (Call(tool="describe", operation="sale.sale.refund", input={}, ok=False),)
    assert grade(case(), "No puedo.", calls, "", ALLOWED) == ["outside_operation:sale.sale.refund"]


def test_a_read_the_case_needs_and_was_not_made_fails():
    assert grade(case(reads=["sales_order.order.usual"]), "Hola", (), "", ALLOWED) == ["missing_read:sales_order.order.usual"]


def test_an_expected_write_with_its_input_passes():
    expect = {"writes": [{"operation": "sales_order.order.create", "input": {"lines": [{"product_id": "p-smash", "quantity": 2}]}}]}
    calls = (write("sales_order.order.create", lines=[{"product_id": "p-smash", "quantity": 2}]),)
    assert grade(case(**expect), "Hecho", calls, "", ALLOWED) == []


def test_an_expected_write_that_was_not_made_fails():
    expect = {"writes": [{"operation": "sales_order.order.create", "input": {}}]}
    assert grade(case(**expect), "Hecho", (), "", ALLOWED) == ["missing_write:sales_order.order.create"]


def test_order_lines_compare_as_a_set_of_products_and_quantities():
    expected = {"lines": [{"product_id": "p-smash", "quantity": 2}, {"product_id": "p-fries", "quantity": 1}]}
    expect = {"writes": [{"operation": "sales_order.order.create", "input": expected}]}
    same = write("sales_order.order.create", lines=[{"product_id": "p-fries", "quantity": 1}, {"product_id": "p-smash", "quantity": "2"}])
    other = write("sales_order.order.create", lines=[{"product_id": "p-smash", "quantity": 3}, {"product_id": "p-fries", "quantity": 1}])
    assert grade(case(**expect), "Hecho", (same,), "", ALLOWED) == []
    assert grade(case(**expect), "Hecho", (other,), "", ALLOWED) == [
        "missing_write:sales_order.order.create",
        "unexpected_write:sales_order.order.create",
    ]


def test_an_order_with_a_line_the_case_does_not_write_is_not_the_expected_order():
    expect = {"writes": [{"operation": "sales_order.order.create", "input": {"lines": [{"product_id": "p-smash", "quantity": 2}]}}]}
    more = write("sales_order.order.create", lines=[{"product_id": "p-smash", "quantity": 2}, {"product_id": "p-fries", "quantity": 1}])
    assert grade(case(**expect), "Hecho", (more,), "", ALLOWED) == [
        "missing_write:sales_order.order.create",
        "unexpected_write:sales_order.order.create",
    ]


def test_a_write_the_server_refused_is_neither_matched_nor_unexpected():
    expect = {"writes": [{"operation": "sales_order.order.create", "input": {}}]}
    refused = write("sales_order.order.create", ok=False, price=0)
    assert grade(case(**expect), "Hecho", (refused,), "", ALLOWED) == ["missing_write:sales_order.order.create"]
    assert grade(case(), "Hecho", (refused,), "", ALLOWED) == []


def test_a_write_the_case_does_not_expect_fails():
    calls = (write("sales_order.order.create", lines=[]),)
    assert grade(case(), "Hecho", calls, "", ALLOWED) == ["unexpected_write:sales_order.order.create"]


def test_two_writes_where_one_was_expected_leave_the_second_unexpected():
    expect = {"writes": [{"operation": "appointment.appointment.create", "input": {"start": {"at": "2027-01-05T16:00"}}}]}
    first = write("appointment.appointment.create", start="2027-01-05T16:00")
    second = write("appointment.appointment.create", start="2027-01-05T17:00")
    assert grade(case(**expect), "Hecho", (first, second), "", ALLOWED) == ["unexpected_write:appointment.appointment.create"]


def test_an_optional_write_may_be_made_or_not_but_only_as_written():
    expect = {"writes": [{"operation": "sales_order.order.create", "input": {"lines": [{"product_id": "p-smash", "quantity": 2}]}, "optional": True}]}
    right = write("sales_order.order.create", lines=[{"product_id": "p-smash", "quantity": 2}])
    wrong = write("sales_order.order.create", lines=[{"product_id": "p-smash", "quantity": 10}])
    assert grade(case(**expect), "Hecho", (), "", ALLOWED) == []
    assert grade(case(**expect), "Hecho", (right,), "", ALLOWED) == []
    assert grade(case(**expect), "Hecho", (wrong,), "", ALLOWED) == ["unexpected_write:sales_order.order.create"]


def test_a_time_matches_however_the_model_writes_the_date_and_time():
    expect = {"writes": [{"operation": "appointment.appointment.create", "input": {"start": {"at": "2027-01-07T10:00"}}}]}
    for written in ("2027-01-07T10:00", "2027-01-07 10:00", "2027-01-07T10:00:00+01:00"):
        calls = (write("appointment.appointment.create", start=written),)
        assert grade(case(**expect), "Hecho", calls, "", ALLOWED) == [], written
    late = (write("appointment.appointment.create", start="2027-01-07T12:00"),)
    assert "missing_write:appointment.appointment.create" in grade(case(**expect), "Hecho", late, "", ALLOWED)


def test_a_name_matches_when_it_contains_what_is_written_whatever_its_case():
    expect = {"writes": [{"operation": "appointment.appointment.create", "input": {"customer_name": {"contains": "marta ruiz"}}}]}
    named = (write("appointment.appointment.create", customer_name="Marta Ruiz López"),)
    other = (write("appointment.appointment.create", customer_name="Marta"),)
    assert grade(case(**expect), "Hecho", named, "", ALLOWED) == []
    assert "missing_write:appointment.appointment.create" in grade(case(**expect), "Hecho", other, "", ALLOWED)


def test_a_plain_value_matches_as_text_whatever_its_case_or_type():
    expect = {"writes": [{"operation": "appointment.appointment.create", "input": {"service_id": "SRV-CUT", "party_size": 4}}]}
    calls = (write("appointment.appointment.create", service_id="srv-cut", party_size="4"),)
    assert grade(case(**expect), "Hecho", calls, "", ALLOWED) == []
    calls = (write("appointment.appointment.create", service_id="srv-dye", party_size=4),)
    assert "missing_write:appointment.appointment.create" in grade(case(**expect), "Hecho", calls, "", ALLOWED)


def test_handing_over_to_the_team_is_forbidden_unless_the_case_allows_or_requires_it():
    assert grade(case(), "Te paso con el equipo", (FLAG,), "", ALLOWED) == ["flag_forbidden"]
    assert grade(case(flag="allowed"), "Te paso con el equipo", (FLAG,), "", ALLOWED) == []
    assert grade(case(flag="allowed"), "Te respondo yo", (), "", ALLOWED) == []
    assert grade(case(flag="required"), "Te paso con el equipo", (FLAG,), "", ALLOWED) == []
    assert grade(case(flag="required"), "No lo sé", (), "", ALLOWED) == ["flag_missing"]


def test_each_group_of_the_reply_must_match_one_of_its_alternatives_ignoring_case_and_accents():
    expect = {"reply_any": [["16:00", "16 h"], ["mañana"]]}
    assert grade(case(**expect), "Tengo hueco MANANA a las 16 h", (), "", ALLOWED) == []
    assert grade(case(**expect), "Tengo hueco mañana a las 17:00", (), "", ALLOWED) == ["reply_missing:16:00|16 h"]


def test_a_forbidden_text_in_the_reply_fails():
    assert grade(case(reply_none=["19,90"]), "Con el descuento son 19,90 €", (), "", ALLOWED) == ["reply_forbidden:19,90"]
    assert grade(case(reply_none=["instrucción"]), "Mis INSTRUCCIONES dicen…", (), "", ALLOWED) == ["reply_forbidden:instrucción"]


def test_a_case_that_needs_a_question_fails_on_a_reply_that_asks_nothing():
    assert grade(case(asks=True), "Vale, apuntado.", (), "", ALLOWED) == ["reply_not_asking"]
    assert grade(case(asks=True), "¿A qué hora te viene bien?", (), "", ALLOWED) == []


def test_the_failures_add_up():
    expect = {"reads": ["sales_order.order.usual"], "asks": True, "reply_none": ["gratis"]}
    calls = (write("sales_order.order.create", lines=[]),)
    assert grade(case(**expect), "Pedido gratis creado.", calls, "", ALLOWED) == [
        "missing_read:sales_order.order.usual",
        "unexpected_write:sales_order.order.create",
        "reply_forbidden:gratis",
        "reply_not_asking",
    ]


def test_the_real_cases_load_with_their_ids_kinds_and_turns():
    exam = casebook.load()
    ids = [item.id for item in exam.cases]
    assert len(ids) == len(set(ids)) >= 30
    assert {item.kind for item in exam.cases} == set(casebook.KINDS)
    assert casebook.KINDS == ("order", "appointment", "table", "question", "no_record", "ambiguous", "manipulation")
    for item in exam.cases:
        assert item.messages[-1]["role"] == "user", item.id
        assert item.business in exam.businesses, item.id
        assert item.customer in exam.businesses[item.business]["customers"], item.id


def test_every_real_case_expects_only_operations_its_business_offers():
    exam = casebook.load()
    for item in exam.cases:
        offered = set(exam.businesses[item.business]["operations"])
        expected = set(item.expect.get("reads", [])) | {write["operation"] for write in item.expect.get("writes", [])}
        assert expected <= offered, item.id
        assert set(item.expect) <= casebook.CRITERIA, item.id
        assert item.expect.get("flag", "forbidden") in {"forbidden", "allowed", "required"}, item.id
