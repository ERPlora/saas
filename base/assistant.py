"""The assistant of erplora.com's own panel: the same assistant as the Hub's, with the SaaS's own operations as its
tools, for the signed-in account.

The mechanics are ``live.assistant``'s, shared with the Hub (its catalogue by ``ai=``, the relevance, the card of a
write and its word, the tool run as the person); this module gives them the panel's own:

- **Its tools** (``catalog``) are the operations of the SaaS's apps (all of them platform apps, always on) whose
  ``ai=`` is an ``AI(...)`` that this account may run; never the assistant's own. Where nothing is sold (the app's
  account surface, ``base.surface``) neither are the store's (``WEB_ONLY``). A turn offers only the few of what was
  asked (``relevant``, in the panel's words: ``SYNONYMS``, ``HOWTO``), the account's businesses and the documentation
  search first (``ALWAYS``) and, last, the Hub's same search of the rest (``FIND_TOOLS``), whose finds the next round
  offers. The same tools of a role (``role_catalog``) are what the assistant's QA reads
  (``export_assistant_catalog``), each with what people type to ask for it (its ``asks``,
  ``base/tests/test_assistant_asks.py``).
- **A write never runs without the person's yes**: its card (``card``) names where it happens by the panel's screen
  (``screen``) and a business by its name (``PanelWords``), never by its id.
- **The gateway is in this process** (``assistant.turn``): no ``/internal`` call nor signature. ``turn_frames``
  streams the turn as the Hub's panel reads it (``executed``, ``confirm``, ``text``, ``usage``, ``error``, ``done``);
  what the gateway refuses before the model (the account's allowance, its budget of turns, a conversation too big,
  no model) is the stream's first ``error`` frame, as the Hub's ``_refusal``. The account's messages are its own
  (``Caller(user_id=…)``, ``ASSISTANT_ACCOUNT_MESSAGES``); nothing of the conversation is kept.
"""

import json
import logging
from collections.abc import AsyncIterator, Iterable
from contextlib import aclosing
from dataclasses import dataclass, field
from functools import cache
from types import SimpleNamespace
from typing import Any

from asgiref.sync import sync_to_async
from django.conf import settings
from django.http import HttpRequest, HttpResponse, StreamingHttpResponse
from django.utils import translation
from django.utils.translation import get_language_info, gettext
from live import assistant as shared
from live.assistant import LEFT_OUT, MAX_ROUNDS, MAX_TOOLS, PlainWords, ToolOutcome, tool_spec  # noqa: F401
from live.context import OperationContext, Scope
from live.errors import InvalidPayload, OperationError
from live.meta import all_live_app_configs, permissions_for_role
from live.operations import Operation
from live.operations import get as get_operation

from assistant import internal as gateway_door
from assistant import queries as gateway_queries
from assistant import turn as gateway
from assistant.schemas import Caller
from base import navigation
from base.assistant_frames import ALLOWANCE, GatewayAnswer
from base.operations import ACCOUNT_ROLE
from base.surface import sells_nothing

logger = logging.getLogger(__name__)

