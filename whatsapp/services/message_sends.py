"""Door 5, ``whatsapp.message.claim`` / ``whatsapp.message.record``: a send by its ``Idempotency-Key``. The claim
takes the key before Meta is called, so a key already sent answers its first id and never leaves twice. Messages are
not counted: Meta bills the business for them."""

from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone
from live.context import OperationContext
from live.errors import Conflict, OperationError
from live.operations import INTERNAL, operation
from live.outbox import record_event

from hubs.models import Hub
from whatsapp import events, queries
from whatsapp.models import PhoneNumber, Send, Template
from whatsapp.schemas import SendClaimIn, SendClaimOut, SendRecordIn, SendRecordOut
from whatsapp.services.channel_snapshot import announce_channel
from whatsapp.services.platform_actor import PERMISSION

#: How long a send whose call did not end is taken as still on its way (Meta cuts a send at 30 s; the Hub's
#: retries span minutes). Past it, the same key sends again.
IN_FLIGHT = timedelta(minutes=2)


def in_progress() -> OperationError:
    return OperationError(
        "This message is already being sent: retry with the same key.", code="whatsapp.send_in_progress", status=503
    )


@operation(
    "whatsapp.message.claim",
    kind="command",
    permission=PERMISSION,
    input=SendClaimIn,
    output=SendClaimOut,
    ai=INTERNAL,  # hub
)
def message_claim(ctx: OperationContext, data: SendClaimIn) -> SendClaimOut:
    """Take the send's key before Meta is called, or answer the first id of a key already sent."""
    hub = queries.known_hub(data.hub)
    if hub is None:
        raise queries.unknown_hub()
    now = timezone.now()
    existing = Send.objects.select_for_update().filter(hub=hub, idempotency_key=data.key).first()
    if existing is not None and existing.state == Send.State.SENT:
        return SendClaimOut(outcome="sent", send_id=existing.id, hub_id=hub.id, wa_message_id=existing.wa_message_id)
    if existing is not None and existing.updated_at > now - IN_FLIGHT:
        raise in_progress()
    number = PhoneNumber.objects.filter(hub=hub, is_active=True).first()
    if number is None or not number.access_token:
        raise queries.not_connected()
    _check_template(hub, data)
    send = _send_again(existing) if existing is not None else _new_send(hub, data.key)
    return SendClaimOut(
        outcome="claimed",
        send_id=send.id,
        hub_id=hub.id,
        phone_number_id=number.phone_number_id,
        token=number.access_token,
    )


def _check_template(hub: Hub, data: SendClaimIn) -> None:
    """A template the mirror has leaves only once Meta approved it; one it does not have yet is Meta's to judge."""
    if not data.template_name:
        return
    template = Template.objects.filter(hub=hub, name=data.template_name, language=data.template_language).first()
    if template is not None and template.status != Template.Status.APPROVED:
        raise Conflict(
            f"Meta has not approved the template «{template.name}» ({template.status}).",
            code="whatsapp.template_not_approved",
        )


def _send_again(send: Send) -> Send:
    """An earlier call with this key died or got no answer from Meta: it sends again."""
    send.state = Send.State.PENDING
    send.save(update_fields=["state", "updated_at"])
    return send


def _new_send(hub: Hub, key: str) -> Send:
    try:
        with transaction.atomic():
            return Send.objects.create(hub=hub, idempotency_key=key)
    except IntegrityError:
        # Another call with the same key claimed it a moment ago.
        raise in_progress() from None


@operation(
    "whatsapp.message.record",
    kind="command",
    permission=PERMISSION,
    input=SendRecordIn,
    output=SendRecordOut,
    ai=INTERNAL,  # hub
)
def message_record(ctx: OperationContext, data: SendRecordIn) -> SendRecordOut:
    """How Meta ended a claimed send: sent (its id), unknown (the key stays taken) or released (nothing left)."""
    send = Send.objects.select_for_update().filter(pk=data.send_id).first()
    if send is None:
        return SendRecordOut(outcome="gone")
    hub_id = send.hub_id
    if data.outcome == "released":
        send.delete()
    else:
        send.state = Send.State.SENT if data.outcome == "sent" else Send.State.UNKNOWN
        send.wa_message_id = data.wa_message_id
        send.save(update_fields=["state", "wa_message_id", "updated_at"])
    if data.needs_reconnect:
        PhoneNumber.objects.filter(hub_id=hub_id, is_active=True).update(needs_reconnect=True)
    if data.needs_reconnect:
        # The number's state moved: the Hub learns it in its snapshot.
        announce_channel(hub_id)
    record_event(ctx, events.MESSAGE_RECORDED, {"send_id": str(data.send_id), "outcome": data.outcome})
    return SendRecordOut(outcome=data.outcome)
