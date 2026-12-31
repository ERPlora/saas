"""What a turn of the assistant or of the agent produced, for the door to answer and record after it: its text, the Hub's
tool calls, the pages erplora.com's own tools brought and what each model that answered spent, with that model's prices
(``record_spent`` keeps it on the caller's rows)."""

from dataclasses import dataclass, field
from decimal import Decimal

from assistant import services, usage_cost
from assistant.schemas import Caller, RouteCandidate, UsageRecordIn
from assistant.services.platform_actor import platform_context
from assistant.usage_cost import Tokens


@dataclass
class Spent:
    """What one model spent in a turn: its tokens and their cost (USD, with its prices)."""

    tokens: Tokens = Tokens()
    cost: Decimal = Decimal("0")


@dataclass
class Outcome:
    """What a turn produced, for the door to answer and record after it."""

    text: str = ""
    calls: list[dict] = field(default_factory=list)
    #: What each model that answered spent, by its name at the provider: a fallback may answer a later round.
    spent: dict[str, Spent] = field(default_factory=dict)
    #: The pages erplora.com's own tools brought, for the line below an answer that names none of them.
    sources: list[str] = field(default_factory=list)
    answered: bool = False
    web: bool = False
    error: dict | None = None

    @property
    def tokens_input(self) -> int:
        return sum(spent.tokens.input for spent in self.spent.values())

    @property
    def tokens_output(self) -> int:
        return sum(spent.tokens.output for spent in self.spent.values())

    def write(self, piece: str, *, opens_round: bool) -> str:
        """Add ``piece`` to the text and give back what was added. The first words of a round start a paragraph of
        their own below what an earlier round of the turn said: one blank line, never two."""
        if opens_round and self.text and not self.text.endswith("\n\n"):
            piece = ("\n" if self.text.endswith("\n") else "\n\n") + piece
        self.text += piece
        return piece

    def add_usage(self, answering: RouteCandidate, tokens: Tokens) -> None:
        spent = self.spent.setdefault(answering.model_id, Spent())
        spent.tokens += tokens
        spent.cost += usage_cost.cost(answering, tokens)

    def output(self) -> list[dict]:
        items: list[dict] = []
        if self.text:
            items.append({"type": "message", "content": [{"type": "output_text", "text": self.text}]})
        items.extend({"type": "function_call", **call} for call in self.calls)
        return items


def record_spent(caller: Caller, outcome: Outcome, mode: str) -> None:
    """What each model spent in the turn, on the caller's row of that model and ``mode``."""
    for model, spent in outcome.spent.items():
        if spent.tokens.input or spent.tokens.output:
            services.turn_usage.usage_record(
                platform_context(),
                UsageRecordIn(
                    caller=caller,
                    model=model,
                    mode=mode,
                    tokens_input=spent.tokens.input,
                    tokens_output=spent.tokens.output,
                    tokens_cache_read=spent.tokens.cache_read,
                    tokens_cache_write=spent.tokens.cache_write,
                    cost_usd=spent.cost,
                ),
            )
