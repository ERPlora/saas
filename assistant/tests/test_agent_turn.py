"""What the agent's turn asks its model (``assistant.agent_turn``): the agent always reasons, whatever the admin says of
the model for the assistant, and its level says how hard: Normal is the middle effort, Deep the high one, which only
OpenAI's Responses API takes; any other provider reasons as it does for Normal. A deep reply counts two."""

from decimal import Decimal

import pytest
from pydantic import SecretStr

from assistant import agent_turn
from assistant.schemas import RouteCandidate


def candidate(kind: str, model_id: str, reasoning: str = "default") -> RouteCandidate:
    return RouteCandidate(
        model="018f0000-0000-7000-8000-000000000001",
        model_id=model_id,
        display_name=model_id,
        provider=kind,
        kind=kind,
        base_url="http://127.0.0.1:9",
        api_key=SecretStr("sk-test"),
        price_input_per_1m=Decimal("1"),
        price_output_per_1m=Decimal("4"),
        supports_tools=True,
        supports_vision=False,
        supports_tool_choice=True,
        reasoning=reasoning,
    )


@pytest.mark.parametrize("off", ["default", "off"])
@pytest.mark.parametrize(("level", "effort"), [("normal", "medium"), ("deep", "high")])
def test_the_agent_always_reasons_at_the_effort_of_its_level(off, level, effort):
    asked = agent_turn.request(candidate("openai", "gpt-6-luna", reasoning=off), [{"role": "user", "content": "Hola"}], [], level)

    assert (asked.reasoning, asked.effort) == ("on", effort)
    assert asked.tool_choice is None


@pytest.mark.parametrize(("level", "counted"), [("normal", 1), ("deep", 2)])
def test_a_deep_reply_counts_two(level, counted):
    assert agent_turn.REPLIES[level] == counted
