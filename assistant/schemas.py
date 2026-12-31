"""Inputs and outputs of the assistant's operations. A provider's key is a ``SecretStr``: no ``repr``, dump nor
JSON of a schema shows it (only ``get_secret_value`` does, where the key is used)."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from ninja import Schema
from pydantic import Field, SecretStr, field_validator, model_validator

from assistant.providers.base import Effort, Reasoning


class ProviderRef(Schema):
    id: UUID


class ConnectionOut(Schema):
    """What a client needs to call a provider: its API, its address and its key (a secret)."""

    id: UUID
    name: str
    kind: str
    base_url: str
    api_key: SecretStr
    existing: list[str]


class ListedModel(Schema):
    """A chat model as the provider's API listed it."""

    model_id: str = Field(min_length=1, max_length=128)
    display_name: str = Field(default="", max_length=128)
    context_window: int = Field(default=0, ge=0)


class ModelSelectIn(Schema):
    provider: UUID
    listed: list[ListedModel]
    #: The ``model_id``s ticked among ``listed``.
    selected: list[str]


class ModelSelectOut(Schema):
    created: int
    kept: int
    deleted: int
    protected: int


class NoInput(Schema):
    """An operation that takes nothing."""


#: Whose model a policy chooses: the assistant's (``default``) or the agent's.
PolicySlot = Literal["default", "agent"]


class PolicyShowIn(Schema):
    slot: PolicySlot = "default"


class PolicyIn(Schema):
    slot: PolicySlot = "default"
    active_model: UUID | None = None
    fallback_model: UUID | None = None
    #: The agent's levels, how hard its model thinks for a normal reply and for a deep one; ``None`` keeps them.
    normal_effort: Effort | None = None
    deep_effort: Effort | None = None


class PolicyOut(Schema):
    active_model: UUID | None
    fallback_model: UUID | None
    updated_at: datetime | None


class ModelChoice(Schema):
    id: UUID
    label: str


class PolicyShowOut(Schema):
    active_model: UUID | None
    fallback_model: UUID | None
    normal_effort: Effort
    deep_effort: Effort
    updated_at: datetime | None
    updated_by: str
    #: The models that can be chosen: available, of an enabled provider.
    choices: list[ModelChoice]


class RouteIn(Schema):
    """The route of a turn: the policy of ``slot`` (no ``model``), or one model alone (trying it)."""

    model: UUID | None = None
    slot: PolicySlot = "default"


class RouteCandidate(Schema):
    """A model that can answer, with what its client needs (its key, a secret) and its prices (USD per 1M): those of
    its provider's cache, when typed (``None``: the input price)."""

    model: UUID
    model_id: str
    display_name: str
    provider: str
    kind: str
    base_url: str
    api_key: SecretStr
    price_input_per_1m: Decimal
    price_output_per_1m: Decimal
    price_cache_read_per_1m: Decimal | None = None
    price_cache_write_per_1m: Decimal | None = None
    supports_tools: bool
    supports_vision: bool
    #: Whether it can be made to call a given tool: it calls tools and accepts a forced one.
    supports_tool_choice: bool
    #: Whether it thinks before it answers (``AIModel.Reasoning``).
    reasoning: Reasoning = "default"


class RouteOut(Schema):
    #: In order: the model that answers, then its fallback.
    candidates: list[RouteCandidate]
    #: How hard the agent's model thinks for a normal reply and for a deep one (the policy's; the assistant reads neither).
    normal_effort: Effort = "medium"
    deep_effort: Effort = "high"


class ModelTryIn(Schema):
    """A try of a model from the admin: how long the message was and how many tools it offered, never the message."""

    model: UUID
    prompt_chars: int = Field(ge=0)
    tools: int = Field(ge=0)


class ModelTryOut(Schema):
    recorded: bool


class EncryptionRotateIn(Schema):
    #: Count what would be written again, writing nothing.
    dry_run: bool = False


class RotatedColumn(Schema):
    #: ``<app>.<Model>.<field>``.
    column: str
    rotated: int
    current: int
    #: The primary keys of the rows whose value no live key opens (never written).
    unreadable: list[str]


class EncryptionRotateOut(Schema):
    columns: list[RotatedColumn]
    rotated: int
    current: int
    unreadable: int


# --- The Hub's turn (part 2): who calls, the allowance and what it spent ------------------------------------------


class CallerIn(Schema):
    """A door's ``hub``: a business by its address or its id, or a demo by its ``demo-…`` address."""

    hub: str = Field(min_length=1, max_length=63)


