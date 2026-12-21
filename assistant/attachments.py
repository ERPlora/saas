"""The attachments of a question: images for the model to see, documents turned into their text.

A user message's content may be a list of parts. Besides ``{"type": "text"}``:

- ``{"type": "image_url", "image_url": {"url": "data:image/<png|jpeg|webp|gif>;base64,…"}}``: goes to the model as it
  is if it sees images (``AIModel.supports_vision``); otherwise, or if it is not such an image (an address, another
  type), a note in its place. erplora.com downloads no image: a provider would fetch an address on its own.
- ``{"type": "input_file", "filename", "mime_type", "data": "<base64>"}``: a PDF (pypdf), a Word document
  (python-docx, its tables in their place, a row per line), a spreadsheet (openpyxl, a section per sheet), each row
  with its cells joined by « | », or plain text, CSV, Markdown or JSON, turned into a ``text`` part
  ``[Attachment: <name>]`` with at most ``MAX_EXTRACTED_CHARS``. A PDF that opens, of up to ``MAX_PDF_DOCUMENT_PAGES``,
  goes as it is to a model that sees images (Chat Completions' ``file`` part, which each provider reads whole, the
  pictures of a scanned page too); its text is only for a model that cannot see. A longer PDF goes to every model as
  its text, because a whole one is paid page by page on every turn of the conversation. A document by address
  (``file_url``) is not downloaded.

Everything happens in memory: nothing is written to disk. A Word document or a spreadsheet is a zip, checked before
it is opened (``MAX_UNZIPPED_BYTES``, ``MAX_ZIP_ENTRIES``), so a small file cannot unfold into gigabytes. What cannot
be read becomes a note for the model, never a failed turn; the file's name stays out of the logs. Each
attachment's data has a limit (``MAX_ATTACHMENT_BYTES``) and a conversation a number of them (``MAX_ATTACHMENTS``):
over them the turn is refused (``turn.TurnRefused``, 413), never cut; their data does not count in the text's limit.
"""

from __future__ import annotations

import base64
import binascii
import io
import logging
import os
import zipfile

logger = logging.getLogger(__name__)

#: The base64 of one attachment (about 9 MB of file).
MAX_ATTACHMENT_BYTES = 12 * 1024 * 1024
#: The attachments of a conversation (the Hub sends it whole on every turn).
MAX_ATTACHMENTS = 20
#: The text of one document the model reads.
MAX_EXTRACTED_CHARS = 100_000
#: The pages of a PDF that are read.
MAX_PDF_PAGES = 300
#: The pages of a PDF a model that sees reads whole; a longer one goes as its text.
MAX_PDF_DOCUMENT_PAGES = 20
#: What a Word document or a spreadsheet may unfold into, and its files.
MAX_UNZIPPED_BYTES = 64 * 1024 * 1024
MAX_ZIP_ENTRIES = 10_000
IMAGE_TYPES = frozenset({"image/png", "image/jpeg", "image/webp", "image/gif"})
WORD = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
SHEET = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
TEXT_EXTENSIONS = (".txt", ".md", ".csv", ".json")


class Unreadable(Exception):
    """A document whose text cannot be read; the message says why (never its name)."""


def parts(messages: list[dict]):
    """``(message, index, part)`` of every part of a list content."""
    for message in messages:
        content = message.get("content")
        if isinstance(content, list):
            for index, part in enumerate(content):
                if isinstance(part, dict):
                    yield message, index, part


def blob(part: dict) -> str | None:
    """The base64 an attachment part carries, or ``None``."""
    if part.get("type") == "image_url":
        url = (part.get("image_url") or {}).get("url") if isinstance(part.get("image_url"), dict) else None
        return url if isinstance(url, str) and url.startswith("data:") else None
    if part.get("type") == "input_file":
        data = part.get("data")
        return data if isinstance(data, str) and data else None
    return None


def check(messages: list[dict]) -> None:
    """Refuse (413) a conversation with an attachment over ``MAX_ATTACHMENT_BYTES`` or more than ``MAX_ATTACHMENTS``."""
    from assistant.turn import TurnRefused

    count = 0
    for _message, _index, part in parts(messages):
        if part.get("type") not in ("image_url", "input_file"):
            continue
        count += 1
        data = blob(part)
        if data is not None and len(data) > MAX_ATTACHMENT_BYTES:
            raise TurnRefused(413, "payload_too_large", f"An attachment exceeds {MAX_ATTACHMENT_BYTES} bytes of base64.")
    if count > MAX_ATTACHMENTS:
        raise TurnRefused(413, "payload_too_large", f"The conversation has more than {MAX_ATTACHMENTS} attachments.")


