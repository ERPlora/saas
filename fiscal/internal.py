"""The Hub's two calls about a business's signed authorisation:

- ``POST /internal/hubs/{id}/representation``: the customer's documents, uploaded in the Hub's module, filed
  for the staff's review (``fiscal.representation.submit``, run as the platform in the owner's channel) →
  201 ``{status: "submitted", version, submitted_at}``.
- ``GET /internal/representation/model``: the model the customer signs (Anexo I, p. 11, of the AEAT's agreement
  017 for the direct representation of a client) with its blanks filled in and the RGPD page (``fiscal.anexo``,
  FISCAL-F06): ERPlora as representative, its stamp if the staff uploaded one, and the business when the Hub
  sends its details in the query (``ModelQueryIn``: tax ID, name and address, all optional; only a v2 signature
  covers the query, so a query signed with v1 alone is 401 ``signature_v2_required``). 422 ``invalid_payload``
  with ``fields`` for a value the model cannot carry.

Server to server, signed as ``/internal/auth/redeem`` (``accounts.signing.verify_signed``: HMAC-SHA256 +
timestamp, v1 over the body, v2 also over the method and the path), so no CSRF token. v1 covers the body
only, so a body that names a business must name the one of the path. The upload reads its body itself, up to
``MAX_BODY_BYTES``: Django's ``DATA_UPLOAD_MAX_MEMORY_SIZE`` (2.5 MB, for every other view) stays as it is.
Every refusal answers the single envelope ``{"error": {"code", "message", "fields"?}}``: 400 a
body that is no JSON object or a ``Content-Length`` that is no length, 401 the signature, 404 a business
unknown or deleted, 405 another method, 413 (``fiscal.body_too_large``) a body beyond ``MAX_BODY_BYTES``,
422 a broken rule (its ``fiscal.*`` code) or a malformed field (``invalid_payload``). Nothing is read before
the headers allow it: a ``Content-Length`` beyond the ceiling is 413 and a call without a signature or with a
timestamp out of the window is 401 from its headers alone; only then is the body read, measured and
verified. Behind Daphne the body arrives in memory, never in a temporary file on disk, up to ``MAX_BODY_BYTES``
(``config.asgi.BodiesInMemory``): the customer's identity documents are in it, in the clear (FISCAL-F03). The
field messages speak the language the Hub asks (``Accept-Language``). Nothing is cached: the answers carry
``Cache-Control: no-store``. Plain Django views, like ``hubs.internal``.
"""

import json
import logging
import time
from dataclasses import replace
from uuid import UUID

import pydantic
from django.conf import settings
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.utils import translation
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from live.errors import OperationError

from accounts.signing import live_secrets, may_be_signed, query_needs_v2, verify_request, verify_signed
from fiscal import anexo, queries
from fiscal.services import representation_grants
from fiscal.schemas import ModelQueryIn, RepresentationSubmitIn
from hubs.services.hub_callbacks import system_ctx_for

logger = logging.getLogger(__name__)

MODEL_FILENAME = "anexo-i-otorgamiento-representacion-erplora.pdf"
#: The largest upload body: four PDFs of 5 MB (``fiscal.documents.MAX_DOCUMENT_BYTES``) in base64 are about
#: 26.7 MB, plus the names and the JSON around them.
MAX_BODY_BYTES = 32 * 1024 * 1024


def _error(status: int, code: str, message: str, *, fields: dict[str, str] | None = None) -> JsonResponse:
    error = {"code": code, "message": message}
    if fields:
        error["fields"] = fields
    return JsonResponse({"error": error}, status=status)


def _not_allowed(request: HttpRequest, method: str) -> JsonResponse | None:
    """405 with ``Allow`` unless ``request`` is ``method``."""
    if request.method == method:
        return None
    response = _error(405, "method_not_allowed", f"Only {method} is allowed.")
    response["Allow"] = method
    return response


def _unauthorized(request: HttpRequest) -> JsonResponse:
    logger.warning("internal.fiscal.unauthorized path=%s", request.path)
    return _error(401, "unauthorized", "Missing, stale or invalid signature.")


def _only(request: HttpRequest, method: str) -> JsonResponse | None:
    """405 with ``Allow`` unless ``request`` is ``method``; then 401 unless it is signed, saying so when a query
    came signed with v1 alone (``signature_v2_required``: v1 signs the body only, never the query)."""
    refused = _not_allowed(request, method)
    if refused is None and not verify_request(request):
        if query_needs_v2(request.get_full_path(), request.headers):
            logger.warning("internal.fiscal.query_without_v2 path=%s", request.path)
            return _error(
                401,
                "signature_v2_required",
                "A call with a query string must be signed with X-Erplora-Signature-V2: v1 signs the body only.",
            )
        refused = _unauthorized(request)
    return refused


def _too_large(hub_id: UUID) -> JsonResponse:
    logger.warning("internal.fiscal.representation.too_large hub=%s", hub_id)
    return _error(
        413,
        "fiscal.body_too_large",
        f"The body may be {MAX_BODY_BYTES // (1024 * 1024)} MB at most.",
    )


def _stated_length(request: HttpRequest, hub_id: UUID) -> JsonResponse | None:
    """The refusal of the ``Content-Length`` alone, nothing read: 400 one that is no length, 413 one beyond
    ``MAX_BODY_BYTES``."""
    stated = request.META.get("CONTENT_LENGTH")
    if not stated:
        return None
    try:
        length = int(stated)
    except ValueError:
        length = -1
    if length < 0:
        return _error(400, "invalid_request", "Content-Length must be a length.")
    return _too_large(hub_id) if length > MAX_BODY_BYTES else None


