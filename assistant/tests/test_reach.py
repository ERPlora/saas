"""Where each candidate of the agent exam answers from: OpenAI's models straight with the gateway's client, the others
through OpenRouter with the gateway's client of their API, changing only the address, the key's header, the model's
name and how Chat Completions switches reasoning; and the prices of each, from OpenRouter's list."""

from decimal import Decimal

import pytest

from assistant.agent_exam import reach
from assistant.agent_exam.reach import CANDIDATES, Candidate, Prices, client, prices
from assistant.providers.anthropic import AnthropicProvider
from assistant.providers.base import TurnRequest
from assistant.providers.openai import OpenAIProvider

KEYS = {"OPENAI_API_KEY": "sk-openai", "OPENROUTER_API_KEY": "sk-or"}


def candidate(model_id: str) -> Candidate:
    return next(item for item in CANDIDATES if item.model_id == model_id)


def request(model_id: str, reasoning: str) -> TurnRequest:
    return TurnRequest(model_id=model_id, messages=[{"role": "user", "content": "hola"}], reasoning=reasoning)


def test_the_candidates_are_the_small_and_the_medium_model_of_each_family():
    families = {}
    for item in CANDIDATES:
        families.setdefault(item.family, []).append(item.tier)
    assert families == {"OpenAI": ["small", "medium"], "Anthropic": ["small", "medium"], "Qwen": ["small", "medium"], "DeepSeek": ["small", "medium"]}
    assert reach.LEVELS == ("off", "on")


def test_an_openai_model_is_reached_straight_with_the_gateways_client_and_key():
    provider = client(candidate("gpt-6-luna"), KEYS)
    assert isinstance(provider, OpenAIProvider)
    assert (provider.api_key, provider.base_url) == ("sk-openai", "https://api.openai.com/v1")
    assert provider.chat_request(request("gpt-6-luna", "off"))[2]["reasoning_effort"] == "none"
    url, _, body = provider.chat_request(request("gpt-6-luna", "on"))
    assert url == "https://api.openai.com/v1/responses" and body["reasoning"]["effort"] == "medium"


def test_only_openais_models_have_the_high_level_their_responses_api_takes_as_a_high_effort():
    assert candidate("gpt-6-luna").levels == ("off", "on", "high")
    assert candidate("claude-haiku-5-5").levels == ("off", "on")
    provider = client(candidate("gpt-6-luna"), KEYS)
    url, _, body = provider.chat_request(request("gpt-6-luna", "high"))
    assert url == "https://api.openai.com/v1/responses"
    assert body["reasoning"]["effort"] == "high" and body["model"] == "gpt-6-luna"


def test_a_haiku_or_sonnet_model_goes_through_openrouter_in_its_providers_own_api_with_its_thinking_switch():
    provider = client(candidate("claude-haiku-5-5"), KEYS)
    assert isinstance(provider, AnthropicProvider)
    url, headers, body = provider.chat_request(request("claude-haiku-5-5", "off"))
    assert url == "https://openrouter.ai/api/v1/messages"
    assert headers["authorization"] == "Bearer sk-or" and "x-api-key" not in headers
    assert body["model"] == "anthropic/claude-haiku-5.5"
    assert body["thinking"] == {"type": "disabled"}
    assert provider.chat_request(request("claude-haiku-5-5", "on"))[2]["thinking"] == {"type": "adaptive"}


@pytest.mark.parametrize(("reasoning", "switch"), [("off", {"enabled": False}), ("on", {"enabled": True})])
def test_a_qwen_or_deepseek_model_goes_through_openrouter_with_its_reasoning_in_openrouters_words(reasoning, switch):
    for model_id, listed in (("qwen3.8-flash", "qwen/qwen3.8-flash"), ("deepseek-v4-pro", "deepseek/deepseek-v4-pro")):
        provider = client(candidate(model_id), KEYS)
        assert isinstance(provider, OpenAIProvider)
        url, headers, body = provider.chat_request(request(model_id, reasoning))
        assert url == "https://openrouter.ai/api/v1/chat/completions"
        assert headers["Authorization"] == "Bearer sk-or"
        assert body["model"] == listed
        assert body["reasoning"] == switch and "enable_thinking" not in body


def test_a_missing_key_says_which_variable_it_is():
    with pytest.raises(reach.MissingKey, match="OPENROUTER_API_KEY"):
        client(candidate("qwen3.7-plus"), {"OPENAI_API_KEY": "sk-openai"})


def test_the_prices_come_from_openrouters_list_in_usd_per_million_tokens():
    listing = {
        "data": [
            {"id": "openai/gpt-6-luna", "pricing": {"prompt": "0.0000001", "completion": "0.0000005", "input_cache_read": "0.00000001"}},
            {"id": "anthropic/claude-haiku-5.5", "pricing": {"prompt": "0.0000001", "completion": "0.0000005", "input_cache_read": "0.00000001", "input_cache_write": "0.000000125"}},
            {"id": "other/model", "pricing": {"prompt": "1", "completion": "1"}},
        ]
    }
    found = prices(listing, [candidate("gpt-6-luna"), candidate("claude-haiku-5-5")])
    assert found == {
        "gpt-6-luna": Prices(Decimal("0.1"), Decimal("0.5"), Decimal("0.01"), None),
        "claude-haiku-5-5": Prices(Decimal("0.1"), Decimal("0.5"), Decimal("0.01"), Decimal("0.125")),
    }


def test_a_candidate_missing_from_the_list_is_named():
    with pytest.raises(reach.MissingPrice, match="openai/gpt-6-luna"):
        prices({"data": []}, [candidate("gpt-6-luna")])
