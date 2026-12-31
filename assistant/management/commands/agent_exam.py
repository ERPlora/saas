"""``manage.py agent_exam --out <folder>``: the agent exam. Every case of ``assistant/agent_exam/exam.json`` is answered
by each candidate model at each reasoning level it has, as the agent would, through the gateway's clients; each reply is
graded by its case's written criteria. The folder gets every reply (``results.json``) and the tables (``report.md``).

The keys come from the environment (``OPENAI_API_KEY`` and ``OPENROUTER_API_KEY``), the prices from OpenRouter's list
(or ``--prices``, a copy of it) and the euro from the European Central Bank's rate of the day (or ``--usd-per-eur``).
``--resume`` takes the ``results.json`` of an earlier run and asks again only what its provider failed to answer.
It spends the providers' money: it is run by hand, never by the test suite.
"""

import asyncio
import json
import re
from datetime import UTC, datetime
from decimal import Decimal
from os import environ
from pathlib import Path

import httpx
from django.core.management.base import BaseCommand, CommandError

from assistant.agent_exam import casebook, reach, scorecard
from assistant.agent_exam.casebook import Call
from assistant.agent_exam.conversation import MODEL_FAILURES, Asker, Reply, Result, Session
from assistant.agent_exam.storefront import Storefront
from assistant.usage_cost import Tokens

#: The European Central Bank's reference rates of the day.
ECB_RATES = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"


class Command(BaseCommand):
    help = "Asks the agent exam's WhatsApp cases to each candidate model at each reasoning level and writes the results."

    def add_arguments(self, parser):
        parser.add_argument("--out", required=True, help="The folder for results.json and report.md.")
        parser.add_argument("--models", default="", help="Comma-separated model names; every candidate if empty.")
        parser.add_argument("--levels", default=",".join(reach.LEVELS), help="Comma-separated reasoning levels.")
        parser.add_argument("--cases", default="", help="Comma-separated case ids; every case if empty.")
        parser.add_argument("--concurrency", type=int, default=6, help="Replies asked at once.")
        parser.add_argument("--prices", default="", help="A saved copy of OpenRouter's list of models, instead of fetching it.")
        parser.add_argument("--usd-per-eur", default="", help="Dollars per euro, instead of the European Central Bank's rate.")
        parser.add_argument("--resume", default="", help="The results.json of an earlier run: all but the replies its provider failed are kept.")

    def handle(self, *args, **options):
        exam = casebook.load()
        candidates = chosen(options["models"], reach.CANDIDATES, lambda item: item.model_id, "model")
        levels = chosen(options["levels"], reach.OPENAI_LEVELS, lambda item: item, "reasoning level")
        cases = chosen(options["cases"], exam.cases, lambda item: item.id, "case")
        try:
            clients = {candidate.model_id: reach.client(candidate, environ) for candidate in candidates}
            prices = reach.prices(listing(options["prices"]), candidates)
        except (reach.MissingKey, reach.MissingPrice) as problem:
            raise CommandError(str(problem)) from None
        usd_per_eur = Decimal(options["usd_per_eur"]) if options["usd_per_eur"] else ecb_usd_per_eur()
        askers = [Asker(item.model_id, level, clients[item.model_id]) for item in candidates for level in levels if level in item.levels]
        session = Session(Storefront(exam), options["concurrency"], earlier_replies(options["resume"]), self.heard)
        results = asyncio.run(session.ask_all(cases, askers))
        out = Path(options["out"])
        out.mkdir(parents=True, exist_ok=True)
        ran_at = datetime.now(UTC).isoformat(timespec="seconds")
        (out / "results.json").write_text(json.dumps(saved(results, prices, usd_per_eur, ran_at), ensure_ascii=False, indent=1), encoding="utf-8")
        rows = scorecard.tally(results, candidates, prices)
        (out / "report.md").write_text(report(rows, results, prices, usd_per_eur, ran_at), encoding="utf-8")
        self.stdout.write(f"{len(results)} replies: {out / 'report.md'}")

    def heard(self, result: Result) -> None:
        verdict = ", ".join(result.failures) or "ok"
        self.stdout.write(f"{result.model_id} {result.level} {result.case.id}: {verdict} ({result.reply.latency_ms} ms)")


