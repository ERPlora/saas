"""The client of Anthropic's Messages API: ``POST {base}/v1/messages`` streamed, ``GET
{base}/v1/models`` page by page to list.

The instructions go apart (``system``), tool results are ``tool_result`` blocks of a user turn, the assistant's tool
calls ``tool_use`` blocks, images ``image`` blocks and PDFs ``document`` blocks; user and assistant alternate
(consecutive turns of one role are merged). An answer may ask for several tools, whose results go back together.

Each call asks Anthropic to cache what it sent, in the order Anthropic reads it: the tools up to the last one, the
instructions, and the conversation up to its last message. The next call of the same request sends the same start
and Anthropic reads it from its cache instead of processing it again; one that changes the instructions still reads
the tools. Its usage says the whole input, of which what the cache read and wrote, and the output, of which what the
model thought.

Whether the model thinks (``TurnRequest.reasoning``) goes as ``thinking``: ``adaptive`` on, ``disabled`` off. Some
models cannot be told one of them, and are told nothing: the ones that always think cannot be turned off, those from
before adaptive thinking cannot be turned on that way, and Claude Sonnet 5.5 is turned off with ``between_tools``.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any
from urllib.parse import quote

import httpx

from assistant.providers.base import (
    DiscoveredModel,
    Provider,
    ProviderEvent,
    TurnRequest,
    closing_events,
    error_event,
    finish_event,
    is_retriable_status,
    json_object,
    redact,
    sse_events,
)

API_VERSION = "2023-06-01"
FINISH_REASONS = {"end_turn": "stop", "stop_sequence": "stop", "tool_use": "tool_use", "max_tokens": "length", "refusal": "content_filter", "pause_turn": "stop"}
#: Anthropic's error types and the status they stand for, to tell whether another attempt can clear them.
ERROR_STATUS = {"overloaded_error": 529, "api_error": 500, "rate_limit_error": 429, "timeout_error": 504, "invalid_request_error": 400, "authentication_error": 401, "permission_error": 403, "not_found_error": 404}


#: Where a call asks Anthropic to cache what it sent: five minutes from its last read, as every call of a request reads.
CACHED = {"type": "ephemeral"}
#: The counts of Anthropic's usage: the input after its last cache point, what its cache read and wrote, the output.
COUNTS = ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens")
#: Models that always think: their thinking cannot be turned off.
ALWAYS_THINKING = ("claude-opus-5-5", "claude-fable", "claude-mythos")
#: Models whose thinking is turned off with ``between_tools``: no thinking before answering, only notes between tools.
OFF_BETWEEN_TOOLS = ("claude-sonnet-5-5",)
#: Models from before adaptive thinking (Claude 4.5 and older), which think only within a budget of tokens.
BEFORE_ADAPTIVE = ("claude-3", "claude-haiku-4", "claude-sonnet-4-5", "claude-sonnet-4-2", "claude-opus-4-5", "claude-opus-4-1", "claude-opus-4-2")


def thinking(model_id: str, reasoning: str) -> dict[str, str] | None:
    """How the model is told whether to think; ``None`` when it cannot be told, and it thinks as it would by default."""
    model = model_id.lower()
    if reasoning == "on" and not model.startswith(BEFORE_ADAPTIVE):
        return {"type": "adaptive"}
    if reasoning == "off" and not model.startswith(ALWAYS_THINKING):
        return {"type": "between_tools" if model.startswith(OFF_BETWEEN_TOOLS) else "disabled"}
    return None


def arguments_of(tool: dict[str, str]) -> str:
    return Provider.normalize_tool_arguments(tool["arguments"])


class Answer:
    """What a streamed answer said so far: the tools it is writing, its counts and why it stopped."""

    def __init__(self) -> None:
        self.tools: dict[int, dict[str, str]] = {}
        self.counts: dict[str, int] = {}
        self.counted = False
        self.reason = "stop"

    def read(self, event: dict) -> str:
        """Take ``event`` in; the text it adds to the answer (``""`` for none)."""
        kind = event.get("type")
        if kind == "message_start":
            self.counted = True
            self.count((event.get("message") or {}).get("usage") or {})
        elif kind == "content_block_start":
            self.start(event)
        elif kind == "content_block_delta":
            return self.write(event)
        elif kind == "message_delta":
            stop = (event.get("delta") or {}).get("stop_reason")
            self.reason = FINISH_REASONS.get(stop, "stop") if stop else self.reason
            self.count(event.get("usage") or {})
        return ""

    def count(self, usage: dict) -> None:
        """Anthropic's counts add up as the answer goes: a later one replaces the earlier."""
        for name in COUNTS:
            if name in usage:
                self.counts[name] = int(usage[name] or 0)
                self.counted = True
        details = usage.get("output_tokens_details") or {}
        if "thinking_tokens" in details:
            self.counts["thinking_tokens"] = int(details["thinking_tokens"] or 0)

    def start(self, event: dict) -> None:
        block = event.get("content_block") or {}
        if block.get("type") == "tool_use":
            tool = {"id": block.get("id", ""), "name": block.get("name", ""), "arguments": ""}
            self.tools[int(event.get("index") or 0)] = tool

    def write(self, event: dict) -> str:
        delta = event.get("delta") or {}
        if delta.get("type") == "text_delta":
            return delta.get("text") or ""
        tool = self.tools.get(int(event.get("index") or 0))
        if delta.get("type") == "input_json_delta" and tool is not None:
            tool["arguments"] += delta.get("partial_json") or ""
        return ""

    def usage(self) -> dict[str, int]:
        """The ``usage`` event: all of the input (Anthropic counts what its cache read and wrote apart from the rest),
        of which what the cache read and wrote, and the output, of which what the model thought when it says it."""
        read = self.counts.get("cache_read_input_tokens", 0)
        written = self.counts.get("cache_creation_input_tokens", 0)
        usage = {
            "input_tokens": self.counts.get("input_tokens", 0) + read + written,
            "output_tokens": self.counts.get("output_tokens", 0),
            "cache_read_tokens": read,
            "cache_write_tokens": written,
        }
        if "thinking_tokens" in self.counts:
            usage["reasoning_tokens"] = self.counts["thinking_tokens"]
        return usage

    def closing(self) -> list[ProviderEvent]:
        """The events after the stream: each tool asked for, whole, its usage if it said any, and its end."""
        calls = [
            {"call_id": tool["id"], "name": tool["name"], "arguments": arguments_of(tool)}
            for _, tool in sorted(self.tools.items())
        ]
        return closing_events(calls, self.usage() if self.counted else None, self.reason)