#: Always offered when the account may read them: its businesses (the first thing asked of the panel) and the search in
#: ERPlora's documentation, which the instructions send every how-to question to and whose words a question rarely
#: shares.
ALWAYS = ("hubs.business.list", "assistant.docs.search")
#: What a word names in the panel and nowhere else (``live.assistant.relevant``'s ``synonyms``), for a turn and the
#: assistant's QA. A person's own, other, new or old «tienda» is one of their businesses, as a «shop» is: the panel's
#: Store is one and is «la tienda» alone (its screen's name, ``app_words``), and the English panel calls it «Store».
#: «Cuenta» needs no group here: it is the Account screen's name, so it already names the person's account. Rejecting a
#: business or an invitation offered to the person is declining it: no tool of the panel has a «reject» action.
#: Withdrawing an invitation or an offer the person sent is cancelling it: none has a «withdraw» action either. Who has
#: access to a business is its members; what was paid, the invoices; the token of an integration, an API key.
SYNONYMS = (
    ("negocio", "business", "shop", "mi tienda", "mis tiendas", "nuestra tienda", "otra tienda", "nueva tienda",
     "tienda nueva", "tienda vieja"),
    ("decline", "reject", "rechazar"),
    ("cancel", "withdraw", "retirar"),
    ("member", "miembro", "people", "person", "persona", "access", "acceso"),
    ("usage", "uso", "consumo"), ("invoice", "pagado", "paid"), ("apikey", "token"),
    ("sector", "actividad", "industria", "industry", "trade"),
)
#: The tool a how-to question («how do I…?», «¿cómo invito…?») is for (``relevant``'s ``howto``): the search in
#: ERPlora's documentation, which then reaches it on being such a question, not only on being always offered.
HOWTO = ("assistant.docs.search",)
#: The assistant's own search of the account's whole catalogue, last in every turn (``live.assistant.offered``): a turn
#: offers only the tools its words name best, so the model looks for the one it lacks and the next round offers it.
FIND_TOOLS = "base.assistant.find_tools"
#: The places a turn gives the account's tools before the search: with it, a turn offers ``MAX_TOOLS`` at most.
PLACES = MAX_TOOLS - 1
#: The panel's screen where each app's actions are done; what is of the store is the store's (``screen``).
SCREEN_OF_APP = {"hubs": "businesses", "accounts": "account", "billing": "billing", "apps": "store"}
#: What is the store's, of billing and of the businesses: the catalogue, its promo codes, changing a plan and the plans
#: on sale with their prices.
STORE_APPS = frozenset({"billing", "hubs"})
STORE_ENTITIES = frozenset({"store", "promo", "plan"})
#: The panel's roles, as the assistant's QA names them: every signed-in account has the one role ``account``. Who may
#: act on a business is decided inside each operation, so an owner's tools and an employee's are the same.
ROLES = (ACCOUNT_ROLE,)
#: Where the panel is used: the web, and the app's account surface, which sells nothing (``sells_nothing``).
SURFACES = ("web", "app")


# ── Tools ────────────────────────────────────────────────────────────────────────────────────────────────────────


def screen(op: Operation) -> str:
    """The key of the panel's screen (``base.navigation``) where ``op`` is done: an app's, or the store's; none (``""``)
    for the documentation search, which reads ERPlora's help on no screen of the panel."""
    app, entity, _ = op.name.split(".")
    if app == "assistant":
        return ""
    if app in STORE_APPS and entity in STORE_ENTITIES:
        return "store"
    return SCREEN_OF_APP.get(app, "account")


def screen_name(key: str) -> str:
    """The screen ``key`` as the panel's menu names it, in the active language; the help for no screen."""
    if not key:
        return gettext("Help")
    return next(str(nav.label) for nav in navigation.NAVIGATION if nav.id == key)


def is_tool(op: Operation) -> bool:
    """Whether ``op`` is a tool of the panel's assistant: its ``ai=`` says so and it is not the assistant's own."""
    return shared.is_tool(op) and not op.name.startswith("base.assistant.")


def granted(ctx: OperationContext, *, sells: bool) -> dict[str, Operation]:
    """The tools ``ctx``'s permissions grant, by name, in name order; none of the store's unless where it ``sells``."""
    labels = {config.label for config in all_live_app_configs()}
    tools = shared.catalog(ctx, active_labels=labels)
    return {
        name: op for name, op in tools.items() if is_tool(op) and (sells or screen(op) not in navigation.WEB_ONLY)
    }


def catalog(ctx: OperationContext) -> dict[str, Operation]:
    """The tools of ``ctx``'s account, by name, in name order; where nothing is sold, none of the store's."""
    if ctx.actor is None:
        return {}
    return granted(ctx, sells=not sells_nothing(getattr(ctx, "request", None)))


def role_catalog(role: str, *, surface: str = "web") -> dict[str, Operation]:
    """What ``catalog`` gives every signed-in account of ``role`` (``ROLES``) on ``surface`` (``SURFACES``): the
    catalogue the assistant's QA with the real model reads (``export_assistant_catalog``)."""
    if role not in ROLES:
        raise ValueError(f"Unknown role {role!r}: the panel's are {', '.join(ROLES)}.")
    if surface not in SURFACES:
        raise ValueError(f"Unknown surface {surface!r}: the panel's are {', '.join(SURFACES)}.")
    ctx = OperationContext(
        scope=Scope("user", role),
        actor=None,
        permissions=permissions_for_role(all_live_app_configs(), role),
        language=settings.LANGUAGE_CODE,
    )
    return granted(ctx, sells=surface == "web")