def without_data(messages: list[dict]) -> list[dict]:
    """``messages`` with each attachment's data left out, to measure the text."""
    measured = []
    for message in messages:
        content = message.get("content")
        if not isinstance(content, list):
            measured.append(message)
            continue
        measured.append({**message, "content": [_dataless(part) for part in content]})
    return measured


def _dataless(part):
    if not isinstance(part, dict) or blob(part) is None:
        return part
    if part.get("type") == "image_url":
        return {**part, "image_url": {"url": "<image>"}}
    return {**part, "data": "<data>"}


def expand(messages: list[dict]) -> list[dict]:
    """``messages`` with each document turned into its text (a PDF that opens keeps its data beside it, for
    ``for_model``) and each image that is not one the model may see turned into a note. Never raises."""
    expanded = []
    for message in messages:
        content = message.get("content")
        if not isinstance(content, list):
            expanded.append(message)
            continue
        expanded.append({**message, "content": [_expanded(part) for part in content]})
    return expanded


def _expanded(part):
    if not isinstance(part, dict):
        return part
    if part.get("type") == "input_file":
        return _document(part)
    if part.get("type") == "image_url":
        url = blob(part)
        if url is None or _data_type(url) not in IMAGE_TYPES:
            return note("image", "only an image inside the message (PNG, JPEG, WebP or GIF) is read")
    return part


def for_model(messages: list[dict], *, vision: bool) -> list[dict]:
    """The conversation, once ``expand``ed, as a model sees it: a model that sees images gets each PDF as it is, and
    one that cannot gets the PDF's text and a note in each image's place."""
    seen = []
    for message in messages:
        content = message.get("content")
        if not isinstance(content, list):
            seen.append(message)
            continue
        seen.append({**message, "content": [_seen(part, vision=vision) for part in content]})
    return seen


def seeing(candidates: list, messages: list[dict]) -> list:
    """The ``candidates`` that can read the conversation, once ``expand``ed: the ones that see images when it carries
    what only sight reads (an image, or a PDF with no text in it, a scan); else all of them."""
    sight = any(part.get("type") == "image_url" or part.get("scanned") is True for _message, _index, part in parts(messages))
    return [candidate for candidate in candidates if candidate.supports_vision] if sight else list(candidates)


def _seen(part, *, vision: bool):
    if not isinstance(part, dict):
        return part
    if part.get("type") == "input_file":
        if vision:
            return {"type": "file", "file": {"filename": part["filename"], "file_data": f"data:application/pdf;base64,{part['data']}"}}
        return {"type": "text", "text": part["text"]}
    if part.get("type") == "image_url" and not vision:
        return {"type": "text", "text": "[An image: this model cannot see images; tell the person so.]"}
    return part


def note(name: str, reason: str) -> dict:
    return {"type": "text", "text": f"[Attachment {name}: could not be read ({reason}).]"}


def _data_type(url: str) -> str:
    head = url[len("data:") : url.find(",")] if "," in url else ""
    return head.split(";")[0].strip().lower()


def _payload(data: str) -> str:
    """The base64 of an attachment's data, sent bare or as a data address."""
    text = data.strip()
    if text.startswith("data:"):
        if "," not in text:
            raise Unreadable("malformed data address")
        text = text[text.find(",") + 1 :]
    return text


def _decoded(payload: str) -> bytes:
    try:
        return base64.b64decode(payload, validate=True)
    except (binascii.Error, ValueError):
        raise Unreadable("not valid base64") from None


def _document(part: dict) -> dict:
    name = str(part.get("filename") or part.get("name") or "document")
    mime = str(part.get("mime_type") or "").lower()
    data = part.get("data")
    if not isinstance(data, str) or not data:
        reason = "documents are read only inside the message" if part.get("file_url") or part.get("url") else "empty"
        return note(name, reason)
    try:
        payload = _payload(data)
        text, pages = _contents(_decoded(payload), mime, name)
    except Unreadable as problem:
        logger.info("assistant.attachments.unreadable type=%s reason=%s", _kind(mime, name), problem)
        return note(name, str(problem))
    except Exception as problem:  # noqa: BLE001 - a broken file of any library is a note, never a failed turn
        logger.info("assistant.attachments.unreadable type=%s reason=%s", _kind(mime, name), type(problem).__name__)
        return note(name, "the file is damaged")
    if _is_pdf(mime, name):
        return _pdf_part(name, payload, text, pages)
    return _read(name, text)


def _pdf_part(name: str, payload: str, text: str, pages: int) -> dict:
    """A PDF whole, with its text beside it for a model that cannot see; one of more than ``MAX_PDF_DOCUMENT_PAGES``
    only as its text, or a note if it has none."""
    read = _read(name, text)
    if pages <= MAX_PDF_DOCUMENT_PAGES:
        pdf = {"type": "input_file", "filename": name, "mime_type": "application/pdf", "data": payload, "text": read["text"]}
        return {**pdf, "scanned": not text.strip()}
    if text.strip():
        return read
    return note(
        name,
        f"it has more than {MAX_PDF_DOCUMENT_PAGES} pages and no text in it, likely a scan: ask for only the pages that matter",
    )


