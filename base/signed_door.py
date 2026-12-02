"""A door of ``/internal`` the Hub calls: a signed POST whose JSON body is the door's contract.

Server to server, signed as every ``/internal`` call (``accounts.signing``: v1 over the body, or v2 also over the method
and the path; ±300 s; the current or the previous secret), so no CSRF token. Every door refuses the same, in the single
envelope: 405 ``method_not_allowed``, 413 ``payload_too_large`` (over its ``max_bytes``; Django's
``DATA_UPLOAD_MAX_MEMORY_SIZE`` does not bound it), 401 ``unauthorized`` (unsigned, stale or another secret; decided by
the headers before the body is read when they already rule it out) and 422 ``invalid_payload`` (not JSON, or not the
contract, with the failing ``fields``).
"""

import json
import logging
import time
from collections.abc import Callable
from functools import wraps

from django.conf import settings
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from live.errors import OperationError
from pydantic import BaseModel, ValidationError

from accounts.signing import live_secrets, may_be_signed, verify_signed

logger = logging.getLogger(__name__)

#: The largest body a door reads unless it says otherwise.
MAX_BODY_BYTES = 256 * 1024


class Refused(Exception):
    """A call a door does not answer, and what it says instead."""

    def __init__(self, status: int, code: str, message: str, fields: dict[str, str] | None = None) -> None:
        super().__init__(message)
        self.status, self.code, self.message, self.fields = status, code, message, fields

    def response(self) -> JsonResponse:
        error = {"code": self.code, "message": self.message, **({"fields": self.fields} if self.fields else {})}
        response = JsonResponse({"error": error}, status=self.status)
        if self.status == 405:
            response["Allow"] = "POST"
        return response


def door[Payload: BaseModel](schema: type[Payload], *, max_bytes: int = MAX_BODY_BYTES) -> Callable:
    """Make ``answer(request, data)`` the view of a signed door whose body, of ``max_bytes`` at most, is a ``schema``.
    What an operation refuses is answered as its envelope."""

    def decorate(answer: Callable[[HttpRequest, Payload], HttpResponse]) -> Callable[[HttpRequest], HttpResponse]:
        @csrf_exempt
        @never_cache
        @wraps(answer)
        def view(request: HttpRequest) -> HttpResponse:
            try:
                return answer(request, _read(request, schema, max_bytes))
            except Refused as refused:
                return refused.response()
            except OperationError as refused:
                return JsonResponse(refused.envelope(), status=refused.status)

        return view

    return decorate


def _read[Payload: BaseModel](request: HttpRequest, schema: type[Payload], max_bytes: int) -> Payload:
    """The body of a call that is the Hub's, as ``schema``."""
    if request.method != "POST":
        raise Refused(405, "method_not_allowed", "Only POST is allowed.")
    if _stated_length(request) > max_bytes:
        raise _too_large(max_bytes)
    now = int(time.time())
    max_age = settings.INTERNAL_SIGNATURE_MAX_AGE_SECONDS
    if not may_be_signed(request.headers, now=now, max_age=max_age):
        raise _unauthorized(request)
    raw = request.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise _too_large(max_bytes)
    signed = verify_signed(
        request.method, request.get_full_path(), raw, request.headers, secrets=live_secrets(), now=now, max_age=max_age
    )
    if not signed:
        raise _unauthorized(request)
    return _parsed(raw, schema)


def _stated_length(request: HttpRequest) -> int:
    try:
        return int(request.META.get("CONTENT_LENGTH") or 0)
    except ValueError:
        return 0


def _parsed[Payload: BaseModel](raw: bytes, schema: type[Payload]) -> Payload:
    try:
        payload = json.loads(raw)
    except ValueError:
        raise Refused(422, "invalid_payload", "The body is not JSON.") from None
    try:
        return schema.model_validate(payload)
    except ValidationError as invalid:
        fields = {
            ".".join(str(part) for part in error["loc"]) or "body": error["msg"]
            for error in invalid.errors(include_input=False, include_url=False)
        }
        raise Refused(422, "invalid_payload", "The body is not the door's contract.", fields) from None


def _unauthorized(request: HttpRequest) -> Refused:
    logger.warning("internal.unauthorized path=%s", request.path)
    return Refused(401, "unauthorized", "Missing, stale or invalid signature.")


def _too_large(max_bytes: int) -> Refused:
    return Refused(413, "payload_too_large", f"The body exceeds {max_bytes} bytes.")