def chosen(names: str, known, name_of, what: str) -> list:
    """The items named (comma-separated, in the order they are known), or all of them; ``CommandError`` for a name it
    does not know."""
    by_name = {name_of(item): item for item in known}
    wanted = [name.strip() for name in names.split(",") if name.strip()]
    for name in wanted:
        if name not in by_name:
            raise CommandError(f"Unknown {what}: {name} (known: {', '.join(by_name)})")
    return [item for name, item in by_name.items() if not wanted or name in wanted]


def earlier_replies(path: str) -> dict[tuple[str, str, str], Reply]:
    """The replies of an earlier run's ``results.json``, by ``(model, level, case id)``, but those its provider failed:
    a model that looped or was cut short keeps its failure."""
    if not path:
        return {}
    entries = json.loads(Path(path).read_text(encoding="utf-8"))["replies"]
    return {
        (entry["model_id"], entry["level"], entry["case"]): Reply(
            text=entry["text"],
            calls=tuple(Call(**call) for call in entry["calls"]),
            tokens=Tokens(**entry["tokens"]),
            rounds=entry["rounds"],
            latency_ms=entry["latency_ms"],
            error=entry["error"],
        )
        for entry in entries
        if entry["error"] in ("", *MODEL_FAILURES)
    }


def listing(path: str) -> dict:
    if path:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    response = httpx.get(reach.LISTING, timeout=30)
    response.raise_for_status()
    return response.json()


def ecb_usd_per_eur() -> Decimal:
    response = httpx.get(ECB_RATES, timeout=30)
    response.raise_for_status()
    found = re.search(r"currency=['\"]USD['\"]\s+rate=['\"]([0-9.]+)['\"]", response.text)
    if found is None:
        raise CommandError("The European Central Bank's rates do not give the dollar: pass --usd-per-eur.")
    return Decimal(found.group(1))


def saved(results: list[Result], prices: dict[str, reach.Prices], usd_per_eur: Decimal, ran_at: str) -> dict:
    """What ``results.json`` keeps: the run, the prices and every reply with its calls, tokens, time and failures."""
    return {
        "ran_at": ran_at,
        "usd_per_eur": str(usd_per_eur),
        "prices": {model: price_fields(price) for model, price in prices.items()},
        "replies": [
            {
                "model_id": result.model_id,
                "level": result.level,
                "case": result.case.id,
                "kind": result.case.kind,
                "text": result.reply.text,
                "calls": [{"tool": call.tool, "operation": call.operation, "input": call.input, "ok": call.ok} for call in result.reply.calls],
                "tokens": vars(result.reply.tokens),
                "rounds": result.reply.rounds,
                "latency_ms": result.reply.latency_ms,
                "error": result.reply.error,
                "failures": list(result.failures),
            }
            for result in results
        ],
    }


def price_fields(price: reach.Prices) -> dict:
    values = (price.price_input_per_1m, price.price_output_per_1m, price.price_cache_read_per_1m, price.price_cache_write_per_1m)
    return dict(zip(("input", "output", "cache_read", "cache_write"), (None if value is None else plain(value) for value in values), strict=True))


def plain(value: Decimal) -> str:
    """A price as a person writes it: ``10``, never ``1E+1``; ``2.5``, never ``2.50``."""
    return format(value.normalize(), "f")


def report(rows, results: list[Result], prices: dict[str, reach.Prices], usd_per_eur: Decimal, ran_at: str) -> str:
    price_lines = [scorecard.cells(["Model", "Input", "Output", "Cache read", "Cache write"]), scorecard.cells(["---"] * 5)]
    price_lines += [scorecard.cells([model, *(value or "-" for value in price_fields(price).values())]) for model, price in prices.items()]
    return "\n\n".join(
        [
            "# Agent exam",
            f"Run {ran_at}: {len({result.case.id for result in results})} cases, {len(results)} replies. 1 EUR = {usd_per_eur} USD.",
            "## Results\n\n" + scorecard.table(rows, usd_per_eur=usd_per_eur, kinds=casebook.KINDS),
            "## Prices (USD per million tokens)\n\n" + "\n".join(price_lines),
            "## Case by case\n\n" + scorecard.grid(results, rows),
        ]
    ) + "\n"
