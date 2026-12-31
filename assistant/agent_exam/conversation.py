"""One case answered by one model as the agent would, through the gateway's client of its provider.

A reply is the model's turn and, while it asks for tools, the server's answers (``Storefront``) and another round, up
to ``MAX_ROUNDS``: what it finally said, every tool it called, the tokens of all its rounds and the time from the
first request to the last event. A provider's failure, an answer cut by the output limit and a model that never stops
asking for tools end it with an ``error``. A ``Session`` asks every case to every model and level, a few at a time,
and grades each reply; a reply already ``known`` (from an earlier run) is graded again without asking the model.
"""

import asyncio
import time
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field

from assistant.agent_exam.casebook import Call, Case, grade
from assistant.agent_exam.storefront import Storefront
from assistant.providers.base import Provider, Reasoning, TurnRequest
from assistant.usage_cost import Tokens

MAX_ROUNDS = 8
#: The errors that are the model's own doing (an answer cut short, a loop of tools), not its provider's.
MODEL_FAILURES = ("output_limit", "too_many_rounds")
#: The gateway's own output limit for a turn (``TurnRequest``); what the model thinks counts within it.
MAX_TOKENS = 4096


@dataclass(frozen=True)
class Reply:
    text: str
    calls: tuple[Call, ...]
    tokens: Tokens
    rounds: int
    latency_ms: int
    error: str = ""


@dataclass(frozen=True)
class Asker:
    """A model at a reasoning level, and the client that asks it."""

    model_id: str
    level: Reasoning
    provider: Provider


@dataclass(frozen=True)
class Result:
    """One reply of one model at one level, graded."""

    model_id: str
    level: str
    case: Case
    reply: Reply
    failures: tuple[str, ...]


@dataclass
class Round:
    """What one turn of the model gave: its text, the tools it asked for, its tokens and why it stopped."""

    text: str = ""
    asked: list[dict] = field(default_factory=list)
    tokens: Tokens = field(default_factory=Tokens)
    reason: str = ""
    error: str = ""


async def one_round(provider: Provider, request: TurnRequest) -> Round:
    found = Round()
    async for event in provider.stream_turn(request):
        if event.type == "text_delta":
            found.text += event.payload["text"]
        elif event.type == "tool_call":
            found.asked.append(event.payload)
        elif event.type == "usage":
            found.tokens = Tokens.of(event.payload)
        elif event.type == "error":
            found.error = event.payload["message"]
        elif event.type == "finish":
            found.reason = event.payload["reason"]
    if not found.error and found.reason == "length" and not found.asked:
        found.error = "output_limit"
    return found


async def answer(
    asker: Asker,
    case: Case,
    shop: Storefront,
    *,
    max_rounds: int = MAX_ROUNDS,
    clock: Callable[[], float] = time.monotonic,
) -> Reply:
    started = clock()
    messages = [dict(message) for message in case.messages]
    calls: list[Call] = []
    tokens = Tokens()
    for rounds in range(1, max_rounds + 1):
        request = TurnRequest(model_id=asker.model_id, messages=messages, tools=shop.tools, system=shop.system(case), max_tokens=MAX_TOKENS, reasoning=asker.level)
        found = await one_round(asker.provider, request)
        tokens += found.tokens
        if found.error or not found.asked:
            return Reply(found.text, tuple(calls), tokens, rounds, elapsed(clock, started), found.error)
        messages.append({"role": "assistant", "content": found.text, "tool_calls": [tool_call(asked) for asked in found.asked]})
        for asked in found.asked:
            result, call = shop.answer(case, asked["name"], asked["arguments"])
            calls.append(call)
            messages.append({"role": "tool", "tool_call_id": asked["call_id"], "content": result})
    return Reply("", tuple(calls), tokens, max_rounds, elapsed(clock, started), "too_many_rounds")


@dataclass
class Session:
    """One run of the exam over a business: at most ``concurrency`` replies asked at once, the replies already
    ``known`` by ``(model, level, case id)``, and ``on_reply``, which hears each one as it ends."""

    shop: Storefront
    concurrency: int = 6
    known: Mapping[tuple[str, str, str], Reply] = field(default_factory=dict)
    on_reply: Callable[[Result], None] | None = None

    async def ask_all(self, cases: Iterable[Case], askers: Iterable[Asker]) -> list[Result]:
        """Every case answered by every asker, graded; in the order of the askers and then of the cases."""
        gate = asyncio.Semaphore(self.concurrency)
        cases = list(cases)
        return list(await asyncio.gather(*(self.ask(gate, asker, case) for asker in askers for case in cases)))

    async def ask(self, gate: asyncio.Semaphore, asker: Asker, case: Case) -> Result:
        reply = self.known.get((asker.model_id, asker.level, case.id))
        if reply is None:
            async with gate:
                reply = await answer(asker, case, self.shop)
        failures = tuple(grade(case, reply.text, reply.calls, reply.error, self.shop.allowed(case)))
        result = Result(asker.model_id, asker.level, case, reply, failures)
        if self.on_reply is not None:
            self.on_reply(result)
        return result


def tool_call(asked: dict) -> dict:
    """A tool the model asked for, as the conversation keeps it (the canonical Chat Completions shape)."""
    return {"id": asked["call_id"], "type": "function", "function": {"name": asked["name"], "arguments": asked["arguments"]}}


def elapsed(clock: Callable[[], float], started: float) -> int:
    return int((clock() - started) * 1000)