class Caller(Schema):
    """Who a turn of the assistant is for: a business (``hub_id``) or a demo (``demo``, its address), through the Hub's
    doors; or an account (``user_id``), through erplora.com's own panel. Exactly one."""

    hub_id: UUID | None = None
    demo: str = ""
    user_id: UUID | None = None
    #: The business's (or the demo's) address; an account has none.
    slug: str = ""
    #: The business is ERPlora's own (``Hub.is_platform``): it has no plan.
    is_platform: bool = False

    @model_validator(mode="after")
    def _exactly_one(self) -> "Caller":
        if [self.hub_id is not None, bool(self.demo), self.user_id is not None].count(True) != 1:
            raise ValueError("a caller is exactly one of a business, a demo or an account")
        return self


class UsageOut(Schema):
    """What the caller spent of its allowance: ``used`` of ``limit`` messages, back on ``resets_at`` (UTC; ``None``
    for a demo, whose messages never come back)."""

    used: int
    limit: int
    resets_at: datetime | None
    demo: bool


class ClaimOut(UsageOut):
    """A message taken from the allowance (``claimed``), or not because none is left; ``month`` is the window it was
    taken from and ``model`` the model it was taken on (where a release gives it back)."""

    claimed: bool
    month: date
    model: str


#: Who runs the tools a turn of the Hub's assistant asks for: its server or the person's browser.
AssistantMode = Literal["server", "browser"]
#: Whose turn spent it: one of the assistant's modes, or the agent's.
UsageMode = Literal["server", "browser", "agent"]


class ClaimIn(Schema):
    """Take a message of ``caller``'s allowance for a turn that asks ``model`` (its name at the provider)."""

    caller: Caller
    model: str = Field(max_length=128)
    mode: AssistantMode = "server"


class MessageReleaseIn(Schema):
    """Give back a message taken in ``month`` on ``model`` and ``mode``: the turn failed before answering anything."""

    caller: Caller
    month: date
    model: str = Field(max_length=128)
    mode: AssistantMode = "server"


class UsageRecordIn(Schema):
    """What a turn spent with ``model``, added to this month's row of the caller, that model and that ``mode``.
    ``tokens_input`` is all of the input; ``tokens_cache_read`` and ``tokens_cache_write``, of it, what the provider's
    cache read and wrote."""

    caller: Caller
    model: str = Field(max_length=128)
    mode: UsageMode = "server"
    tokens_input: int = Field(default=0, ge=0)
    tokens_output: int = Field(default=0, ge=0)
    tokens_cache_read: int = Field(default=0, ge=0)
    tokens_cache_write: int = Field(default=0, ge=0)
    tokens_embedding: int = Field(default=0, ge=0)
    cost_usd: Decimal = Field(default=Decimal("0"), ge=0)


class ForCallIn(Schema):
    """A tool the chat asked the Hub for, whose work needs the model again (the calculation of a report's block): the
    ``continuation`` the chat's turn gave with it and the call's id."""

    continuation: str = Field(min_length=1, max_length=4096)
    call_id: str = Field(min_length=1, max_length=256)


class TurnIn(CallerIn):
    """A turn of the Hub: the whole conversation (its browser owns it), the ``instructions`` that are its only system
    message, the tools it offers and, answering the tools it was asked for, the ``continuation`` it got with them. With
    ``tool_choice``, the name of one of its tools, the model has to call that one, and erplora.com offers none of its
    own: an answer of a fixed shape, such as the data read from a document."""

    messages: list[dict[str, Any]] = Field(min_length=1, max_length=1000)
    instructions: str = Field(default="", max_length=200_000)
    tools: list[dict[str, Any]] = Field(default_factory=list, max_length=256)
    #: The Hub's own turn for a tool the chat asked for: it costs no message, once per call (``assistant.continuation``).
    for_call: ForCallIn | None = None
    continuation: str | None = Field(default=None, max_length=4096)
    tool_choice: str | None = Field(default=None, min_length=1, max_length=128)


#: How hard the agent thinks: ``normal`` asks its model for the middle effort, ``deep`` for the high one.
AgentLevel = Literal["normal", "deep"]


class AgentTurnIn(CallerIn):
    """A turn of the Hub's agent, which works with nobody in front: the conversation the Hub keeps, its ``instructions``,
    its tools, its ``level`` and, answering the tools it was asked for, the ``continuation`` it got with them."""

    messages: list[dict[str, Any]] = Field(min_length=1, max_length=1000)
    instructions: str = Field(default="", max_length=200_000)
    tools: list[dict[str, Any]] = Field(default_factory=list, max_length=32)
    level: AgentLevel = "normal"
    continuation: str | None = Field(default=None, max_length=4096)


class AgentReplyIn(Schema):
    """Take ``replies`` of ``caller``'s monthly replies of the agent for a turn that asks ``model``: two for a deep one."""

    caller: Caller
    model: str = Field(max_length=128)
    replies: int = Field(default=1, ge=1, le=2)


class AgentReplyReleaseIn(AgentReplyIn):
    """Give back what a claim took in ``month`` on ``model``: the turn failed before answering anything."""

    month: date