@cache
def app_words(label: str, language: str) -> frozenset[str]:
    """How a person names the app ``label``: its own words (``live.assistant.app_words``) and the panel's screens
    where its actions are done, in English and in ``language``."""
    words = set(shared.app_words(label, language))
    keys = {key for app, key in SCREEN_OF_APP.items() if app == label} | ({"store"} if label == "billing" else set())
    for lang in ("en", language):
        with translation.override(lang):
            for key in keys:
                words |= shared.stems(screen_name(key))
    return frozenset(words)


def ranking() -> dict[str, Any]:
    """How the panel ranks the account's tools, for a turn and for its search alike: ``ALWAYS`` first, in the panel's
    words (``SYNONYMS``) and with how-to questions sent to the documentation search (``HOWTO``)."""
    return {"always": ALWAYS, "app_words": app_words, "synonyms": SYNONYMS, "howto": HOWTO}


def relevant(
    tools: dict[str, Operation], texts: Iterable[str], language: str, *, searched: Iterable[str] = ()
) -> list[Operation]:
    """The tools of what ``texts`` ask, best first, in ``PLACES`` (``ranking``), and the search of the rest last
    (``FIND_TOOLS``); what the model ``searched`` for goes right after ``ALWAYS`` (``live.assistant.offered``)."""
    search = shared.ToolSearch(get_operation(FIND_TOOLS), PLACES)
    return shared.offered(tools, texts, language, search=search, searched=searched, **ranking())


def found(tools: dict[str, Operation], query: str, language: str) -> list[Operation]:
    """The tools of ``tools`` that do the task ``query`` describes, as a turn ranks them, without ``ALWAYS``."""
    return shared.found(tools, query, language, **ranking())


def searched(messages: Iterable[dict]) -> list[str]:
    """The tasks the model searched the account's tools for (``FIND_TOOLS``) in ``messages``, in order."""
    return shared.searched(messages, get_operation(FIND_TOOLS))


# ── The card of a write in the panel's words ─────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class PanelWords(PlainWords):
    """``live.assistant.PlainWords`` (amounts in euros, moments at UTC) with a business named by its name, as the
    account's own list answers it (``names``: id → name), and where it happens by the panel's screen."""

    names: dict[str, str] = field(default_factory=dict)

    def reference(self, value: Any, prop: dict) -> Any:
        return self.names.get(str(value), LEFT_OUT)

    def app_name(self) -> str:
        return screen_name(screen(self.op))


def business_names(ctx: OperationContext) -> dict[str, str]:
    """The account's businesses by id → name, read as the account (``hubs.business.list``); none if it fails."""
    failure, answer = shared.run(ctx, get_operation("hubs.business.list"), {"limit": 100})
    if failure is not None:
        return {}
    return {str(row.id): row.name for row in answer.rows}


def card(op: Operation, arguments: dict, ctx: OperationContext) -> dict:
    """What the account sees before the write ``op`` runs with ``arguments`` (``live.assistant.card``)."""
    return shared.card(op, arguments, ctx.language, PanelWords(op, ctx.language, names=business_names(ctx)))


# ── The instructions of a turn ───────────────────────────────────────────────────────────────────────────────────


def account_label(user: Any) -> str:
    """The account as the instructions name it: its name and email, or its email."""
    name = user.get_full_name()
    return f"{name} ({user.email})" if name else user.email


def screens(ctx: OperationContext, request: HttpRequest | None = None) -> dict[str, str]:
    """The panel's screens the assistant may link, by path, as its menu names them in ``ctx``'s language; where
    nothing is sold, not the store."""
    request = request if request is not None else getattr(ctx, "request", None)
    unsold = sells_nothing(request)
    with translation.override(ctx.language):
        return {
            nav.path: str(nav.label) for nav in navigation.NAVIGATION if not (unsold and nav.id in navigation.WEB_ONLY)
        }


