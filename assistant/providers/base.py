"""What every provider's client shares: the normalized events, the request of one turn, the reading
of a server-sent stream and the classification of upstream failures.

Each concrete client (``openai``, ``deepseek``, ``anthropic``, ``gemini``) translates the canonical conversation (the
Chat Completions shape: ``system`` / ``user`` / ``assistant`` with ``tool_calls`` / ``tool`` messages) into its API,
streams the answer over ``httpx`` and yields ``ProviderEvent``s:

    text_delta  {"text": str}
    tool_call   {"call_id": str, "name": str, "arguments": str}     # arguments as a JSON string
    usage       {"input_tokens": int, "output_tokens": int, "cache_read_tokens": int, "cache_write_tokens": int,
                 "reasoning_tokens": int}
    error       {"message": str, "retriable": bool, "status": int | None}
    finish      {"reason": "stop" | "tool_use" | "length" | "content_filter" | "error"}

``input_tokens`` is all the model was sent; of it, what the provider read from its cache and wrote to it (absent: an
API that does not say it). Of ``output_tokens``, what the model thought before it answered (absent: the same). A turn always ends with exactly one ``finish``; an upstream failure is an ``error``
followed by ``finish`` ``error``, never an exception, so the caller decides whether to try the fallback model
(``retriable``). No message ever carries the key (``redact``). Every client takes the TLS context of ``base.tls``
(``trusted_context``, caller ``assistant.provider``): a server whose trusted certificates cannot be loaded
(``SSL_CERT_FILE`` naming a file that is not there, or that holds none) fails there, before it connects, even to an
``http://`` address, as a final failure that names the setting and its file, in the message and in ``base.tls``'s log
line.
"""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any, Literal

import httpx

from base import tls

#: Whether a model thinks before it answers (``AIModel.Reasoning``).
Reasoning = Literal["default", "off", "on"]
#: How hard a model that reasons thinks, where its API takes it (OpenAI's Responses API): elsewhere it just reasons.
Effort = Literal["low", "medium", "high"]

#: Connect, write and pool limits short; a read may wait for the model to think (a stream's pause between events).
TIMEOUT = httpx.Timeout(connect=10.0, read=120.0, write=30.0, pool=10.0)
#: Listing a provider's models is a quick call.
LIST_TIMEOUT = httpx.Timeout(15.0)
# Upstream statuses a later attempt can clear: timeout, conflict, too early, rate limit; and every 5xx.
_RETRIABLE_CLIENT_STATUSES = frozenset({408, 409, 425, 429})


class ProviderError(Exception):
    """A provider's call that failed (listing its models)."""

    def __init__(self, message: str, *, retriable: bool = False, status: int | None = None):
        super().__init__(message)
        self.message = message
        self.retriable = retriable
        self.status = status


class ProviderUnavailable(ProviderError):
    """The provider cannot be called: no key, an unknown API."""


def is_retriable_status(status: int | None) -> bool:
    """Whether another attempt can succeed after an upstream answer with ``status`` (``None``: no answer at all)."""
    if status is None:
        return True
    return not 400 <= status < 500 or status in _RETRIABLE_CLIENT_STATUSES


def redact(message: str, api_key: str) -> str:
    """``message`` without the key, should a provider repeat it."""
    return message.replace(api_key, "…") if api_key else message


@dataclass(frozen=True)
class ProviderEvent:
    type: str
    payload: dict[str, Any]


@dataclass(frozen=True)
class ToolSpec:
    """A tool offered to the model; its JSON Schema in ``parameters``."""

    name: str
    description: str
    parameters: dict[str, Any]


@dataclass
class TurnRequest:
    """One turn, in the canonical Chat Completions shape."""

    model_id: str
    messages: list[dict[str, Any]]
    tools: list[ToolSpec] = field(default_factory=list)
    system: str = ""
    max_tokens: int = 4096
    temperature: float | None = None
    #: The name of one of ``tools`` the model has to call (how a caller gets an answer of a fixed shape).
    tool_choice: str | None = None
    #: Whether the model thinks before it answers: its provider's default (nothing is sent), off or on.
    reasoning: Reasoning = "default"
    #: How hard it thinks when it reasons, where its API takes it.
    effort: Effort = "medium"


@dataclass(frozen=True)
class DiscoveredModel:
    """A chat model a provider's API lists (``context_window`` 0 when the API does not say it)."""

    model_id: str
    display_name: str
    context_window: int = 0


