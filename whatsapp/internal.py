"""The WhatsApp doors erplora.com serves to the Hub, ``POST /internal/whatsapp/…`` (the Hub's WORKBOOK
``whatsapp_inbox``, «Contrato con el SaaS», doors 5–9; the Hub calls them from ``apps/whatsapp_inbox/gateway.py``),
and the proposed doors 10–12 of connecting a number (``config``, ``connect``, ``disconnect``; the whatsapp
WORKBOOK, «Contrato con el Hub»).

Server to server, signed as every ``/internal`` call (``accounts.signing``: v1 over the body, which the Hub signs
today, or v2; ±300 s; the current or the previous secret), so no CSRF token. Plain Django views, as
``fiscal_gateway.internal``, until the ``/internal`` ninja API. The contract is not renamed: same paths, fields,
codes and answers.

Every door: 401 ``unauthorized`` (unsigned, stale or another secret; decided by the headers before the body is
read when they already rule it out), 405 ``method_not_allowed``, 413 ``payload_too_large`` (over
``MAX_BODY_BYTES``; doors 5 and 8, which carry a header's file, over ``MAX_TEMPLATE_BODY_BYTES``), 422
``invalid_payload`` (not JSON or not the contract, with the failing ``fields``), 404
``hub_unknown`` (``hub`` names no business the SaaS knows, a demo included). The rest of each answer is
the door's (``gateway``).
"""

from functools import wraps

from django.http import HttpRequest, JsonResponse
from pydantic import BaseModel

from base.signed_door import MAX_BODY_BYTES, Refused, door
from whatsapp.gateway import deliveries, message_templates, number_connection, sending
from whatsapp.schemas import ConfigIn, ConnectIn, DisconnectIn, EraseIn, SendIn, TemplateDeleteIn, TemplateIn
from whatsapp.templates import MAX_SAMPLE_BYTES

#: The largest body of doors 5 and 8 (``MAX_BODY_BYTES``, every other door's, fits a template with its examples and
#: buttons many times over): a template and the heaviest file of a header (``templates.MAX_SAMPLE_BYTES``) in base64.
MAX_TEMPLATE_BODY_BYTES = MAX_BODY_BYTES + 4 * -(-MAX_SAMPLE_BYTES // 3)
IDEMPOTENCY_HEADER = "Idempotency-Key"
MAX_KEY_LENGTH = 255


def _door(schema: type[BaseModel], *, keyed: bool = False, max_bytes: int = MAX_BODY_BYTES):
    """A signed door (``base.signed_door``) reading ``schema`` (and the ``Idempotency-Key`` when ``keyed``) from a body of
    ``max_bytes`` at most and answering ``answer``'s ``(status, body)``."""

    def decorate(answer):
        @door(schema, max_bytes=max_bytes)
        @wraps(answer)
        def view(request: HttpRequest, data: BaseModel) -> JsonResponse:
            status, body = answer(data, _key(request)) if keyed else answer(data)
            return JsonResponse(body, status=status)

        return view

    return decorate


def _key(request: HttpRequest) -> str:
    key = request.headers.get(IDEMPOTENCY_HEADER, "").strip()
    if not key or len(key) > MAX_KEY_LENGTH:
        raise Refused(
            422,
            "invalid_payload",
            f"The {IDEMPOTENCY_HEADER} header (1 to {MAX_KEY_LENGTH} characters) is required.",
            {IDEMPOTENCY_HEADER: "required, 1 to 255 characters"},
        )
    return key


@_door(SendIn, keyed=True, max_bytes=MAX_TEMPLATE_BODY_BYTES)
def send(data: SendIn, key: str) -> tuple[int, dict]:
    """Door 5: send a text or a template for the business, once per ``Idempotency-Key``."""
    return sending.send(data, key)


@_door(EraseIn)
def erase(data: EraseIn) -> tuple[int, dict]:
    """Door 6: forget what is kept of a customer's number for the business."""
    return deliveries.erase(data)


@_door(TemplateIn, keyed=True, max_bytes=MAX_TEMPLATE_BODY_BYTES)
def templates(data: TemplateIn, key: str) -> tuple[int, dict]:
    """Door 8: register a template at Meta for the business (new, or an edit of its ``meta_id``), once per key; a
    header's file is uploaded to Meta first."""
    return message_templates.submit_template(data, key)


@_door(TemplateDeleteIn)
def templates_delete(data: TemplateDeleteIn) -> tuple[int, dict]:
    """Door 9: delete that one template, in that language, at Meta."""
    return message_templates.delete_template(data)


@_door(ConfigIn)
def config(data: ConfigIn) -> tuple[int, dict]:
    """Door 10: what the Hub's screen opens Meta's window (Embedded Signup) with."""
    return number_connection.config(data)


@_door(ConnectIn)
def connect(data: ConnectIn) -> tuple[int, dict]:
    """Door 11: connect the number Meta's window chose, with its one-time code."""
    return number_connection.connect(data)


@_door(DisconnectIn)
def disconnect(data: DisconnectIn) -> tuple[int, dict]:
    """Door 12: disconnect the business's number."""
    return number_connection.disconnect(data)