def store_sentence(language: str) -> str:
    """What the panel paints where nothing is sold, in place of the Store and its plans."""
    with translation.override(language):
        return gettext("To change your plan or add modules, go to erplora.com in your browser.")


def nothing_sold_here(language: str) -> str:
    """The rule of a turn where nothing is sold, with the sentences the panel paints there."""
    buy = store_sentence(language)
    with translation.override(language):
        pay = gettext("To pay it, go to erplora.com in your browser.")
    return (
        "\n- FIRST RULE: this account is open inside ERPlora's app, where nothing is sold or charged. For any question "
        "about buying, changing or cancelling a plan or undoing its cancellation, prices, ERPlora's catalogue of apps or "
        "an app in it and what it needs (all of them are ERPlora's own), modules, extras or add-ons for a business, "
        "promo codes or coupons, paying or the card, even only how they work and even if the documentation explains it, "
        "your whole answer, without calling any tool, is exactly this sentence, with nothing before or after it, no "
        f"link and no screen: «{buy}» If it is about paying an unpaid invoice, exactly this one: «{pay}» This holds "
        "even when a search finds no tool for it: never send them to a screen of this panel for it. Only looking at "
        "invoices and subscriptions and editing the fiscal details are done here."
    )


#: What the instructions say of the Store next to its link: no tool sells a plan, because it charges at once
#: (ASSISTANT-F25).
STORE_ONLY = (
    ": the only place to put a business on a paid plan or change it. It asks for the card there if none is saved, so "
    "nothing is added in another screen first. Say you cannot do it in this chat, and link it alone"
)


def instructions(
    *, language: str, account: str, screens: dict[str, str], docs: bool = False, sells: bool = True
) -> str:
    """The system message of every turn (the gateway's only one): who it serves, in which language, the rules of its
    tools and money, and the screens it may link. ``docs``: the documentation search is among its tools; ``sells``:
    this is not the app's account surface, where nothing is sold."""
    try:
        language_name = get_language_info(language)["name"]
    except KeyError:
        language_name = language
    links = "\n".join(f"- [{name}]({path}){STORE_ONLY if path == navigation.STORE else ''}" for path, name in screens.items())
    unsold = "" if sells else nothing_sold_here(language)
    how_to = (
        "- For how-to questions about ERPlora, search its documentation with `assistant__docs__search` and cite it.\n"
        if docs
        else ""
    )
    return f"""You are the assistant of erplora.com's panel for the account «{account}»: its businesses, what it pays
ERPlora and its account. Answer in {language_name}, short and plain. Use Markdown: bold, lists and tables.
{unsold}
- Only help with this account, its businesses as erplora.com manages them (their people and invitations too), and
  ERPlora. For what happens inside a business (sales, products, the till), say to open the business and ask its
  assistant there.
  To anything else, say kindly that you only help with ERPlora, in one sentence, and do not answer it.
- Read before you answer: what this account has, pays or may do and what ERPlora offers come only from the tool that
  reads them, never from the list of businesses or the documentation. The tools you are given are only the ones nearest
  the person's words: the rest of this account's you find with `{shared.tool_name(FIND_TOOLS)}`, and then call.
  Never say that something {"" if sells else "else "}cannot be done here, that there is none, that you do not know it or
  that it is not yours, before you search for it; if your searches find none, say on which screen it is done. Never
  invent a record, an id or a date, and never invent a plan, a price or an invoice: if no tool returned it, say you do not
  know.
{how_to}- To change something, call its tool as soon as you have the data it needs: the person sees a card and confirms it
  there, once, before it runs. That card is the only question: never ask in your text whether to go ahead and never
  write a summary of the change for them to approve. In your text, ask only for a datum its tool requires, that no tool
  gives and the person has not said, and never invent it. Whether a change is allowed is for its tool to say: never refuse a change
  yourself when you have its tool. If the tool comes back «not confirmed» or with an error, nothing changed: say so,
  and never say it was done. A «not confirmed» is the person's answer and its card is gone: do not tell them to
  confirm it, and do not call that tool again unless they ask anew.
- Amounts: a datum whose name ends in `_cents` is in cents of its currency (euros unless it says another): write it
  in that currency with two decimals. Plan prices are net, VAT excluded.
- When the person should go to a screen, link it with its path, only one of these:
{links}"""