class BrowserTurnIn(CallerIn):
    """A turn of the Hub's assistant whose tools the person's browser runs: the conversation, the ``index`` of the
    business's operations (the same at every turn), the ``instructions`` and the browser's tools. Only the last round
    of a request, which has to answer, offers none: a new request always does."""

    messages: list[dict[str, Any]] = Field(min_length=1, max_length=1000)
    instructions: str = Field(max_length=50_000)
    index: str = Field(max_length=30_000)
    tools: list[dict[str, Any]] = Field(default_factory=list, max_length=18)
    continuation: str | None = Field(default=None, max_length=4096)

    @model_validator(mode="after")
    def _a_new_request_offers_its_tools(self) -> "BrowserTurnIn":
        if not self.tools and self.continuation is None:
            raise ValueError("only a turn that continues another may offer no tools")
        return self


class ReportFields(Schema):
    """The report of an answer: its id in the Hub's conversation, why (wrong, harmful, not what was asked, other),
    what the person added, the question and the answer."""

    message_id: str = Field(min_length=1, max_length=128)
    reason: Literal["incorrect", "harmful", "instructions", "other"]
    comment: str = Field(default="", max_length=20_000)
    question: str = Field(default="", max_length=200_000)
    answer: str = Field(min_length=1, max_length=200_000)
    #: Whether the answer's turn brought pages from the web (the ``web`` of its ``response`` frame); none, a caller
    #: that does not say. Its text is then not mailed (section 3(b)(i) of Brave Search's terms).
    web: bool | None = None


class ReportIn(CallerIn, ReportFields):
    """The ``report`` door's body: the report, the business (or demo) it is of and the ``mode`` it was answered in."""

    mode: AssistantMode = "server"


class ReportSendIn(ReportFields):
    """The report of ``caller``, as ``assistant.report.send`` mails it."""

    caller: Caller
    mode: AssistantMode = "server"


class ReportOut(Schema):
    #: Whether a mail left now; a report of the same answer within a day is a ``duplicate`` and mails nothing.
    sent: bool
    duplicate: bool


# --- The documentation of the panel's assistant -------------------------------------------------

DocSource = Literal["help", "app_doc", "workbook", "plans"]
DocLanguage = Literal["en", "es"]
#: The most excerpts a search returns, whatever it asks for.
DOCS_SEARCH_MAX = 12


class DocsSourceIn(Schema):
    source: DocSource


class DocsListOut(Schema):
    #: The ``content_hash`` of every excerpt the source has in the index.
    hashes: list[str]


class DocChunkIn(Schema):
    """An excerpt of the source."""

    path: str = Field(min_length=1, max_length=255)
    lang: DocLanguage
    heading: str
    text: str = Field(min_length=1)


class DocsIndexIn(Schema):
    """What a source has now: the hash of each excerpt it keeps (``keep``: the others go) and the excerpts the index
    does not have yet (``chunks``)."""

    source: DocSource
    keep: list[str]
    chunks: list[DocChunkIn] = Field(default_factory=list)


class DocsIndexOut(Schema):
    source: DocSource
    #: The excerpts the source has in the index now.
    chunks: int
    #: The new ones, written.
    written: int
    #: Those that are not kept, deleted.
    deleted: int


class DocsSearchIn(Schema):
    """A question about how ERPlora works, in the person's words; ``limit`` excerpts at most (up to 12)."""

    query: str = Field(min_length=1, max_length=500, description="The how-to question, in the person's words.")
    limit: int = Field(
        default=8,
        ge=1,
        description=f"How many excerpts to return, at most {DOCS_SEARCH_MAX}.",
        json_schema_extra={"maximum": DOCS_SEARCH_MAX},
    )

    @field_validator("query")
    @classmethod
    def _something_asked(cls, query):
        query = query.strip()
        if not query:
            raise ValueError("ask something")
        return query

    @field_validator("limit")
    @classmethod
    def _capped(cls, limit):
        return min(limit, DOCS_SEARCH_MAX)


class DocsSearchDoorIn(DocsSearchIn, CallerIn):
    """A search of the Hub's assistant (``POST /internal/assistant/docs/search``): the business or the
    demo in ``hub``, the person's question and the language of the documentation they read."""

    language: DocLanguage


class DocsSearchResult(Schema):
    """An excerpt that answers, with the headings to cite it by. Never the file it is kept from: the model cites it."""

    heading: str
    text: str
    #: How close it is to the question: 1 is the same meaning, 0 nothing in common.
    score: float
    lang: DocLanguage


class DocsSearchOut(Schema):
    results: list[DocsSearchResult]


class DocsSearchDoorResult(DocsSearchResult):
    """An excerpt as the Hub reads it, which names its source in the person's words."""

    source: DocSource
    path: str


class DocsSearchDoorOut(Schema):
    results: list[DocsSearchDoorResult]
