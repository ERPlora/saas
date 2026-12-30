"""The client of OpenAI's Chat Completions API, and the base of every API compatible with it
(DeepSeek, a proxy): ``POST {base}/chat/completions`` streamed, ``GET {base}/models`` to list.

An answer may ask for several tools, and gives at most ``max_tokens`` of output: the models released after September
2024 (``o1``, ``o3``, ``o4``, ``gpt-5``, ``gpt-6``…) take it as ``max_completion_tokens`` and refuse a ``temperature``.
``gpt-6`` also refuses function tools unless its reasoning is turned off.

Whether a model reasons (``TurnRequest.reasoning``) goes in the words of its family: OpenAI's ``gpt-5.1`` on and
``gpt-6`` take ``reasoning_effort`` (``none`` turns it off) and, with it on, answer through the Responses API
(``openai_responses``), the only one that takes their tools along with it; Qwen and DeepSeek at Alibaba's Model Studio
take ``enable_thinking``. Any other model is told nothing, and answers as it would by default.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

import httpx

from assistant.providers import openai_responses
from assistant.providers.base import (
    DiscoveredModel,
    Provider,
    ProviderEvent,
    TurnRequest,
    closing_events,
    error_event,
    finish_event,
    redact,
    sse_events,
)

#: Families of OpenAI's list that are not chat models.
NOT_CHAT = ("embedding", "whisper", "tts", "dall-e", "moderation", "davinci", "babbage", "realtime", "transcribe", "image", "audio", "sora", "search")
FINISH_REASONS = {"stop": "stop", "tool_calls": "tool_use", "function_call": "tool_use", "length": "length", "content_filter": "content_filter"}
NEWER_MODELS = ("o1", "o3", "o4", "gpt-5", "gpt-6")
TOOLS_WITHOUT_REASONING = ("gpt-6",)
#: OpenAI's families whose reasoning is turned off with ``reasoning_effort`` ``none`` (from ``gpt-5.1``).
REASONING_EFFORT = ("gpt-5.", "gpt-6")
#: The families Alibaba's Model Studio tells whether to think with its own ``enable_thinking``.
ENABLE_THINKING = ("qwen", "deepseek")


class Answer:
    """What a streamed answer said so far: the fragments of the tools it is asking for, its counts and why it stopped."""

    def __init__(self) -> None:
        self.fragments: dict[int, dict[str, str]] = {}
        self.usage: dict[str, int] = {}
        self.reason = "stop"

    def read(self, chunk: dict) -> list[str]:
        """Take ``chunk`` in; the pieces of text it adds to the answer."""
        if chunk.get("usage"):
            self.usage = counts(chunk["usage"])
        texts = []
        for choice in chunk.get("choices") or []:
            if choice.get("finish_reason"):
                self.reason = FINISH_REASONS.get(choice["finish_reason"], "stop")
            delta = choice.get("delta") or {}
            if delta.get("content"):
                texts.append(delta["content"])
            for piece in delta.get("tool_calls") or []:
                self.add(piece)
        return texts

    def add(self, piece: dict) -> None:
        """A streamed piece of a tool call, added to what came before of the call of its index."""
        fragment = self.fragments.setdefault(int(piece.get("index") or 0), {"id": "", "name": "", "arguments": ""})
        fragment["id"] += piece.get("id") or ""
        function = piece.get("function") or {}
        fragment["name"] += function.get("name") or ""
        fragment["arguments"] += function.get("arguments") or ""

    def calls(self) -> list[dict[str, str]]:
        """The tool calls, whole, in the order they were asked."""
        return [
            {"call_id": fragment["id"], "name": fragment["name"], "arguments": Provider.normalize_tool_arguments(fragment["arguments"])}
            for _, fragment in sorted(self.fragments.items())
        ]


def counts(usage: dict) -> dict[str, int]:
    """The ``usage`` event: all of the input and, of it, what the provider's cache read; the output and, of it, what the
    model thought; each part when the API says it."""
    counted = {"input_tokens": int(usage.get("prompt_tokens") or 0), "output_tokens": int(usage.get("completion_tokens") or 0)}
    said = {
        "cache_read_tokens": (usage.get("prompt_tokens_details") or {}).get("cached_tokens"),
        "reasoning_tokens": (usage.get("completion_tokens_details") or {}).get("reasoning_tokens"),
    }
    counted.update({name: int(value) for name, value in said.items() if value is not None})
    return counted


class OpenAIProvider(Provider):
    kind = "openai"

    def headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}

    @staticmethod
    def is_newer(model_id: str) -> bool:
        return model_id.lower().startswith(NEWER_MODELS)

    @staticmethod
    def through_responses(req: TurnRequest) -> bool:
        return req.reasoning == "on" and req.model_id.lower().startswith(REASONING_EFFORT)

    def reasoning_fields(self, req: TurnRequest) -> dict[str, Any]:
        """How the model's family is told whether to think; nothing for a family without a switch."""
        model = req.model_id.lower()
        if req.reasoning == "default":
            return {"reasoning_effort": "none"} if req.tools and model.startswith(TOOLS_WITHOUT_REASONING) else {}
        if req.reasoning == "off" and model.startswith(REASONING_EFFORT):
            return {"reasoning_effort": "none"}
        if model.startswith(ENABLE_THINKING):
            return {"enable_thinking": req.reasoning == "on"}
        return {}

    def chat_request(self, req: TurnRequest) -> tuple[str, dict[str, str], dict[str, Any]]:
        if self.through_responses(req):
            return f"{self.base_url}/responses", self.headers(), openai_responses.body(req)
        messages: list[dict] = []
        if req.system:
            messages.append({"role": "system", "content": req.system})
        messages.extend(req.messages)
        body: dict[str, Any] = {
            "model": req.model_id,
            "messages": messages,
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        if self.is_newer(req.model_id):
            body["max_completion_tokens"] = req.max_tokens
        else:
            body["max_tokens"] = req.max_tokens
            if req.temperature is not None:
                body["temperature"] = req.temperature
        if req.tools:
            body["tools"] = [
                {"type": "function", "function": {"name": t.name, "description": t.description, "parameters": t.parameters}}
                for t in req.tools
            ]
        body.update(self.reasoning_fields(req))
        if req.tool_choice:
            body["tool_choice"] = {"type": "function", "function": {"name": req.tool_choice}}
        return f"{self.base_url}/chat/completions", self.headers(), body

    async def parse_stream(self, response: httpx.Response, req: TurnRequest) -> AsyncIterator[ProviderEvent]:
        if self.through_responses(req):
            async for event in openai_responses.events(response, self.kind, self.api_key):
                yield event
            return
        answer = Answer()
        async for _, data in sse_events(response):
            if data.strip() == "[DONE]":
                break
            try:
                chunk = json.loads(data)
            except ValueError:
                continue
            if isinstance(chunk.get("error"), dict):
                message = redact(str(chunk["error"].get("message") or "error"), self.api_key)
                yield error_event(f"{self.kind}: {message}", retriable=True)
                yield finish_event("error")
                return
            for text in answer.read(chunk):
                yield ProviderEvent("text_delta", {"text": text})
        for event in closing_events(answer.calls(), answer.usage, answer.reason):
            yield event

    def is_chat_model(self, model_id: str) -> bool:
        lowered = model_id.lower()
        return not any(family in lowered for family in NOT_CHAT)

    async def list_models(self) -> list[DiscoveredModel]:
        listed = await self.get_json(f"{self.base_url}/models", self.headers())
        ids = sorted({str(item.get("id")) for item in (listed or {}).get("data") or [] if item.get("id")})
        return [DiscoveredModel(model_id=model_id, display_name=model_id) for model_id in ids if self.is_chat_model(model_id)]