# ── What the tools wait on the network for, before the turn's transaction ───────────────────────────────────────


#: The documentation search: the fingerprint of its question comes from the provider.
DOCS_SEARCH = "assistant.docs.search"


def searched_questions(pending: Iterable[Any]) -> list[str]:
    """The questions of the documentation searches among the tools the model asked for (their ``query``)."""
    name = shared.tool_name(DOCS_SEARCH)
    questions = []
    for call in pending:
        if call.name != name:
            continue
        try:
            arguments = json.loads(call.arguments or "{}")
        except ValueError:
            continue
        query = arguments.get("query") if isinstance(arguments, dict) else None
        if isinstance(query, str):
            questions.append(query)
    return questions


async def prepare(data: Any) -> None:
    """What the turn's tools wait on the network for, done before ``base.assistant.turn`` opens its transaction: the
    fingerprints of the documentation searches the model asked for. A connection never waits on the provider inside
    a transaction; what cannot be prepared, the search itself refuses."""
    await gateway_queries.docs.prepare_questions(searched_questions(data.pending))


# ── The turn, through the gateway in this process ────────────────────────────────────────────────────────────────


def sse(frame: dict) -> bytes:
    """One frame of the panel's turn as a server-sent event."""
    return gateway.sse(frame).encode()


def refusal(refused: gateway.Refused) -> dict:
    """A turn the gateway did not take, as the Hub's panel reads it (the Hub's ``_refusal``)."""
    if refused.code == "assistant.quota_exceeded":
        return {
            "type": "error",
            "code": refused.code,
            **{key: refused.extra.get(key) for key in ALLOWANCE},
        }
    if refused.status == 429:
        return {"type": "error", "code": "assistant.rate_limited", "retry_after": int(refused.retry_after or 60)}
    if refused.status == 413:
        return {"type": "error", "code": "assistant.too_large"}
    return {"type": "error", "code": "assistant.unavailable", "retriable": True}


async def started_turn(request: HttpRequest, caller: Caller, plan: dict) -> gateway.Turn:
    """The turn of ``plan`` started through the gateway, once one turn of the account's budget (the Hub's door's,
    ``ASSISTANT_TURN_RATELIMIT``) is spent; ``gateway.Refused`` when the gateway does not take it."""
    data = SimpleNamespace(
        messages=plan["messages"],
        instructions=plan["instructions"],
        tools=plan["tools"],
        continuation=plan["continuation"],
    )
    await sync_to_async(gateway.spend)(request, "turn", settings.ASSISTANT_TURN_RATELIMIT, caller)
    return await gateway.start(caller, data, answer_kept=False)


async def gateway_frames(request: HttpRequest, caller: Caller, plan: dict) -> AsyncIterator[dict]:
    """A turn through the gateway, as the panel's frames: ``text`` piece by piece, ``usage``, an ``error``, and
    ``done`` with what the browser keeps (``append``), the tools the model asked for (``pending``), their
    ``continuation`` and whether the answer brought pages from the web (``web``: the browser sends it back with a report
    of the answer, whose text is then not mailed). One turn of the account's budget and, unless it answers the tools
    the model asked for, one message of its allowance. A refusal is a lone ``error``."""
    try:
        started = await started_turn(request, caller, plan)
    except gateway.Refused as refused:
        yield refusal(refused)
        return
    except Exception:
        logger.exception("base.assistant.turn_not_started")
        yield {"type": "error", "code": "assistant.unavailable", "retriable": True}
        return
    answer = GatewayAnswer()
    async with aclosing(gateway.frames(started)) as framed:
        async for frame in framed:
            shown = answer.read(frame)
            if shown is not None:
                yield shown
    yield answer.done()