def _body(request: HttpRequest, hub_id: UUID) -> bytes | JsonResponse:
    """The body, read from the stream (never ``request.body``, bound by ``DATA_UPLOAD_MAX_MEMORY_SIZE``), or
    413 if it goes beyond ``MAX_BODY_BYTES``. Read up to one byte past the ceiling, so a length understated or
    absent (HTTP reads a request without one as empty, or as chunked, which ASGI buffers as it arrives) is
    caught by what arrives."""
    body = request.read(MAX_BODY_BYTES + 1)
    return _too_large(hub_id) if len(body) > MAX_BODY_BYTES else body


def _signed(request: HttpRequest, body: bytes) -> bool:
    """``accounts.signing.verify_request`` over ``body``, the bytes this view read."""
    return verify_signed(
        request.method,
        request.get_full_path(),
        body,
        request.headers,
        secrets=live_secrets(),
        now=int(time.time()),
        max_age=settings.INTERNAL_SIGNATURE_MAX_AGE_SECONDS,
    )


def _fields(error: pydantic.ValidationError) -> dict[str, str]:
    """One message per field path (the first), as ``live`` words a malformed live subscription."""
    fields: dict[str, str] = {}
    for problem in error.errors():
        fields.setdefault(".".join(str(part) for part in problem["loc"]) or "__all__", problem["msg"])
    return fields


def _refused_by_headers(request: HttpRequest, hub_id: UUID) -> JsonResponse | None:
    """405 for another method, then the refusal of the ``Content-Length``, then 401 for headers that cannot be
    signed: nothing beyond the ceiling, nor from a call that cannot be signed, is read."""
    refused = _not_allowed(request, "POST")
    if refused is None:
        refused = _stated_length(request, hub_id)
    if refused is None and not may_be_signed(
        request.headers, now=int(time.time()), max_age=settings.INTERNAL_SIGNATURE_MAX_AGE_SECONDS
    ):
        refused = _unauthorized(request)
    return refused


def _signed_body(request: HttpRequest, hub_id: UUID) -> bytes | JsonResponse:
    """The body of the upload once its headers allow reading it and its signature holds, or the refusal."""
    refused = _refused_by_headers(request, hub_id)
    if refused is not None:
        return refused
    body = _body(request, hub_id)
    if isinstance(body, JsonResponse) or _signed(request, body):
        return body
    return _unauthorized(request)


def _submission(body: bytes, hub_id: UUID) -> RepresentationSubmitIn | JsonResponse:
    """The upload as the command's input, for the business of the path, or 400/422."""
    try:
        payload = json.loads(body)
    except ValueError:
        payload = None
    if not isinstance(payload, dict):
        return _error(400, "invalid_request", "The body must be a JSON object.")
    # The v1 signature covers the body only: a body that names a business must name the one of the path.
    if payload.get("hub_id", str(hub_id)) != str(hub_id):
        return _error(400, "invalid_request", "The body names another business than the path.")
    try:
        return RepresentationSubmitIn.model_validate({**payload, "hub_id": hub_id})
    except pydantic.ValidationError as broken:
        return _error(422, "invalid_payload", "Invalid payload", fields=_fields(broken))


def _filed(request: HttpRequest, hub_id: UUID, data: RepresentationSubmitIn) -> JsonResponse:
    """Runs ``fiscal.representation.submit`` as the platform, in the language the Hub asks: 201 or its refusal."""
    ctx = replace(system_ctx_for(hub_id), language=translation.get_language_from_request(request))
    try:
        result = representation_grants.representation_submit(ctx, data)
    except OperationError as refusal:
        logger.info("internal.fiscal.representation.refused hub=%s code=%s", hub_id, refusal.code)
        return JsonResponse(refusal.envelope(), status=refusal.status)
    logger.info("internal.fiscal.representation hub=%s version=%s", hub_id, result.version)
    return JsonResponse(result.model_dump(mode="json"), status=201)


@csrf_exempt
@never_cache
def representation(request: HttpRequest, hub_id: UUID) -> JsonResponse:
    body = _signed_body(request, hub_id)
    if isinstance(body, JsonResponse):
        return body
    data = _submission(body, hub_id)
    if isinstance(data, JsonResponse):
        return data
    return _filed(request, hub_id, data)


@csrf_exempt
@never_cache
def representation_model(request: HttpRequest) -> HttpResponse:
    refused = _only(request, "GET")
    if refused is not None:
        return refused
    try:
        business = ModelQueryIn.model_validate(request.GET.dict())
    except pydantic.ValidationError as invalid:
        return _error(422, "invalid_payload", "Invalid payload", fields=_fields(invalid))
    stamp = queries.representative_stamp()
    if stamp is None:
        logger.warning("fiscal.model.without_stamp: ERPlora's stamp is not uploaded (or cannot be read)")
    known = business.model_dump()
    taxpayer = (
        anexo.Party(
            name=known["taxpayer_name"],
            tax_id=known["taxpayer_tax_id"],
            municipality=known["municipality"],
            street=known["street"],
            number=known["number"],
        )
        if any(known.values())
        else None
    )
    pdf = anexo.render(taxpayer=taxpayer, representative=queries.representative(), stamp=stamp)
    response = HttpResponse(pdf, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{MODEL_FILENAME}"'
    return response
