"""The models the agent exam asks, where each answers from and what it costs.

The candidates are the small and the medium model of each family the gateway serves: OpenAI's, Anthropic's, and Qwen
and DeepSeek, which the gateway reaches at Alibaba's Model Studio. Each is asked with the gateway's own client of its
API, at each reasoning level the gateway can set (``off`` and ``on``) and, for OpenAI's, at ``high``: the effort its
Responses API takes above the gateway's middle one, which is what a deeper level of reasoning can ask of the same
model. OpenAI's go straight to OpenAI with
``OPENAI_API_KEY``; the others go through OpenRouter with ``OPENROUTER_API_KEY``, which speaks Anthropic's Messages API
and OpenAI's Chat Completions: only the address, the key's header, the model's name in OpenRouter and, in Chat
Completions, how reasoning is switched (OpenRouter's ``reasoning.enabled`` where Alibaba takes ``enable_thinking``)
change. The prices are OpenRouter's list, the providers' own.
"""

from collections.abc import AsyncIterator, Iterable, Mapping
from dataclasses import dataclass, replace
from decimal import Decimal
from typing import Any

from assistant.models import DEFAULT_BASE_URLS
from assistant.providers.anthropic import AnthropicProvider
from assistant.providers.base import Provider, ProviderEvent, TurnRequest
from assistant.providers.openai import OpenAIProvider

LEVELS = ("off", "on")
#: The level above ``on`` that OpenAI's models take, and the effort it asks for.
HIGH = "high"
OPENAI_LEVELS = (*LEVELS, HIGH)
OPENROUTER = "https://openrouter.ai/api"
OPENROUTER_KEY = "OPENROUTER_API_KEY"
#: OpenRouter's list of models and their prices: public, without a key.
LISTING = f"{OPENROUTER}/v1/models"


@dataclass(frozen=True)
class Candidate:
    family: str
    tier: str
    #: The gateway's API for it.
    kind: str
    #: Its name in the gateway.
    model_id: str
    #: Its name in OpenRouter's list (its route there and its prices).
    listed_as: str
    via: str
    levels: tuple[str, ...] = LEVELS


CANDIDATES = (
    Candidate("OpenAI", "small", "openai", "gpt-6-luna", "openai/gpt-6-luna", "direct", OPENAI_LEVELS),
    Candidate("OpenAI", "medium", "openai", "gpt-6.1-terra", "openai/gpt-6.1-terra", "direct", OPENAI_LEVELS),
    Candidate("Anthropic", "small", "anthropic", "claude-haiku-5-5", "anthropic/claude-haiku-5.5", "openrouter"),
    Candidate("Anthropic", "medium", "anthropic", "claude-sonnet-5-5", "anthropic/claude-sonnet-5.5", "openrouter"),
    Candidate("Qwen", "small", "openai", "qwen3.8-flash", "qwen/qwen3.8-flash", "openrouter"),
    Candidate("Qwen", "medium", "openai", "qwen3.7-plus", "qwen/qwen3.7-plus", "openrouter"),
    Candidate("DeepSeek", "small", "openai", "deepseek-v4.1-flash", "deepseek/deepseek-v4.1-flash", "openrouter"),
    Candidate("DeepSeek", "medium", "openai", "deepseek-v4-pro", "deepseek/deepseek-v4-pro", "openrouter"),
)


class MissingKey(Exception):
    """The variable of the environment that holds a key the exam needs is empty."""


class MissingPrice(Exception):
    """A candidate is not in OpenRouter's list."""


@dataclass(frozen=True)
class Prices:
    """USD per million tokens, read by ``usage_cost.cost`` (a cache price ``None``: the input price)."""

    price_input_per_1m: Decimal
    price_output_per_1m: Decimal
    price_cache_read_per_1m: Decimal | None = None
    price_cache_write_per_1m: Decimal | None = None


class OpenAIEffort(OpenAIProvider):
    """OpenAI's client of the gateway, which also takes the ``high`` level: the turn of ``on``, through the Responses
    API, asking for a high effort."""

    @staticmethod
    def as_on(req: TurnRequest) -> TurnRequest:
        return replace(req, reasoning="on") if req.reasoning == HIGH else req

    def chat_request(self, req: TurnRequest) -> tuple[str, dict[str, str], dict[str, Any]]:
        url, headers, body = super().chat_request(self.as_on(req))
        if req.reasoning == HIGH:
            body = {**body, "reasoning": {"effort": HIGH}}
        return url, headers, body

    def parse_stream(self, response, req: TurnRequest) -> AsyncIterator[ProviderEvent]:
        return super().parse_stream(response, self.as_on(req))


class OpenRouterMessages(AnthropicProvider):
    """Anthropic's Messages API at OpenRouter, which takes its key as a bearer token."""

    def __init__(self, *, api_key: str, listed_as: str):
        super().__init__(api_key=api_key, base_url=OPENROUTER)
        self.listed_as = listed_as

    def headers(self) -> dict[str, str]:
        return {**{k: v for k, v in super().headers().items() if k != "x-api-key"}, "authorization": f"Bearer {self.api_key}"}

    def chat_request(self, req: TurnRequest) -> tuple[str, dict[str, str], dict[str, Any]]:
        url, headers, body = super().chat_request(req)
        return url, headers, {**body, "model": self.listed_as}


class OpenRouterChat(OpenAIProvider):
    """Chat Completions at OpenRouter: Alibaba's ``enable_thinking`` becomes OpenRouter's ``reasoning.enabled``."""

    def __init__(self, *, api_key: str, listed_as: str):
        super().__init__(api_key=api_key, base_url=f"{OPENROUTER}/v1")
        self.listed_as = listed_as

    def chat_request(self, req: TurnRequest) -> tuple[str, dict[str, str], dict[str, Any]]:
        url, headers, body = super().chat_request(req)
        body = {**body, "model": self.listed_as}
        if "enable_thinking" in body:
            body["reasoning"] = {"enabled": body.pop("enable_thinking")}
        return url, headers, body


def client(candidate: Candidate, keys: Mapping[str, str]) -> Provider:
    """The client that asks ``candidate``, with its key from ``keys`` (the environment)."""
    variable = "OPENAI_API_KEY" if candidate.via == "direct" else OPENROUTER_KEY
    key = (keys.get(variable) or "").strip()
    if not key:
        raise MissingKey(f"{variable} is empty: the exam cannot ask {candidate.model_id}")
    if candidate.via == "direct":
        return OpenAIEffort(api_key=key, base_url=DEFAULT_BASE_URLS[candidate.kind])
    if candidate.kind == "anthropic":
        return OpenRouterMessages(api_key=key, listed_as=candidate.listed_as)
    return OpenRouterChat(api_key=key, listed_as=candidate.listed_as)


def prices(listing: dict, candidates: Iterable[Candidate]) -> dict[str, Prices]:
    """The prices of each candidate, by its name in the gateway, from OpenRouter's list (USD per token)."""
    listed = {item.get("id"): item.get("pricing") or {} for item in listing.get("data") or []}
    found = {}
    for candidate in candidates:
        pricing = listed.get(candidate.listed_as)
        if pricing is None:
            raise MissingPrice(f"{candidate.listed_as} is not in OpenRouter's list")
        found[candidate.model_id] = Prices(per_million(pricing["prompt"]), per_million(pricing["completion"]), per_million(pricing.get("input_cache_read")), per_million(pricing.get("input_cache_write")))
    return found


def per_million(per_token: str | None) -> Decimal | None:
    return None if per_token in (None, "") else (Decimal(str(per_token)) * 1_000_000).normalize()