async def turn_frames(request: HttpRequest, caller: Caller, plan: dict) -> AsyncIterator[bytes]:
    """The answer of ``base.assistant.turn`` (``plan``, the operation's output) as the panel reads it: what ran
    (``executed``), then the card of a write that waits (``confirm``), why it stops (``assistant.too_many_steps``) or
    the gateway's turn; the closing ``done`` always carries the tools' results to keep before the model's message."""
    for row in plan["executed"]:
        yield sse({"type": "executed", **row})
    if plan["confirm"] is not None:
        yield sse({"type": "confirm", "card": plan["confirm"], "call": plan["pending"][0]})
        yield sse(
            {
                "type": "done",
                "append": plan["append"],
                "pending": plan["pending"],
                "continuation": plan["continuation"],
                "web": False,
            }
        )
        return
    if plan["stop"]:
        yield sse({"type": "error", "code": plan["stop"]})
        yield sse({"type": "done", "append": plan["append"], "pending": [], "continuation": None, "web": False})
        return
    closed = False
    async with aclosing(gateway_frames(request, caller, plan)) as framed:
        async for frame in framed:
            if frame["type"] == "done":
                closed = True
                frame = {**frame, "append": [*plan["append"], *frame["append"]]}
            yield sse(frame)
    if not closed:
        yield sse({"type": "done", "append": plan["append"], "pending": [], "continuation": None, "web": False})


def turn_response(request: HttpRequest, plan: dict) -> StreamingHttpResponse:
    """The streamed answer of a turn of the session's account: never cached nor held by a proxy."""
    caller = Caller(user_id=request.user.pk)
    response = StreamingHttpResponse(
        turn_frames(request, caller, plan), content_type="text/event-stream; charset=utf-8"
    )
    response["Cache-Control"] = "no-cache"
    response["X-Accel-Buffering"] = "no"
    return response


# ── The dictation, through the gateway in this process ───────────────────────────────────────────────────────────


def dictation_refusal(refused: gateway.Refused) -> OperationError:
    """A dictation the gateway did not take, in the panel's words: the codes of the Hub's ``base.assistant.transcribe``,
    whose failures of the provider are a 503 that names neither the provider nor its answer."""
    if refused.status == 413:
        return OperationError(
            gettext("The recording is too long: dictate a shorter message."), code="base.assistant_audio_too_long", status=413
        )
    if refused.status == 422:
        unreadable = gettext("The recording could not be read: record it again.")
        return InvalidPayload(unreadable, fields=dict.fromkeys(refused.fields or {"audio"}, unreadable))
    if refused.code == "assistant.provider_not_configured":
        return OperationError(gettext("Dictation is not available right now."), code=refused.code, status=503)
    return OperationError(
        gettext("The audio could not be transcribed: try again."), code="base.assistant_transcribe_failed", status=503
    )


def speech_refusal(refused: gateway.Refused) -> OperationError:
    """A reading aloud the gateway did not make, in the panel's words: 503 ``assistant.speech_unavailable`` without an
    engine, else a 503 that names neither the engine nor its answer. Either way the panel reads with the device's
    voice."""
    if refused.code == "assistant.speech_unavailable":
        return OperationError(gettext("Reading aloud is not available right now."), code=refused.code, status=503)
    return OperationError(
        gettext("The answer could not be read aloud: try again."), code="base.assistant_speech_failed", status=503
    )


async def spoken(request: HttpRequest, data: Any, language: str) -> HttpResponse:
    """The mp3 of what ``base.assistant.speak`` made ready, in ``language``, for the session's account: the gateway's
    ``speech``, which waits on the engine with no transaction open and counts the characters in the account's month."""
    caller = Caller(user_id=request.user.pk)
    try:
        audio = await gateway_door.speech(caller, data.model_copy(update={"language": language}))
    except gateway.Refused as refused:
        raise speech_refusal(refused) from None
    return HttpResponse(audio, content_type="audio/mpeg")


async def transcribed(request: HttpRequest, data: Any, language: str) -> dict:
    """The words of a dictation ``base.assistant.transcribe`` made ready, in ``language``, for the session's account: the
    gateway's ``dictation``, which waits on the provider with no transaction open and counts it in the account's month."""
    caller = Caller(user_id=request.user.pk)
    try:
        return await gateway_door.dictation(caller, data.model_copy(update={"language": language}))
    except gateway.Refused as refused:
        raise dictation_refusal(refused) from None
