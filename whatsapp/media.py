"""``GET /whatsapp/media/<id>``: a customer's photo, voice note, video or document, opened from the Hub's inbox
(door 1 carries this address in ``media.url``).

The browser opens it with the person's erplora.com session (``<slug>.erplora.com`` and ``erplora.com`` are one
site, so the session travels); ``whatsapp.media.locate`` lets only an accepted member of the business through. The
bytes stream from Meta as they arrive and are never kept here nor cached. Everything is decided before the first
byte: Meta's answer about the attachment and the opening of its download.

What is not a picture, a sound or a video (a PDF, an HTML page a customer sent, an SVG that could run a script) is
never shown on erplora.com's origin: it is downloaded, sandboxed, with ``nosniff``.

Answers: 200 the bytes; 401 ``unauthorized`` without a session; 404 ``whatsapp.media_not_found`` (not this
person's business, not an attachment, or Meta no longer has it); 405; 409 ``whatsapp.not_connected`` (no connected
number); 409 ``whatsapp.reconnect_needed`` (Meta refused its permission, its 190, asking for the attachment or
downloading it: the number is marked «needs reconnecting»); 502 ``whatsapp.media_unavailable`` (Meta not reached,
failing, refusing the download for another reason, or pointing somewhere that is not Meta).

A person opens the link in a browser, which prefers HTML: a refusal is the site's error page with the reason in the
person's language, and without a session the browser goes to sign in and comes back. Whoever asks for JSON, or for
anything (``*/*``), gets the error envelope.
"""

import logging
from contextlib import ExitStack
from uuid import UUID

from django.contrib.auth.views import redirect_to_login
from django.http import HttpRequest, HttpResponse, JsonResponse, StreamingHttpResponse
from django.shortcuts import render
from django.utils.translation import gettext
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET
from live.context import OperationContext
from live.errors import Conflict, OperationError, Unauthorized

from whatsapp import meta, queries
from whatsapp.gateway.answers import EXPIRED_PERMISSION
from whatsapp.schemas import MediaIn, MediaOut, ReconnectIn
from whatsapp.services import phone_numbers, platform_actor

logger = logging.getLogger(__name__)

#: Shown in the browser; anything else is downloaded. SVG is a picture that can run a script: downloaded.
INLINE_PREFIXES = ("image/", "audio/", "video/")
NEVER_INLINE = frozenset({"image/svg+xml"})
#: Kept as Meta names them; anything else travels as bytes with no meaning.
DOWNLOADED = frozenset({"application/pdf"})
CHUNK = 64 * 1024
#: In the order a client that names neither, or asks for anything, gets them.
ANSWERS = ("application/json", "text/html")


def _wants_page(request: HttpRequest) -> bool:
    return request.get_preferred_type(ANSWERS) == "text/html"


def _refused(request: HttpRequest, refused: OperationError) -> HttpResponse:
    if _wants_page(request):
        return render(request, "whatsapp/media_refused.html", {"reason": refused.message}, status=refused.status)
    return JsonResponse(refused.envelope(), status=refused.status)


def _signed_out(request: HttpRequest) -> HttpResponse:
    if _wants_page(request):
        return redirect_to_login(request.get_full_path())
    refused = Unauthorized("Sign in to erplora.com to open this attachment.")
    return JsonResponse(refused.envelope(), status=refused.status)


def _unavailable() -> OperationError:
    return OperationError(
        gettext("Meta could not hand over this attachment now. Try again later."),
        code="whatsapp.media_unavailable",
        status=502,
    )


def _reconnect(ctx, hub_id) -> OperationError:
    """Meta's 190, asking for the attachment or downloading it: the number is marked «needs reconnecting»."""
    phone_numbers.number_reconnect_needed(ctx, ReconnectIn(hub_id=hub_id))
    return Conflict(gettext("WhatsApp needs connecting again to open attachments."), code="whatsapp.reconnect_needed")


class _Stream:
    """The download's bytes, and closing it when the response is closed (also if it was never read)."""

    def __init__(self, stack: ExitStack, upstream) -> None:
        self.stack, self.upstream = stack, upstream

    def __iter__(self):
        return self.upstream.iter_bytes(CHUNK)

    def close(self) -> None:
        self.stack.close()


def _content_type(mime: str) -> tuple[str, bool]:
    """The type served and whether it is shown in the browser."""
    clean = mime.split(";")[0].strip().lower()
    if clean.startswith(INLINE_PREFIXES) and clean not in NEVER_INLINE and "/" in clean and " " not in clean:
        return clean, True
    if clean in DOWNLOADED:
        return clean, False
    return "application/octet-stream", False


def _filename(name: str) -> str:
    safe = "".join(ch for ch in name if ch.isalnum() or ch in "._- ").strip()[:100]
    return safe or "attachment"


@never_cache
@require_GET
def media(request: HttpRequest, delivery_id: str) -> HttpResponse:
    if not request.user.is_authenticated:
        return _signed_out(request)
    ctx = platform_actor.platform_context()
    try:
        found = _locate(ctx, delivery_id, request.user.pk)
    except OperationError as refused:
        return _refused(request, refused)
    token = found.token.get_secret_value()
    try:
        info = meta.get(found.media_id, token=token)
    except (meta.MetaRefused, meta.MetaUnreachable) as failure:
        return _refused(request, _not_given(ctx, found.hub_id, failure))
    stack = ExitStack()
    try:
        upstream = stack.enter_context(meta.download(str(info.get("url") or ""), token=token))
    except (meta.MetaRefused, meta.MetaUnreachable) as failure:
        return _refused(request, _not_downloaded(ctx, found.hub_id, failure))
    return _streamed(_Stream(stack, upstream), info, found)


def _locate(ctx: OperationContext, delivery_id: str, user_id: int) -> MediaOut:
    """The attachment this person may open; an id that is not one is like one that does not exist."""
    try:
        key = UUID(delivery_id)
    except ValueError:
        raise queries.media_not_found() from None
    return queries.media_locate(ctx, MediaIn(delivery_id=key, user_id=user_id))


def _not_given(ctx: OperationContext, hub_id: UUID, failure: Exception) -> OperationError:
    """Meta did not say where the attachment is."""
    if isinstance(failure, meta.MetaUnreachable):
        return _unavailable()
    if failure.code == EXPIRED_PERMISSION:
        return _reconnect(ctx, hub_id)
    logger.info("whatsapp.media.refused meta_status=%s meta_code=%s", failure.status, failure.code)
    return queries.media_not_found()


def _not_downloaded(ctx: OperationContext, hub_id: UUID, failure: Exception) -> OperationError:
    """Meta said where the attachment is but its download did not open."""
    if isinstance(failure, meta.MetaUnreachable):
        logger.warning("whatsapp.media.unavailable error=%s", failure)
        return _unavailable()
    if failure.code == EXPIRED_PERMISSION:
        return _reconnect(ctx, hub_id)
    logger.warning("whatsapp.media.download_refused meta_status=%s meta_code=%s", failure.status, failure.code)
    return _unavailable()


def _streamed(stream: _Stream, info: dict, found: MediaOut) -> StreamingHttpResponse:
    served, inline = _content_type(str(info.get("mime_type") or found.mime_type))
    response = StreamingHttpResponse(stream, content_type=served)
    size = info.get("file_size")
    if isinstance(size, int) and size >= 0:
        response["Content-Length"] = str(size)
    disposition = "inline" if inline else f'attachment; filename="{_filename(found.filename)}"'
    response["Content-Disposition"] = disposition
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return response
