"""Read operations of base, and the maintenance switch every request reads (``maintenance_state``)."""

import logging
from typing import Any

from django.utils import timezone, translation
from django.utils.translation import gettext
from live import assistant as shared
from live.context import OperationContext
from live.errors import Unauthorized
from live.operations import AI, INTERNAL, operation

from accounts.queries.account_preferences import preferences_of
from assistant import queries as gateway_queries
from assistant.schemas import Caller
from base import assistant, list_export, navigation
from base.schemas import (
    AssistantUsageIn,
    AssistantUsageOut,
    FindToolsIn,
    FindToolsOut,
    ListExportIn,
    ListExportOut,
    SessionMeIn,
    SessionMeOut,
)
from base.surface import sells_nothing

logger = logging.getLogger(__name__)


@operation(
    "base.session.me",
    kind="query",
    permission=None,
    input=SessionMeIn,
    output=SessionMeOut,
    ai=INTERNAL,  # screen
)
def session_me(ctx: OperationContext, data: SessionMeIn) -> dict[str, Any]:
    """The account in front of the SPA, in the shape the shell reads.

    No permission: an anonymous visitor gets ``user: None`` and no menu, which tells the shell to
    send it to the login. A signed-in account gets the panel's menu (``base/navigation.py``),
    translated; ``apps`` stays empty: the SaaS has no modules. With it, what the
    shell paints with before any page asks: its theme mode (Cuenta → Preferencias, ``system`` until it
    chooses) and its own language (``User.language``, which wins over the cookie: ``base.language``).
    """
    # The labels are lazy translations and a live re-run happens outside the request that
    # activated the language, so it is set here.
    with translation.override(ctx.language):
        return {
            "user": _user(ctx.actor),
            "scope": {"kind": ctx.scope.kind, "key": ctx.scope.key},
            "permissions": sorted(ctx.permissions),
            "menu": navigation.menu() if ctx.actor is not None else [],
            "apps": [],
            "language": ctx.language,
            **_account(ctx.actor),
        }


def _account(actor: Any) -> dict[str, Any]:
    if actor is None:
        return {"preferences": None, "account_language": None}
    preferences = preferences_of(actor)
    return {
        "preferences": {key: preferences[key] for key in ("theme_mode", "transparency")},
        "account_language": actor.language,
    }


def _user(actor: Any) -> dict[str, str] | None:
    if actor is None:
        return None
    return {
        "id": str(actor.pk),
        "label": actor.get_full_name() or actor.get_username(),
        "email": actor.email,
    }


# --- The maintenance mode (base.maintenance) ------------------------------------------------------------------------

#: Seconds a task keeps the switch before reading it again; a change in the admin drops it from the shared cache at
#: once (``SiteSettings.save``), so this only bounds a cache that missed that.
MAINTENANCE_KEEP_SECONDS = 60


def _read_maintenance() -> dict[str, str] | None:
    """The switch as the database has it: ``None`` when off (or never set), its two messages when on."""
    from base.models import SiteSettings

    row = (
        SiteSettings.objects.filter(maintenance_mode=True)
        .values("maintenance_message_en", "maintenance_message_es")
        .first()
    )
    if row is None:
        return None
    return {"en": row["maintenance_message_en"], "es": row["maintenance_message_es"]}


def maintenance_state() -> dict[str, str] | None:
    """Whether erplora.com is in maintenance: ``None`` when it is not, its messages by language when it is.

    Read through the default cache (Valkey in AWS, shared by every task) and kept ``MAINTENANCE_KEEP_SECONDS``. When the
    switch cannot be read, whatever the reason (the database down, or a failure nobody foresaw), the site stays open
    and the log says why: a switch nobody can read must never close erplora.com, nor answer 500 on every page.
    """
    from django.core.cache import cache

    from base.models import MAINTENANCE_CACHE_KEY

    try:
        kept = cache.get(MAINTENANCE_CACHE_KEY)
        if kept is not None:
            return kept["state"]
        state = _read_maintenance()
    except Exception as exc:  # noqa: BLE001 - logged and left open, never a 500 on every page
        logger.warning("base.maintenance_unreadable error=%s", type(exc).__name__)
        return None
    cache.set(MAINTENANCE_CACHE_KEY, {"state": state}, MAINTENANCE_KEEP_SECONDS)
    return state


