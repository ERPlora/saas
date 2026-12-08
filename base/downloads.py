"""A file an operation returns (``filename``, ``content_type``, ``content``), answered by its route as the file itself
(``Content-Disposition: attachment``), and how the OpenAPI says so."""

from django.http import HttpResponse
from django.utils.http import content_disposition_header


def file_response(document) -> HttpResponse:
    """The document as the file itself; a name with accents travels encoded (RFC 6266), as browsers read it."""
    response = HttpResponse(document.content, content_type=document.content_type)
    response["Content-Disposition"] = content_disposition_header(as_attachment=True, filename=document.filename)
    return response


def binary_answer(*content_types: str) -> dict:
    """The file in the route's 200, of any of ``content_types``: keyed by the int ``200``, as ninja keys its own, so
    the two merge into one response (the text ``"200"`` wrote the key twice in /api/openapi.json)."""
    binary = {"schema": {"type": "string", "format": "binary"}}
    return {"responses": {200: {"content": dict.fromkeys(content_types, binary)}}}