class _StreamedEvent:
    """The server-sent event being read: its name and its lines of data."""

    def __init__(self) -> None:
        self.name: str | None = None
        self.data: list[str] = []

    def read(self, line: str) -> tuple[str | None, str] | None:
        """Take a whole line in; the event it ends, when it is the blank line after one with data."""
        if line == "":
            ended = self.ended()
            self.name, self.data = None, []
            return ended
        if line.startswith("event:"):
            self.name = line[len("event:") :].strip()
        elif line.startswith("data:"):
            self.data.append(line[len("data:") :].removeprefix(" "))
        return None

    def ended(self) -> tuple[str | None, str] | None:
        return (self.name, "\n".join(self.data)) if self.data else None


async def sse_events(response: httpx.Response) -> AsyncIterator[tuple[str | None, str]]:
    """``(event name, data)`` of each server-sent event of ``response``, however its bytes are split; a last line
    without its end only adds its data."""
    event = _StreamedEvent()
    rest = ""
    async for text in response.aiter_text():
        *lines, rest = (rest + text).split("\n")
        for line in lines:
            if (ended := event.read(line.rstrip("\r"))) is not None:
                yield ended
    last = rest.rstrip("\r")
    if last.startswith("data:"):
        event.read(last)
    if (ended := event.ended()) is not None:
        yield ended


def json_object(data: str) -> dict:
    """The data of a streamed event as an object; an empty one for what is not one."""
    try:
        parsed = json.loads(data)
    except ValueError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def error_event(message: str, *, retriable: bool, status: int | None = None) -> ProviderEvent:
    return ProviderEvent("error", {"message": message, "retriable": retriable, "status": status})


def finish_event(reason: str) -> ProviderEvent:
    return ProviderEvent("finish", {"reason": reason})


def closing_events(calls: list[dict[str, str]], usage: dict[str, int] | None, reason: str) -> list[ProviderEvent]:
    """The events after a stream: each tool the answer asked for, its usage if it said any, and its end, ``tool_use``
    for an answer that asked for tools and stopped as usual."""
    events = [ProviderEvent("tool_call", call) for call in calls]
    if usage:
        events.append(ProviderEvent("usage", usage))
    events.append(finish_event("tool_use" if calls and reason == "stop" else reason))
    return events


def upstream_message(body: bytes, status: int) -> str:
    """The provider's own words for a failed answer (``error.message`` in every API's envelope), else its status."""
    try:
        parsed = json.loads(body)
    except ValueError:
        parsed = None
    if isinstance(parsed, list) and parsed:
        parsed = parsed[0]
    if isinstance(parsed, dict):
        error = parsed.get("error")
        if isinstance(error, dict) and error.get("message"):
            return str(error["message"])
        if isinstance(error, str):
            return error
        if parsed.get("message"):
            return str(parsed["message"])
    return f"HTTP {status}"