# --- The download of a list --------------------------------------------------------------------------------------


@operation(
    "base.list.export",
    kind="query",
    permission=None,  # The list's own read asks for its permission.
    input=ListExportIn,
    output=ListExportOut,
    ai=INTERNAL,  # file
)
def export_list(ctx: OperationContext, data: ListExportIn) -> dict[str, Any]:
    """«Download» of a list's table: the whole list, as its table has it, in Excel, PDF or CSV."""
    return list_export.export_file(ctx, data)


# --- The panel's assistant ------------------------------------------------------------------------------------------


@operation(
    "base.assistant.usage",
    kind="query",
    permission="assistant.ask",
    input=AssistantUsageIn,
    output=AssistantUsageOut,
    ai=AI(
        description="How many messages with you, the panel's assistant, this account has used this month, of how many, "
                    "and when they come back. They are the account's own, whatever the plans of its businesses: no plan "
                    "gives more. The assistant messages a plan includes are those of the assistant inside each business.",
        asks={
            "en": (
                "how many messages do I have left with you?",
                "how many more questions can I ask you this month?",
                "when do my messages with the assistant come back?",
            ),
            "es": (
                "¿cuántos mensajes me quedan contigo?",
                "¿cuántas preguntas más te puedo hacer este mes?",
                "¿cuándo vuelvo a tener mensajes con el asistente?",
            ),
        },
    ),
)
def assistant_usage(ctx: OperationContext, data: AssistantUsageIn) -> dict[str, Any]:
    """This month's messages of the panel's assistant of the session's account (``ASSISTANT_ACCOUNT_MESSAGES``): used,
    of how many, and when they come back (the first of next month, UTC). Its businesses' are their own, in their Hub."""
    if ctx.actor is None:
        raise Unauthorized(gettext("Sign in to talk to the assistant."))
    usage = gateway_queries.usage.usage_of(Caller(user_id=ctx.actor.pk), timezone.now())
    return {**usage, "resets_at": usage["resets_at"].isoformat().replace("+00:00", "Z") if usage["resets_at"] else None}


@operation(
    assistant.FIND_TOOLS,
    kind="query",
    permission="assistant.ask",
    input=FindToolsIn,
    output=FindToolsOut,
    ai=AI(
        description=(
            "Finds the tools for a task when none of the tools you were given does it: describe the task in a few "
            "words («change the theme», «list my invoices», «who has access to a business»). Returns up to "
            f"{shared.FOUND} tools, best first, with what each does; from your next step you can call them: they are "
            "not the answer yet. Search before you say that something cannot be done here, that there is none or that it "
            "is not yours; if none fits, search again in other words."
        ),
        asks={
            "en": ("what else can you do with my invoices?", "can you also change who gets into the bar?"),
            "es": ("¿qué más puedes hacer con mis facturas?", "¿también puedes cambiar quién entra en el bar?"),
        },
    ),
)
def find_tools(ctx: OperationContext, data: FindToolsIn) -> dict[str, Any]:
    """The tools of the account's catalogue that do the task ``data.query`` describes (``base.assistant.found``):
    none it may not use, and none of the store's where nothing is sold."""
    found = assistant.found(assistant.catalog(ctx), data.query, ctx.language)
    tools = [{"name": shared.tool_name(op.name), "description": shared.description(op)} for op in found]
    return {"tools": tools, "not_in_the_app": not_in_the_app(ctx, data.query)}


def not_in_the_app(ctx: OperationContext, query: str) -> str | None:
    """Where nothing is sold, what to answer when the best tool for the task ``query`` is the Store's, which the app
    does not offer; ``None`` anywhere else or for any other task."""
    if ctx.actor is None or not sells_nothing(getattr(ctx, "request", None)):
        return None
    best = assistant.found(assistant.granted(ctx, sells=True), query, ctx.language)[:1]
    if not best or assistant.screen(best[0]) not in navigation.WEB_ONLY:
        return None
    sentence = assistant.store_sentence(ctx.language)
    return f"It is done in the Store, which is not in ERPlora's app: your whole answer is exactly «{sentence}»"
