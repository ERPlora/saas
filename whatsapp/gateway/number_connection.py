"""Doors 10–12: ``config`` / ``connect`` / ``disconnect``. Connecting is all of Meta's steps
first (the code's exchange, what the permission shares, the account's number, the app's subscription, the
registration or, for a number of the WhatsApp Business app, its history) and only then the number is kept: a step
Meta refused saves nothing. The history is the one step that does not undo it (the number works without it; the log
says so).

Meta's window, opened without Facebook's SDK, never tells the Hub which account and number were chosen, so door 11
asks Meta as Meta documents it for that case: ``debug_token`` of the window's permission lists the accounts shared
with the app, the newest first; the account's numbers sorted by ``last_onboarded_time`` put the one just onboarded
first; and the number itself says whether it is on the WhatsApp Business app (coexistence).
"""

import logging
import secrets

from django.conf import settings

from whatsapp import meta, queries
from whatsapp.gateway.answers import envelope
from whatsapp.schemas import ConfigIn, ConnectIn, ConnectingIn, DisconnectIn, NumberConnectIn
from whatsapp.services import phone_numbers, platform_actor

logger = logging.getLogger("whatsapp.gateway")

#: The permission whose ``target_ids`` in ``debug_token`` are the accounts shared with the app, the newest first.
MANAGEMENT_SCOPE = "whatsapp_business_management"
#: What Meta is asked to bring of a coexistence number: its contacts and chats, then its history.
SYNC_KINDS = ("smb_app_state_sync", "history")


def configured() -> bool:
    try:
        meta.app_credentials()
    except meta.NotConfigured:
        return False
    return bool(str(getattr(settings, "WHATSAPP_CONFIG_ID", "") or "").strip()) and bool(meta.redirect_uri())


def config(data: ConfigIn) -> tuple[int, dict]:
    """What the Hub's screen opens Meta's window with: public ids only, never the app's secret."""
    queries.number_connecting(platform_actor.platform_context(), ConnectingIn(hub=data.hub))
    on = configured()
    return 200, {
        "configured": on,
        "app_id": str(settings.WHATSAPP_APP_ID).strip() if on else "",
        "config_id": str(settings.WHATSAPP_CONFIG_ID).strip() if on else "",
        "graph_version": settings.WHATSAPP_GRAPH_VERSION,
        # erplora.com's /whatsapp/return: Meta brings the window's code back there, and door 11 exchanges it with it.
        "redirect_uri": meta.redirect_uri() if on else "",
    }


class _NotTaken(Exception):
    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.answer = (status, envelope(code, message))


def connect(data: ConnectIn) -> tuple[int, dict]:
    ctx = platform_actor.platform_context()
    hub_id = queries.number_connecting(ctx, ConnectingIn(hub=data.hub)).hub_id
    if not configured():
        logger.error("whatsapp.connect.not_configured hub=%s", data.hub)
        return 503, envelope("whatsapp.not_configured", "WhatsApp is not configured on erplora.com yet.")
    try:
        token, described = _business_token(data.code)
        waba_id = _shared_account(described)
        chosen = _onboarded_number(waba_id, token)
        coexistence = _on_business_app(chosen["id"], token)
        meta.post(f"{waba_id}/subscribed_apps", token=token, json=_webhook_override())
        pin = queries.number_connecting(ctx, ConnectingIn(hub=data.hub, phone_number_id=chosen["id"])).pin
        pin = pin.get_secret_value()
        if not coexistence:
            pin = pin or f"{secrets.randbelow(10**6):06d}"
            meta.post(f"{chosen['id']}/register", token=token, json={"messaging_product": "whatsapp", "pin": pin})
    except _NotTaken as not_taken:
        return not_taken.answer
    except (meta.MetaRefused, meta.MetaUnreachable) as failure:
        return _connect_failure(failure, data.hub)
    history = _ask_history(chosen["id"], token) if coexistence else False
    phone_numbers.number_connect(
        ctx,
        NumberConnectIn(
            hub_id=hub_id,
            phone_number_id=chosen["id"],
            display_phone=str(chosen.get("display_phone_number") or ""),
            display_name=str(chosen.get("verified_name") or ""),
            waba_id=waba_id,
            token=token,
            expires_at=meta.expiry(described),
            pin=pin,
            is_on_biz_app=coexistence,
        ),
    )
    display = str(chosen.get("display_phone_number") or "")
    return 200, {
        "connected": True,
        "phone_number": queries.e164(display),
        "display_name": str(chosen.get("verified_name") or "")[:200],
        "history_requested": history,
    }