class Provider(ABC):
    """The client of one provider's API, with its key and its address (``AIProvider.api_base``)."""

    kind: str = ""

    def __init__(self, *, api_key: str, base_url: str):
        if not api_key:
            raise ProviderUnavailable(f"{self.kind}: no key")
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")

    def __repr__(self) -> str:
        return f"<{type(self).__name__} {self.base_url}>"

    # --- What each API defines --------------------------------------------------------------------------

    @abstractmethod
    def chat_request(self, req: TurnRequest) -> tuple[str, dict[str, str], dict[str, Any]]:
        """``(url, headers, json body)`` of a streamed turn."""

    @abstractmethod
    def parse_stream(self, response: httpx.Response, req: TurnRequest) -> AsyncIterator[ProviderEvent]:
        """The events of a streamed answer that began well, ending with exactly one ``finish``."""

    @abstractmethod
    async def list_models(self) -> list[DiscoveredModel]:
        """The chat models the provider's API lists with this key; ``ProviderError`` if the call fails."""

    # --- Shared -----------------------------------------------------------------------------------------

    async def stream_turn(self, req: TurnRequest) -> AsyncIterator[ProviderEvent]:
        url, headers, body = self.chat_request(req)
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT, verify=tls.trusted_context("assistant.provider")) as client:
                async with client.stream("POST", url, headers=headers, json=body) as response:
                    if response.status_code >= 400:
                        raw = await response.aread()
                        status = response.status_code
                        message = redact(upstream_message(raw, status), self.api_key)
                        yield error_event(f"{self.kind}: {message}", retriable=is_retriable_status(status), status=status)
                        yield finish_event("error")
                        return
                    async for event in self.parse_stream(response, req):
                        yield event
        except tls.TrustStoreUnreadable as problem:  # the server's configuration: no attempt nor fallback clears it
            yield error_event(redact(f"{self.kind}: {problem.message}", self.api_key), retriable=False)
            yield finish_event("error")
        except httpx.TimeoutException:
            yield error_event(f"{self.kind}: the provider took too long to answer", retriable=True)
            yield finish_event("error")
        except httpx.HTTPError as problem:
            yield error_event(f"{self.kind}: the provider could not be reached ({type(problem).__name__})", retriable=True)
            yield finish_event("error")

    async def get_json(self, url: str, headers: dict[str, str]) -> Any:
        """A listing call's JSON; ``ProviderError`` with the provider's words if it fails."""
        try:
            async with httpx.AsyncClient(timeout=LIST_TIMEOUT, verify=tls.trusted_context("assistant.provider")) as client:
                response = await client.get(url, headers=headers)
        except tls.TrustStoreUnreadable as problem:
            raise ProviderError(redact(f"{self.kind}: {problem.message}", self.api_key), retriable=False) from None
        except httpx.TimeoutException:
            raise ProviderError(f"{self.kind}: the provider took too long to answer", retriable=True) from None
        except httpx.HTTPError as problem:
            raise ProviderError(
                f"{self.kind}: the provider could not be reached ({type(problem).__name__})", retriable=True
            ) from None
        if response.status_code >= 400:
            status = response.status_code
            message = redact(upstream_message(response.content, status), self.api_key)
            raise ProviderError(f"{self.kind}: {message}", retriable=is_retriable_status(status), status=status)
        try:
            return response.json()
        except ValueError:
            raise ProviderError(f"{self.kind}: the provider's answer is not readable", retriable=True) from None

    @staticmethod
    def normalize_tool_arguments(raw: str | dict | None) -> str:
        """Tool arguments as a JSON string (OpenAI streams a string; Anthropic and Gemini give an object)."""
        if raw is None or raw == "":
            return "{}"
        if isinstance(raw, str):
            try:
                json.loads(raw)
            except json.JSONDecodeError:
                return json.dumps({"_raw": raw})
            return raw
        return json.dumps(raw)

    @staticmethod
    def loaded_arguments(function: dict) -> Any:
        """The arguments of a tool call of the conversation, a JSON string, loaded; ``{}`` if they are not JSON."""
        try:
            return json.loads(function.get("arguments") or "{}")
        except (TypeError, ValueError):
            return {}

    @staticmethod
    def merge_consecutive_same_role(messages: list[dict]) -> list[dict]:
        """One message per turn of a role (Anthropic wants user and assistant to alternate)."""
        merged: list[dict] = []
        for message in messages:
            if merged and merged[-1].get("role") == message.get("role"):
                previous = merged[-1]
                before = (
                    previous["content"]
                    if isinstance(previous.get("content"), list)
                    else [{"type": "text", "text": str(previous.get("content", ""))}]
                )
                after = (
                    message["content"]
                    if isinstance(message.get("content"), list)
                    else [{"type": "text", "text": str(message.get("content", ""))}]
                )
                merged[-1] = {**previous, "content": before + after}
            else:
                merged.append(message)
        return merged

    @staticmethod
    def inline_data(part: dict) -> tuple[str, str] | None:
        """``(media type, base64)`` of the image (``image_url``) or the file (``file``) a part carries inside it as a
        data address, or ``None``."""
        if part.get("type") == "image_url":
            url = (part.get("image_url") or {}).get("url", "")
        elif part.get("type") == "file":
            url = (part.get("file") or {}).get("file_data", "")
        else:
            return None
        if not isinstance(url, str) or not url.startswith("data:") or "," not in url:
            return None
        return url.split(";")[0].split(":", 1)[1], url.split(",", 1)[1]

    @staticmethod
    def split_system_messages(messages: list[dict]) -> tuple[str, list[dict]]:
        """``(system text, the rest)``: Anthropic and Gemini take the instructions apart from the messages."""
        system: list[str] = []
        rest: list[dict] = []
        for message in messages:
            if message.get("role") == "system":
                content = message.get("content", "")
                if isinstance(content, str) and content.strip():
                    system.append(content)
            else:
                rest.append(message)
        return "\n\n".join(system), rest
