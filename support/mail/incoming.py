"""A mail that reached the chat's account, read from its bytes: no network and no database.

``read_envelope`` needs its headers alone: who writes, which mails it answers and whether a machine wrote it (an
out-of-office notice, a bounce, a list), by the standard headers they say it with (RFC 3834 and RFC 3464, and the ones
from before them). ``read_content`` reads the whole mail: what the person wrote (``reply_text``) and the files they sent.
"""

import hashlib
import mimetypes
import re
from collections.abc import Iterator
from dataclasses import dataclass
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from email.utils import parseaddr

from django.utils.html import escape

from support.attachments import IncomingFile
from support.mail.reply_text import Reply, one_page, reply_of_html, reply_of_text

MAIL_ID = re.compile(r"<[^<>\s]+>")
#: The longest id that is kept as it came: a header's line is no longer.
LONGEST_ID = 998
MACHINE_PRECEDENCES = frozenset({"auto_reply", "bulk", "junk", "list"})
MACHINE_HEADERS = ("X-Autoreply", "X-Autorespond", "X-Autoresponse", "X-Failed-Recipients")
MACHINE_SENDERS = frozenset({"mailer-daemon", "postmaster"})
#: The signature of a signed mail, which its program adds on its own: not a file the person sent.
SIGNATURE_TYPES = frozenset(
    {"application/pgp-signature", "application/pkcs7-signature", "application/x-pkcs7-signature"}
)


@dataclass(frozen=True)
class Envelope:
    """``answers`` are the ids of the mails it answers: the one answered first, then the thread's from the newest.
    ``automatic`` says how it is known that no person wrote it, and is empty when one did."""

    message_id: str
    sender: str
    sender_name: str
    answers: tuple[str, ...]
    automatic: str


@dataclass(frozen=True)
class Content:
    """``left_out`` names the files that did not come whole, of a mail too big to be read to its end."""

    text: str
    files: tuple[IncomingFile, ...]
    left_out: tuple[str, ...] = ()


def read_envelope(headers: bytes) -> Envelope:
    message = BytesParser(policy=policy.default).parsebytes(headers, headersonly=True)
    name, address = parseaddr(_header(message, "From"))
    answered = MAIL_ID.findall(_header(message, "In-Reply-To"))
    thread = MAIL_ID.findall(_header(message, "References"))
    return Envelope(
        message_id=_message_id(message, headers),
        sender=address.lower(),
        sender_name=name,
        answers=tuple(dict.fromkeys([*answered, *reversed(thread)])),
        automatic=_automatic(message, address.lower()),
    )


def read_content(raw: bytes, *, whole: bool = True) -> Content:
    """What the person wrote and sent. Without ``whole``, ``raw`` is only the beginning of the mail: its files may be cut
    anywhere, so none is taken."""
    parts = list(_leaves(BytesParser(policy=policy.default).parsebytes(raw)))
    attached = [part for part in parts if not _is_body(part) and part.get_content_type() not in SIGNATURE_TYPES]
    body = [part for part in parts if _is_body(part)]
    reply, html = _reply(body)
    sent = [part for part in attached if not _is_of_the_quote(part, html, reply)]
    # A photo sent without a word is only a photo. With nothing else in the mail, what looks quoted is better than nothing.
    text = reply.text if sent else reply.text or reply.everything
    if not whole:
        return Content(text=text, files=(), left_out=tuple(_name(part) for part in sent))
    return Content(text=text, files=tuple(_file(part) for part in sent))


def _header(message: EmailMessage, name: str) -> str:
    return " ".join(str(message.get(name, "")).split())


def _message_id(message: EmailMessage, headers: bytes) -> str:
    """The mail's own id, or one made of its headers (always the same for the same mail) when it has none to keep."""
    found = MAIL_ID.search(_header(message, "Message-ID"))
    if found and len(found.group()) <= LONGEST_ID:
        return found.group()
    return f"<{hashlib.sha256(headers).hexdigest()}@without-id.invalid>"


def _automatic(message: EmailMessage, sender: str) -> str:
    submitted = _header(message, "Auto-Submitted").split(";")[0].strip().lower()
    if submitted not in ("", "no"):
        return f"Auto-Submitted: {submitted}"
    precedence = _header(message, "Precedence").lower()
    if precedence in MACHINE_PRECEDENCES:
        return f"Precedence: {precedence}"
    if said := next((name for name in MACHINE_HEADERS if name in message), None):
        return said
    if message.get_content_type() == "multipart/report":
        return "multipart/report"
    if _header(message, "Return-Path") == "<>" or sender.split("@")[0] in MACHINE_SENDERS:
        return "bounce"
    return ""


def _leaves(part: EmailMessage) -> Iterator[EmailMessage]:
    """The parts of a mail that hold something, in their order; of the versions of one text, the richest (the last)."""
    if part.get_content_type() == "multipart/alternative":
        versions = list(part.iter_parts())
        readable = [version for version in versions if version.is_multipart() or _is_body(version)]
        for version in (readable or versions)[-1:]:
            yield from _leaves(version)
    elif part.get_content_maintype() == "multipart" and part.is_multipart():
        for inner in part.iter_parts():
            yield from _leaves(inner)
    else:
        yield part


def _is_body(part: EmailMessage) -> bool:
    return (
        part.get_content_type() in ("text/plain", "text/html")
        and part.get_content_disposition() != "attachment"
        and not part.get_filename()
    )


def _reply(body: list[EmailMessage]) -> tuple[Reply, str]:
    """What the person wrote, and the HTML it was read from (empty in a mail of text alone). Apple Mail cuts the text
    around each file, so every piece counts."""
    if all(part.get_content_type() == "text/plain" for part in body):
        return reply_of_text("\n\n".join(_decoded(part).strip("\r\n") for part in body)), ""
    pages = [
        _decoded(part)
        if part.get_content_type() == "text/html"
        else f"<p>{escape(_decoded(part).strip()).replace('\n', '<br>')}</p>"
        for part in body
    ]
    html = pages[0] if len(pages) == 1 else one_page(pages)
    return reply_of_html(html), html


def _decoded(part: EmailMessage) -> str:
    data = part.get_payload(decode=True) or b""
    try:
        return data.decode(part.get_content_charset("utf-8"))
    except (LookupError, UnicodeDecodeError):
        return data.decode("utf-8", "replace")


def _is_of_the_quote(part: EmailMessage, html: str, reply: Reply) -> bool:
    """Whether it is a picture the HTML shows out of what the person wrote: in the quote or in the signature."""
    identifier = _header(part, "Content-ID").strip("<>")
    return bool(identifier) and f"cid:{identifier}" in html and identifier not in reply.images


def _file(part: EmailMessage) -> IncomingFile:
    if part.get_content_type() == "message/rfc822":
        data = part.get_payload(0).as_bytes()
    else:
        data = part.get_payload(decode=True) or b""
    return IncomingFile(name=_name(part), content_type=part.get_content_type(), data=data)


def _name(part: EmailMessage) -> str:
    if name := part.get_filename():
        return name
    if part.get_content_type() == "message/rfc822" and part.is_multipart():
        return f"{_header(part.get_payload(0), 'Subject') or 'file'}.eml"
    return f"file{mimetypes.guess_extension(part.get_content_type()) or ''}"