class AnthropicProvider(Provider):
    kind = "anthropic"

    def headers(self) -> dict[str, str]:
        return {"x-api-key": self.api_key, "anthropic-version": API_VERSION, "content-type": "application/json"}

    def user_block(self, part: dict) -> dict | None:
        """A part of a person's message as Anthropic's block: its text, an image or a PDF; ``None`` for any other."""
        if part.get("type") == "text":
            return {"type": "text", "text": part.get("text", "")}
        inline = self.inline_data(part)
        if inline is None:
            return None
        media_type, data = inline
        kind = "document" if part.get("type") == "file" else "image"
        return {"type": kind, "source": {"type": "base64", "media_type": media_type, "data": data}}

    def to_messages(self, messages: list[dict]) -> tuple[str, list[dict]]:
        system, rest = self.split_system_messages(messages)
        translated: list[dict] = []
        for message in rest:
            role = message.get("role")
            if role == "user":
                translated.append(self.user_message(message.get("content", "")))
            elif role == "assistant":
                translated.append(self.assistant_message(message))
            elif role == "tool":
                translated.append(self.tool_message(message))
        return system, self.merge_consecutive_same_role(translated)

    def user_message(self, content: str | list) -> dict:
        """A person's message, its parts as Anthropic's blocks; as it came if none of them is one."""
        if not isinstance(content, list):
            return {"role": "user", "content": content}
        blocks = [block for block in map(self.user_block, content) if block is not None]
        return {"role": "user", "content": blocks or content}

    def assistant_message(self, message: dict) -> dict:
        """What the assistant said and the tools it called, as ``text`` and ``tool_use`` blocks."""
        content = message.get("content", "")
        blocks: list[dict] = [{"type": "text", "text": content}] if content else []
        for call in message.get("tool_calls") or []:
            function = call.get("function") or {}
            arguments = self.loaded_arguments(function)
            blocks.append({"type": "tool_use", "id": call.get("id", ""), "name": function.get("name", ""), "input": arguments})
        return {"role": "assistant", "content": blocks or content}

    @staticmethod
    def tool_message(message: dict) -> dict:
        result = {"type": "tool_result", "tool_use_id": message.get("tool_call_id", ""), "content": message.get("content", "")}
        return {"role": "user", "content": [result]}

    def chat_request(self, req: TurnRequest) -> tuple[str, dict[str, str], dict[str, Any]]:
        system, messages = self.to_messages(req.messages)
        if req.system:
            system = f"{system}\n\n{req.system}" if system else req.system
        body: dict[str, Any] = {
            "model": req.model_id,
            "max_tokens": req.max_tokens,
            "messages": messages,
            "stream": True,
            "cache_control": CACHED,
        }
        if system:
            body["system"] = [{"type": "text", "text": system, "cache_control": CACHED}]
        if req.temperature is not None:
            body["temperature"] = req.temperature
        if req.tools:
            tools = [{"name": t.name, "description": t.description, "input_schema": t.parameters} for t in req.tools]
            tools[-1]["cache_control"] = CACHED
            body["tools"] = tools
        if req.tool_choice:
            body["tool_choice"] = {"type": "tool", "name": req.tool_choice}
        thought = thinking(req.model_id, req.reasoning)
        if thought:
            body["thinking"] = thought
        return f"{self.base_url}/v1/messages", self.headers(), body

    async def parse_stream(self, response: httpx.Response, req: TurnRequest) -> AsyncIterator[ProviderEvent]:
        answer = Answer()
        async for _, data in sse_events(response):
            event = json_object(data)
            if event.get("type") == "error":
                yield self.stream_error(event.get("error") or {})
                yield finish_event("error")
                return
            text = answer.read(event)
            if text:
                yield ProviderEvent("text_delta", {"text": text})
        for event in answer.closing():
            yield event

    def stream_error(self, error: dict) -> ProviderEvent:
        """The ``error`` event of a failure the stream announced, retriable as its type says."""
        status = ERROR_STATUS.get(error.get("type"))
        message = redact(str(error.get("message") or "error"), self.api_key)
        return error_event(f"{self.kind}: {message}", retriable=is_retriable_status(status))

    async def list_models(self) -> list[DiscoveredModel]:
        found: dict[str, DiscoveredModel] = {}
        after = ""
        for _ in range(50):
            url = f"{self.base_url}/v1/models?limit=1000" + (f"&after_id={quote(after)}" if after else "")
            page = await self.get_json(url, self.headers()) or {}
            for item in page.get("data") or []:
                if item.get("id"):
                    found[item["id"]] = DiscoveredModel(model_id=item["id"], display_name=item.get("display_name") or item["id"])
            if not page.get("has_more") or not page.get("last_id"):
                break
            after = page["last_id"]
        return sorted(found.values(), key=lambda model: model.model_id)
