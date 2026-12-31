"""The agent exam's results as tables: a row per model and reasoning level (``tally`` and ``table``) and the grid of
which case each one failed and why (``grid``).

A row says how many cases the model got right, in all and by kind; the tokens and the cost of an average reply, all
its rounds together, at the model's prices, and that cost again with a cold cache (all the input at the input price,
as when a business's conversations are too far apart for the provider to keep it); the median and the 90th percentile of its latency. A reply its provider failed to give says nothing of the model: it is counted
apart and left out of the rest; a loop of tools or an answer cut short is the model's failure, and counts.
"""

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from decimal import Decimal

from assistant import usage_cost
from assistant.agent_exam.conversation import MODEL_FAILURES, Result
from assistant.agent_exam.reach import Candidate, Prices
from assistant.usage_cost import Tokens


@dataclass
class Row:
    candidate: Candidate
    level: str
    passed: int = 0
    total: int = 0
    errors: int = 0
    by_kind: dict[str, tuple[int, int]] = field(default_factory=dict)
    tokens: Tokens = field(default_factory=Tokens)
    cost_usd: Decimal = Decimal(0)
    cold_cost_usd: Decimal = Decimal(0)
    latencies: list[int] = field(default_factory=list)

    @property
    def replies(self) -> int:
        return self.total

    @property
    def cost_per_reply_usd(self) -> Decimal:
        return self.cost_usd / self.total if self.total else Decimal(0)

    @property
    def p50_seconds(self) -> float:
        return percentile(self.latencies, 50) / 1000

    @property
    def p90_seconds(self) -> float:
        return percentile(self.latencies, 90) / 1000

    def add(self, result: Result, prices: Prices) -> None:
        if result.reply.error and result.reply.error not in MODEL_FAILURES:
            self.errors += 1
            return
        right = not result.failures
        self.total += 1
        self.passed += right
        passed, total = self.by_kind.get(result.case.kind, (0, 0))
        self.by_kind[result.case.kind] = (passed + right, total + 1)
        self.tokens += result.reply.tokens
        self.cost_usd += usage_cost.cost(prices, result.reply.tokens)
        uncached = Tokens(input=result.reply.tokens.input, output=result.reply.tokens.output)
        self.cold_cost_usd += usage_cost.cost(prices, uncached)
        self.latencies = sorted([*self.latencies, result.reply.latency_ms])


def tally(results: Iterable[Result], candidates: Iterable[Candidate], prices: Mapping[str, Prices]) -> list[Row]:
    """A row per candidate and level that has results, in the order of the candidates and of the levels."""
    results = list(results)
    rows = []
    for candidate in candidates:
        levels = dict.fromkeys(result.level for result in results if result.model_id == candidate.model_id)
        for level in levels:
            row = Row(candidate, level)
            for result in results:
                if (result.model_id, result.level) == (candidate.model_id, level):
                    row.add(result, prices[candidate.model_id])
            rows.append(row)
    return rows


def table(rows: Iterable[Row], *, usd_per_eur: Decimal, kinds: Iterable[str]) -> str:
    kinds = list(kinds)
    head = ["Model", "Tier", "Reasoning", "Right", *kinds, "Input", "Cache read", "Cache write", "Output", "Reasoning tokens"]
    head += ["USD per reply", "EUR per 1,000 replies", "EUR per 1,000 replies, cold cache", "p50 s", "p90 s", "Provider errors"]
    lines = [cells(head), cells(["---"] * len(head))]
    for row in rows:
        per_reply = row.cost_per_reply_usd
        cold = row.cold_cost_usd / row.total if row.total else Decimal(0)
        figures = [f"{row.candidate.family} {row.candidate.model_id}", row.candidate.tier, row.level, share(row.passed, row.total, percent=True)]
        figures += [share(*row.by_kind[kind]) if kind in row.by_kind else "-" for kind in kinds]
        figures += [mean(getattr(row.tokens, name), row.replies) for name in ("input", "cache_read", "cache_write", "output", "reasoning")]
        figures += [f"{per_reply:.6f}", thousand(per_reply, usd_per_eur), thousand(cold, usd_per_eur)]
        figures += [f"{row.p50_seconds:.1f}", f"{row.p90_seconds:.1f}", str(row.errors)]
        lines.append(cells(figures))
    return "\n".join(lines)


def grid(results: Iterable[Result], rows: Iterable[Row]) -> str:
    """A line per case, in the order they were asked: ✓ for a right reply, its failures otherwise, ``-`` not asked."""
    rows = list(rows)
    seen = {(result.case.id, result.model_id, result.level): result.failures for result in results}
    cases = dict.fromkeys(case_id for case_id, _, _ in seen)
    columns = [(row.candidate.model_id, row.level) for row in rows]
    lines = [cells(["Case", *(f"{model} {level}" for model, level in columns)]), cells(["---"] * (len(columns) + 1))]
    for case_id in cases:
        marks = [mark(seen.get((case_id, model, level))) for model, level in columns]
        lines.append(cells([case_id, *marks]))
    return "\n".join(lines)


def mark(failures: tuple[str, ...] | None) -> str:
    if failures is None:
        return "-"
    return ", ".join(failures) or "✓"


def percentile(values: list[int], rank: int) -> int:
    """The nearest-rank percentile of sorted ``values`` (0 for none)."""
    if not values:
        return 0
    return values[max(0, math.ceil(rank / 100 * len(values)) - 1)]


def share(right: int, of: int, *, percent: bool = False) -> str:
    if not percent:
        return f"{right}/{of}"
    return f"{right}/{of} ({round(100 * right / of) if of else 0} %)"


def thousand(per_reply_usd: Decimal, usd_per_eur: Decimal) -> str:
    """Euros of a thousand replies."""
    return f"{per_reply_usd / usd_per_eur * 1000:.2f}"


def mean(total: int, count: int) -> str:
    return str(round(total / count)) if count else "0"


def cells(values: Iterable[str]) -> str:
    return "| " + " | ".join(values) + " |"
