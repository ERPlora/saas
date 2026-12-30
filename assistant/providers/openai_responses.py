"""OpenAI's Responses API (``POST {base}/responses``, streamed): the way OpenAI's models that reason call tools, as
Chat Completions refuses their tools unless their reasoning is off.

The same conversation goes in, the Chat Completions shape, its messages turned into the API's items (a tool call and
its result are items of their own), and the same events come out. Nothing is kept at OpenAI (``store``). What the model
thought is not sent back in the next round: it answers without it.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

import httpx

from assistant.providers.base import (
    Provider,
    ProviderEvent,
    TurnRequest,
    closing_events,
    error_event,
    finish_event,
    json_object,
    redact,
    sse_events,
)

#: The effort a model whose reasoning is on is asked for: OpenAI's middle one.
EFFORT = "medium"
#: Why an answer was left unfinished, named as for every provider.
UNFINISHED = {"max_output_tokens": "length", "content_filter": "content_filter"}


def user_part(part: dict) -> dict:
    """A part of a person's message in the API's words: its text, an image or a file; as it came for any other."""
    kind = part.get("type")
    if kind == "text":
        return {"type": "input_text", "text": part.get("text", "")}
    if kind == "image_url":
        return {"type": "input_image", "image_url": (part.get("image_url") or {}).get("url", "")}
    if kind == "file":
        attached = part.get("file") or {}
        return {"type": "input_file", "filename": attached.get("filename", ""), "file_data": attached.get("file_data", "")}
    return part


def items(message: dict) -> list[dict]:
    """A message of the conversation as the API's items: what it says, then each tool it called; a tool's result."""
    if message.get("role") == "tool":
        return [{"type": "function_call_output", "call_id": message.get("tool_call_id", ""), "output": message.get("content", "")}]
    content = message.get("content") or ""
    if isinstance(content, list):
        content = [user_part(part) for part in content]
    said = [{"role": message.get("role"), "content": content}] if content else []
    return said + [function_call(call) for call in message.get("tool_calls") or []]


def function_call(call: dict) -> dict:
    """A tool the model called, from Chat Completions' shape to the API's item."""
    function = call.get("function") or {}
    return {"type": "function_call", "call_id": call.get("id", ""), "name": function.get("name", ""), "arguments": function.get("arguments") or "{}"}


def body(req: TurnRequest) -> dict[str, Any]:
    """The request of a streamed turn whose model reasons."""
    conversation = ([{"role": "system", "content": req.system}] if req.system else []) + req.messages
    sent: dict[str, Any] = {
        "model": req.model_id,
        "input": [item for message in conversation for item in items(message)],
        "reasoning": {"effort": EFFORT},
        "max_output_tokens": req.max_tokens,
        "stream": True,
        "store": False,
    }
    if req.tools:
        sent["tools"] = [{"type": "function", "name": t.name, "description": t.description, "parameters": t.parameters} for t in req.tools]
    if req.tool_choice:
        sent["tool_choice"] = {"type": "function", "name": req.tool_choice}
    return sent


def ending(response: dict) -> tuple[list[dict[str, str]], dict[str, int] | None, str]:
    """The tool calls of a finished answer, whole and in order, its counts and why it stopped."""
    calls = [
        {"call_id": item.get("call_id", ""), "name": item.get("name", ""), "arguments": Provider.normalize_tool_arguments(item.get("arguments"))}
        for item in response.get("output") or []
        if item.get("type") == "function_call"
    ]
    why = (response.get("incomplete_details") or {}).get("reason") or ""
    reason = UNFINISHED.get(why, "stop") if response.get("status") == "incomplete" else "stop"
    return calls, counts(response["usage"]) if response.get("usage") else None, reason


def counts(usage: dict) -> dict[str, int]:
    """The ``usage`` event: all of the input and, of it, what the provider's cache read when it says it; the output and,
    of it, what the model thought."""
    reasoning = (usage.get("output_tokens_details") or {}).get("reasoning_tokens") or 0
    counted = {"input_tokens": int(usage.get("input_tokens") or 0), "output_tokens": int(usage.get("output_tokens") or 0), "reasoning_tokens": int(reasoning)}
    cached = (usage.get("input_tokens_details") or {}).get("cached_tokens")
    if cached is not None:
        counted["cache_read_tokens"] = int(cached)
    return counted


async def events(response: httpx.Response, kind: str, api_key: str) -> AsyncIterator[ProviderEvent]:
    """The events of a streamed answer: its text as it comes, then what the finished answer says."""
    finished: dict = {}
    async for _, data in sse_events(response):
        event = json_object(data)
        name = event.get("type")
        if name == "response.output_text.delta" and event.get("delta"):
            yield ProviderEvent("text_delta", {"text": event["delta"]})
        elif name in ("response.completed", "response.incomplete"):
            finished = event.get("response") or {}
        elif name in ("response.failed", "error"):
            failure = (event.get("response") or {}).get("error") or event
            yield error_event(f"{kind}: {redact(str(failure.get('message') or 'error'), api_key)}", retriable=True)
            yield finish_event("error")
            return
    for closing in closing_events(*ending(finished)):
        yield closing
