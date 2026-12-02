"""ASGI entry point of the SaaS: the ``application`` that Daphne serves.

``ignore_root_path`` wraps it because Daphne trusts its client's own ``Daphne-Root-Path`` header:
it copies it into ``scope["root_path"]``, which Django takes as the script prefix, stripped from the
path it resolves and put in front of every URL it builds. The project is served at the root of its
host, so that prefix is always empty and a request is answered for its real path (ERPlora/saas#2).

``refuse_websockets`` wraps that: erplora.com serves no WebSocket (no channels; the Hub's ``/ws/print`` is the
Hub's). Django's handler raises on a non-HTTP scope, an error in the log on every attempt; the handshake is refused
instead (``websocket.close``, which Daphne answers with 403).

``BodiesInMemory`` is Django's handler with one change: the body of the Hub's doors that carry documents, files or audio
(``IN_MEMORY_PATHS``) stays in memory. Django reads every body into a file that moves to disk past
``FILE_UPLOAD_MAX_MEMORY_SIZE`` (2.5 MB), before any view; a turn with its attachments, a dictation, a message to support
with its files or the customer's signed authorisation with its identity documents is larger, and none of them
touches the disk. Each door up to its own ceiling; what passes it, or a declared length over it, is received and
dropped, never kept, and the door answers 413. Those doors are under ``/internal``, not published on the ALB: only
the Hub reaches them; but for the panel's own: the turn of its assistant (``/api/assistant/turn``), the same conversation
and attachments for the signed-in account, its dictation (``/api/assistant/transcribe``) and its messages to support
(``/api/support/messages/send``).

https://docs.djangoproject.com/en/6.1/howto/deployment/asgi/
"""

import contextvars
import io
import os
import re

import django
from django.core.exceptions import RequestAborted
from django.core.handlers.asgi import ASGIHandler
from django.utils.module_loading import import_string
from live.asgi import ignore_root_path

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

#: The paths whose body stays in memory, each with the setting of its door's ceiling (``module.NAME``).
IN_MEMORY_PATHS = (
    (re.compile(r"/internal/(?:assistant|speech)/"), "assistant.internal.TURN_BODY_BYTES"),
    # The turn of the panel's own assistant: the same conversation and attachments.
    (re.compile(r"/api/assistant/turn\Z"), "assistant.internal.TURN_BODY_BYTES"),
    # The panel's own dictation.
    (re.compile(r"/api/assistant/transcribe\Z"), "assistant.internal.TRANSCRIBE_BODY_BYTES"),
    (re.compile(r"/internal/hubs/[^/]+/representation\Z"), "fiscal.internal.MAX_BODY_BYTES"),
    # A message to support with its files, from the panel and from the Hub.
    (re.compile(r"/(?:api|internal)/support/messages/send\Z"), "support.attachments.MAX_BODY_BYTES"),
)
#: The ceiling of the request in hand when its body stays in memory (``None``: Django's own reading).
_in_memory_ceiling: contextvars.ContextVar[int | None] = contextvars.ContextVar("in_memory_ceiling", default=None)


def body_ceiling(scope: dict) -> int | None:
    """How much of the body of ``scope`` stays in memory: ``None`` for Django's own reading (every other path), its
    door's ceiling for ``IN_MEMORY_PATHS``, and nothing when the declared length is already over it."""
    limit = next((limit for pattern, limit in IN_MEMORY_PATHS if pattern.match(scope["path"])), None)
    if limit is None:
        return None
    ceiling = import_string(limit)
    declared = dict(scope.get("headers") or []).get(b"content-length", b"")
    return 0 if declared.isdigit() and int(declared) > ceiling else ceiling


class BodiesInMemory(ASGIHandler):
    """Django's ASGI handler, keeping in memory the body of ``IN_MEMORY_PATHS``."""

    async def handle(self, scope, receive, send):
        token = _in_memory_ceiling.set(body_ceiling(scope))
        try:
            await super().handle(scope, receive, send)
        finally:
            _in_memory_ceiling.reset(token)

    async def read_body(self, receive):
        """The body in memory, at most one byte over its ceiling (so the door sees it is too big); the rest is
        received and dropped, as every message of the body must be read before the response."""
        ceiling = _in_memory_ceiling.get()
        if ceiling is None:
            return await super().read_body(receive)
        body = io.BytesIO()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                raise RequestAborted()
            room = ceiling + 1 - body.tell()
            if room > 0:
                body.write(message.get("body", b"")[:room])
            if not message.get("more_body", False):
                break
        body.seek(0)
        return body


def get_asgi_application() -> BodiesInMemory:
    """``django.core.asgi.get_asgi_application`` with ``BodiesInMemory``."""
    django.setup(set_prefix=False)
    return BodiesInMemory()


def refuse_websockets(app):
    """``app`` for HTTP; every WebSocket handshake refused (policy violation, 1008) without reaching Django."""

    async def application(scope, receive, send):
        if scope["type"] == "websocket":
            await receive()
            await send({"type": "websocket.close", "code": 1008})
            return
        await app(scope, receive, send)

    return application


application = refuse_websockets(ignore_root_path(get_asgi_application()))
