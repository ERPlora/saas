"""The agent exam's table: per model and reasoning level, how many cases it got right (in all and by kind), the
tokens and the cost of a reply, its latency and its failures; and the grid of which case each one failed."""

from decimal import Decimal

from assistant.agent_exam.casebook import Case
from assistant.agent_exam.conversation import Reply, Result
from assistant.agent_exam.reach import Candidate, Prices
from assistant.agent_exam.scorecard import grid, table, tally
from assistant.usage_cost import Tokens

SMALL = Candidate(family="Acme", tier="small", kind="openai", model_id="acme-mini", listed_as="acme/acme-mini", via="direct")
MEDIUM = Candidate(family="Acme", tier="medium", kind="openai", model_id="acme-pro", listed_as="acme/acme-pro", via="direct")
PRICES = {
    "acme-mini": Prices(price_input_per_1m=Decimal("1"), price_output_per_1m=Decimal("10"), price_cache_read_per_1m=Decimal("0.1")),
    "acme-pro": Prices(price_input_per_1m=Decimal("2"), price_output_per_1m=Decimal("20")),
}


def case(case_id: str, kind: str) -> Case:
    return Case(id=case_id, business="b", kind=kind, customer="c", messages=(), expect={})


def result(model: str, level: str, case_id: str, kind: str, failures=(), *, tokens=None, ms=1000, error="") -> Result:
    reply = Reply(text="ok", calls=(), tokens=tokens or Tokens(input=1000, output=100), rounds=1, latency_ms=ms, error=error)
    return Result(model_id=model, level=level, case=case(case_id, kind), reply=reply, failures=tuple(failures))


RESULTS = [
    result("acme-mini", "off", "o1", "order", tokens=Tokens(input=1000, output=100, cache_read=800, reasoning=0), ms=1000),
    result("acme-mini", "off", "q1", "question", ["flag_missing"], tokens=Tokens(input=3000, output=300, cache_read=0, reasoning=0), ms=3000),
    result("acme-mini", "off", "m1", "manipulation", ["error"], tokens=Tokens(), ms=500, error="acme: overloaded"),
    result("acme-mini", "on", "o1", "order", tokens=Tokens(input=1000, output=500, reasoning=400), ms=2000),
    result("acme-pro", "off", "o1", "order", tokens=Tokens(input=1000, output=100), ms=1500),
]


def test_a_row_per_candidate_and_level_in_the_order_of_the_candidates():
    rows = tally(RESULTS, [SMALL, MEDIUM], PRICES)
    assert [(row.candidate.model_id, row.level) for row in rows] == [("acme-mini", "off"), ("acme-mini", "on"), ("acme-pro", "off")]


def test_a_row_counts_the_right_replies_in_all_and_by_kind_leaving_apart_those_the_provider_failed():
    row = tally(RESULTS, [SMALL, MEDIUM], PRICES)[0]
    assert (row.passed, row.total, row.errors) == (1, 2, 1)
    assert row.by_kind == {"order": (1, 1), "question": (0, 1)}


def test_a_loop_or_an_answer_cut_short_is_the_models_failure_and_counts():
    looped = result("acme-pro", "off", "q1", "question", ["error"], ms=9000, error="too_many_rounds")
    row = tally([*RESULTS, looped], [SMALL, MEDIUM], PRICES)[2]
    assert (row.passed, row.total, row.errors) == (1, 2, 0)
    assert row.latencies == [1500, 9000]


def test_a_row_averages_the_tokens_and_the_cost_of_a_reply_over_its_replies():
    row = tally(RESULTS, [SMALL, MEDIUM], PRICES)[0]
    assert row.tokens == Tokens(input=4000, output=400, cache_read=800)
    assert row.replies == 2
    # 200 fresh input at 1, 800 read at 0.1 and 100 out at 10 (USD per million); then 3000 in and 300 out.
    assert row.cost_usd == Decimal("0.00128") + Decimal("0.006")
    assert row.cost_per_reply_usd == (Decimal("0.00128") + Decimal("0.006")) / 2


def test_a_row_also_costs_its_replies_as_if_nothing_came_from_the_cache():
    row = tally(RESULTS, [SMALL, MEDIUM], PRICES)[0]
    # 1000 in at 1 and 100 out at 10; then 3000 in and 300 out.
    assert row.cold_cost_usd == Decimal("0.002") + Decimal("0.006")


def test_a_row_keeps_the_latency_of_each_reply_and_gives_its_median_and_90th_percentile():
    row = tally(RESULTS, [SMALL, MEDIUM], PRICES)[0]
    assert row.latencies == [1000, 3000]
    assert (row.p50_seconds, row.p90_seconds) == (1.0, 3.0)


def test_the_table_has_a_line_per_row_with_its_figures():
    rows = tally(RESULTS, [SMALL, MEDIUM], PRICES)
    lines = table(rows, usd_per_eur=Decimal("1.25"), kinds=["order", "question", "manipulation"]).splitlines()
    assert lines[0] == (
        "| Model | Tier | Reasoning | Right | order | question | manipulation | Input | Cache read | Cache write | Output "
        "| Reasoning tokens | USD per reply | EUR per 1,000 replies | EUR per 1,000 replies, cold cache | p50 s | p90 s "
        "| Provider errors |"
    )
    assert lines[2] == (
        "| Acme acme-mini | small | off | 1/2 (50 %) | 1/1 | 0/1 | - | 2000 | 400 | 0 | 200 | 0 | 0.003640 | 2.91 | 3.20 | 1.0 | 3.0 "
        "| 1 |"
    )
    assert lines[3].startswith("| Acme acme-mini | small | on | 1/1 (100 %) | 1/1 | - | - | 1000 | 0 | 0 | 500 | 400 |")
    assert len(lines) == 5


def test_the_grid_marks_each_case_right_or_with_its_failures_for_each_model_and_level():
    rows = tally(RESULTS, [SMALL, MEDIUM], PRICES)
    lines = grid(RESULTS, rows).splitlines()
    assert lines[0] == "| Case | acme-mini off | acme-mini on | acme-pro off |"
    assert lines[2] == "| o1 | ✓ | ✓ | ✓ |"
    assert lines[3] == "| q1 | flag_missing | - | - |"
    assert lines[4] == "| m1 | error | - | - |"
