"""How a file of the conversation is served, to the panel's page and to the Hub.

The file is of a customer or of a mail: only a photo or a video opens where it is, and anything else (a page, a drawing
that could run a script, a PDF) is downloaded as bytes with no meaning. Nothing keeps it, and one opened on its own is
sandboxed. A player asks for the part it needs (RFC 9110, 14.2): Safari plays no video from a server that cannot answer
one.
"""

import re

from django.http import HttpResponse
from django.utils.http import content_disposition_header

#: What a browser shows as it is; the Hub's list is the same (its ``base/support_chat.py``).
SHOWN_TYPES = frozenset(
    {"image/png", "image/jpeg", "image/webp", "image/gif", "video/mp4", "video/webm", "video/quicktime"}
)
DOWNLOADED_TYPE = "application/octet-stream"
_PART = re.compile(r"bytes=([0-9]{0,18})-([0-9]{0,18})")


def file_response(name: str, content_type: str, content: bytes, asked: str = "") -> HttpResponse:
    """``content`` as the file ``name``, or the part of it that ``asked`` (the request's ``Range``) names."""
    shown = content_type in SHOWN_TYPES
    response = HttpResponse(content_type=content_type if shown else DOWNLOADED_TYPE)
    response["Content-Disposition"] = content_disposition_header(as_attachment=not shown, filename=name)
    response["Cache-Control"] = "private, no-store"
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    response["Accept-Ranges"] = "bytes"
    part = _part(asked, len(content))
    if part is None:
        response.content = content
    elif part:
        response.status_code = 206
        response["Content-Range"] = f"bytes {part.start}-{part.stop - 1}/{len(content)}"
        response.content = content[part.start : part.stop]
    else:
        response.status_code = 416
        response["Content-Range"] = f"bytes */{len(content)}"
    return response


def _part(asked: str, size: int) -> range | None:
    """The bytes ``asked`` names of a file of ``size``: empty when it has none of them, and ``None`` for the whole file,
    also when what is asked is not one part (several, or none that can be read)."""
    found = _PART.fullmatch(asked)
    if found is None:
        return None
    first, last = found.groups()
    if first:
        start, stop = int(first), min(int(last) + 1, size) if last else size
        return None if last and int(last) < start else range(start, stop)
    return range(max(size - int(last), 0), size) if last else None
