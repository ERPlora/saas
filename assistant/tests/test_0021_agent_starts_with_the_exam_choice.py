"""``0021_agent_starts_with_the_exam_choice``: the agent's policy starts with what the exam of models chose, GPT-6 Luna
answering with Claude Haiku 5.5 as its fallback, when the gateway keeps them (available, of an enabled provider).

It runs once, at the deploy; the staff change it afterwards in the admin («Model of the agent»), and a choice made there
before is kept. It creates no model: one the gateway does not keep has no prices, and a turn's cost would be lost. Without
GPT-6 Luna, Haiku 5.5, which got every case of the exam right too, answers alone; without either, nothing is written
and the staff choose in the admin. The assistant's policy never changes.
"""

import pytest

from assistant.tests.conftest import migrate

pytestmark = pytest.mark.django_db

BEFORE = [("assistant", "0020_agent_policy_and_usage")]
AFTER = [("assistant", "0021_agent_starts_with_the_exam_choice")]


@pytest.fixture
def before():
    return migrate(BEFORE)


def kept(apps, kind: str, model_id: str, **fields):
    Provider = apps.get_model("assistant", "AIProvider")
    provider = Provider.objects.filter(kind=kind).first() or Provider.objects.create(slug=kind, name=kind, kind=kind)
    return apps.get_model("assistant", "AIModel").objects.create(provider=provider, model_id=model_id, display_name=model_id, **fields)


def agent_of(apps):
    return apps.get_model("assistant", "AIRoutingPolicy").objects.get(slot="agent")


def test_luna_answers_the_agent_with_haiku_as_its_fallback(before):
    luna = kept(before, "openai", "gpt-6-luna")
    haiku = kept(before, "anthropic", "claude-haiku-5-5")
    before.get_model("assistant", "AIRoutingPolicy").objects.create(slot="default", active_model=haiku)

    after = migrate(AFTER)

    agent = agent_of(after)
    assert (agent.active_model_id, agent.fallback_model_id) == (luna.pk, haiku.pk)
    assert (agent.normal_effort, agent.deep_effort) == ("medium", "high")
    assistant = after.get_model("assistant", "AIRoutingPolicy").objects.get(slot="default")
    assert (assistant.active_model_id, assistant.fallback_model_id) == (haiku.pk, None)


def test_without_luna_haiku_answers_alone(before):
    haiku = kept(before, "anthropic", "claude-haiku-5-5")
    kept(before, "openai", "gpt-6-luna", is_available=False)

    agent = agent_of(migrate(AFTER))

    assert (agent.active_model_id, agent.fallback_model_id) == (haiku.pk, None)


def test_without_either_the_policy_is_left_for_the_staff(before):
    kept(before, "openai", "gpt-5.4-mini")

    after = migrate(AFTER)

    assert not after.get_model("assistant", "AIRoutingPolicy").objects.filter(slot="agent").exists()


def test_a_choice_the_staff_made_is_kept(before):
    kept(before, "openai", "gpt-6-luna")
    chosen = kept(before, "openai", "gpt-5.4-mini")
    before.get_model("assistant", "AIRoutingPolicy").objects.create(slot="agent", active_model=chosen, deep_effort="medium")

    agent = agent_of(migrate(AFTER))

    assert (agent.active_model_id, agent.fallback_model_id, agent.deep_effort) == (chosen.pk, None, "medium")


def test_going_back_leaves_the_choice(before):
    luna = kept(before, "openai", "gpt-6-luna")
    migrate(AFTER)

    back = migrate(BEFORE)

    assert agent_of(back).active_model_id == luna.pk