def _read(name: str, text: str) -> dict:
    """The ``text`` part of a document's text."""
    text = text.strip()
    if not text:
        return {
            "type": "text",
            "text": f"[Attachment {name}: no text in it (likely a scanned document); if asked about it, say you could not read it.]",
        }
    if len(text) > MAX_EXTRACTED_CHARS:
        text = text[:MAX_EXTRACTED_CHARS] + "\n[…cut…]"
    return {"type": "text", "text": f"[Attachment: {name}]\n{text}"}


def _is_pdf(mime: str, name: str) -> bool:
    return mime == "application/pdf" or name.lower().endswith(".pdf")


def _kind(mime: str, name: str) -> str:
    """What a log may say of a file: its type or its extension, never its name."""
    return mime or os.path.splitext(name)[1].lower() or "unknown"


def _contents(raw: bytes, mime: str, name: str) -> tuple[str, int]:
    """A document's text and, if it is a PDF, its pages (0 otherwise)."""
    if _is_pdf(mime, name):
        return _pdf(raw)
    return extract(raw, mime, name), 0


def extract(raw: bytes, mime: str, name: str) -> str:
    lowered = name.lower()
    if mime == WORD or lowered.endswith(".docx"):
        return _docx(raw)
    if mime == SHEET or lowered.endswith(".xlsx"):
        return _xlsx(raw)
    if mime.startswith("text/") or mime == "application/json" or lowered.endswith(TEXT_EXTENSIONS):
        return raw.decode("utf-8", errors="replace")
    raise Unreadable("this kind of file is not read: send a PDF, Word (.docx), Excel (.xlsx) or text file")


def _pdf(raw: bytes) -> tuple[str, int]:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(raw))
    pages = []
    total = 0
    for page in reader.pages[:MAX_PDF_PAGES]:
        text = page.extract_text() or ""
        pages.append(text)
        total += len(text)
        if total > MAX_EXTRACTED_CHARS:
            break
    return "\n".join(pages), len(reader.pages)


def _unzippable(raw: bytes) -> None:
    """A zip that unfolds into no more than ``MAX_UNZIPPED_BYTES`` in ``MAX_ZIP_ENTRIES`` files, or ``Unreadable``."""
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            entries = archive.infolist()
    except zipfile.BadZipFile:
        raise Unreadable("the file is damaged") from None
    if len(entries) > MAX_ZIP_ENTRIES or sum(entry.file_size for entry in entries) > MAX_UNZIPPED_BYTES:
        raise Unreadable("the file unfolds into too much")


def _docx(raw: bytes) -> str:
    from docx import Document
    from docx.table import Table

    _unzippable(raw)
    blocks = Document(io.BytesIO(raw)).iter_inner_content()
    return "\n".join(_table_text(block) if isinstance(block, Table) else block.text for block in blocks)


def _table_text(table) -> str:
    """A line per row with something in it, its cells as a spreadsheet's (``_row_line``); a cell of two lines stays
    on its row's."""
    rows = (_row_line(tuple(cell.text.replace("\n", " ") or None for cell in row.cells)) for row in table.rows)
    return "\n".join(line for line in rows if line is not None)


def _xlsx(raw: bytes) -> str:
    from openpyxl import load_workbook

    _unzippable(raw)
    book = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    try:
        return _sheets_text(book.worksheets)
    finally:
        book.close()


def _sheets_text(worksheets) -> str:
    """A section ``# <title>`` per sheet with something in it, up to the row that passes ``MAX_EXTRACTED_CHARS``."""
    sections, total = [], 0
    for sheet in worksheets:
        lines = _sheet_lines(sheet, MAX_EXTRACTED_CHARS - total)
        total += sum(len(line) + 1 for line in lines)
        if lines:
            sections.append(f"# {sheet.title}\n" + "\n".join(lines))
        if total > MAX_EXTRACTED_CHARS:
            break
    return "\n\n".join(sections)


def _sheet_lines(sheet, room: int) -> list[str]:
    """The rows of ``sheet`` with something in them, up to the one that passes ``room`` characters."""
    lines, used = [], 0
    for row in sheet.iter_rows(values_only=True):
        line = _row_line(row)
        if line is None:
            continue
        lines.append(line)
        used += len(line) + 1
        if used > room:
            break
    return lines


def _row_line(row: tuple) -> str | None:
    """A row's cells joined by « | », without its empty cells at the end; ``None`` for an empty row."""
    cells = list(row)
    while cells and cells[-1] is None:
        cells.pop()
    return " | ".join("" if cell is None else str(cell) for cell in cells) if cells else None
