"""A file of a message before it is kept: its limits, its name and its type."""

import re
from dataclasses import dataclass
from pathlib import PurePosixPath

#: What a message written in the chat may carry. A mailbox rarely takes more than 25 MB a mail, and a file grows by a
#: third on its way there.
MAX_FILES = 5
MAX_TOTAL_BYTES = 20 * 1024 * 1024
#: The body that carries such a message: its files in base64 and, around them, its text and its names in JSON.
MAX_BODY_BYTES = 4 * -(-MAX_TOTAL_BYTES // 3) + 512 * 1024
MAX_NAME = 200
MAX_TYPE = 100

UNKNOWN_TYPE = "application/octet-stream"
_TYPE = re.compile(r"[a-z0-9][\w.+-]*/[a-z0-9][\w.+-]*", re.ASCII)


@dataclass(frozen=True)
class IncomingFile:
    """A file as it came, from a browser or a mail: its name and its type are only what the sender says."""

    name: str
    content_type: str
    data: bytes

    @property
    def size(self) -> int:
        return len(self.data)


def clean_name(name: str) -> str:
    """The last part of ``name`` without control characters, cut before its extension when it is too long."""
    base = "".join(ch for ch in name.replace("\\", "/").rsplit("/", 1)[-1] if ch.isprintable()).strip()
    if not base.strip("."):
        return "file"
    if len(base) <= MAX_NAME:
        return base
    extension = PurePosixPath(base).suffix[:20]
    return base[: MAX_NAME - len(extension)] + extension


def clean_type(content_type: str) -> str:
    """``type/subtype`` in lower case without its parameters, or the type of an unknown file."""
    kind = content_type.split(";", 1)[0].strip().lower()
    return kind if len(kind) <= MAX_TYPE and _TYPE.fullmatch(kind) else UNKNOWN_TYPE