def _webhook_override() -> dict | None:
    """The account's own webhook address, when this environment has one; None subscribes with no body, which Meta reads
    as the app's address (and clears an earlier override)."""
    url = settings.WHATSAPP_WEBHOOK_OVERRIDE_URL.strip()
    if not url:
        return None
    return {"override_callback_uri": url, "verify_token": str(settings.WHATSAPP_VERIFY_TOKEN or "")}


def _business_token(code: str) -> tuple[str, dict]:
    """The business's token for the window's code, and what Meta's ``debug_token`` says of it."""
    token = str(meta.exchange_code(code).get("access_token") or "")
    if not token:
        logger.warning("whatsapp.connect.no_token_in_answer")
        raise _NotTaken(502, "whatsapp.meta_no_token", "Meta answered without the business's permission. Try again.")
    return token, meta.debug_token(token)


def _shared_account(described: dict) -> str:
    """The WhatsApp Business account the window just shared: the first one the permission names."""
    for grant in described.get("granular_scopes") or []:
        if isinstance(grant, dict) and grant.get("scope") == MANAGEMENT_SCOPE and grant.get("target_ids"):
            return str(grant["target_ids"][0])
    logger.warning("whatsapp.connect.no_account_shared")
    raise _NotTaken(
        409, "whatsapp.number_not_in_account", "Meta's window shared no WhatsApp Business account. Try again."
    )


def _onboarded_number(waba_id: str, token: str) -> dict:
    """The account's number onboarded last: the one the window just chose."""
    answer = meta.get(
        f"{waba_id}/phone_numbers",
        token=token,
        params={"fields": "id,display_phone_number,verified_name", "sort": "last_onboarded_time_descending"},
    )
    numbers = [item for item in answer.get("data") or [] if isinstance(item, dict) and item.get("id")]
    if not numbers:
        raise _NotTaken(409, "whatsapp.number_not_in_account", "That WhatsApp Business account has no number.")
    return {**numbers[0], "id": str(numbers[0]["id"])}


def _on_business_app(phone_number_id: str, token: str) -> bool:
    """Whether the number is on the WhatsApp Business app too (coexistence): such a number is never registered
    again, and its history is asked of Meta."""
    return meta.get(phone_number_id, token=token, params={"fields": "is_on_biz_app"}).get("is_on_biz_app") is True


def _ask_history(phone_number_id: str, token: str) -> bool:
    """Ask Meta for the contacts, the chats and the history of a coexistence number (they reach the Hub through the
    webhook). Meta allows it only right after connecting: a refusal is logged, never undoes the connection."""
    try:
        for kind in SYNC_KINDS:
            meta.post(f"{phone_number_id}/smb_app_data", token=token, json={"messaging_product": "whatsapp", "sync_type": kind})
    except (meta.MetaRefused, meta.MetaUnreachable) as failure:
        logger.error("whatsapp.connect.history_not_requested phone_number_id=%s error=%s", phone_number_id, type(failure).__name__)
        return False
    return True


def _connect_failure(failure: Exception, hub: str) -> tuple[int, dict]:
    if isinstance(failure, meta.MetaUnreachable):
        logger.warning("whatsapp.connect.unreachable hub=%s sent=%s", hub, failure.sent)
        return 503, envelope("whatsapp.meta_unreachable", "Meta could not be reached: nothing was saved. Try again.")
    refused = failure
    logger.warning(
        "whatsapp.connect.refused hub=%s meta_status=%s meta_code=%s meta_subcode=%s",
        hub, refused.status, refused.code, refused.subcode,
    )
    reason = refused.user_message or refused.title or refused.message or f"Meta refused it (HTTP {refused.status})."
    if refused.rate_limited:
        return 429, envelope("whatsapp.meta_rate_limited", reason)
    return 409, envelope("whatsapp.meta_rejected", reason)


def disconnect(data: DisconnectIn) -> tuple[int, dict]:
    out = phone_numbers.number_disconnect(platform_actor.platform_context(), data)
    if out.disconnected and out.token is not None and not out.account_in_use:
        try:
            meta.delete(f"{out.waba_id}/subscribed_apps", token=out.token.get_secret_value())
        except (meta.MetaRefused, meta.MetaUnreachable) as failure:
            # Disconnected here already: what Meta still reports of that number is discarded.
            logger.warning("whatsapp.disconnect.unsubscribe_failed hub=%s error=%s", data.hub, type(failure).__name__)
    return 200, {"disconnected": out.disconnected}
