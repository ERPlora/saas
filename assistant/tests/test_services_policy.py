"""Choosing which model answers (``assistant.policy.update`` and ``assistant.policy.show``).

One row for the whole platform: the model that answers and the fallback one. Only an available model of an enabled
provider can be chosen, the fallback is another model, and who changed it is kept. Only staff with the policy's
permissions see it or change it.
"""

import pytest
from pydantic import ValidationError
from live.errors import OperationError, PermissionDenied
from live.models import OutboxEvent

from assistant import queries, services
from assistant.models import AIModel, AIProvider, AIRoutingPolicy
from assistant.schemas import PolicyIn, PolicyShowIn, RouteIn
from assistant.services.platform_actor import platform_context
from assistant.tests.conftest import grant, staff_ctx

pytestmark = pytest.mark.django_db


@pytest.fixture
def models(provider):
    anthropic = AIProvider.objects.create(slug="anthropic", name="Anthropic", kind="anthropic")
    return {
        "large": AIModel.objects.create(provider=provider, model_id="gpt-5.5", display_name="GPT-5.5"),
        "small": AIModel.objects.create(provider=provider, model_id="gpt-5.4-mini", display_name="GPT-5.4 mini"),
        "sonnet": AIModel.objects.create(provider=anthropic, model_id="claude-sonnet-4-6", display_name="Sonnet"),
        "off": AIModel.objects.create(provider=provider, model_id="gpt-off", display_name="Off", is_available=False),
    }


def update(user, **fields):
    return services.model_choice.policy_update(staff_ctx(user), PolicyIn(**fields))


def test_choosing_the_model_and_its_fallback_saves_who_did_it(ai_admin, models):
    out = update(ai_admin, active_model=models["large"].pk, fallback_model=models["sonnet"].pk)

    policy = AIRoutingPolicy.solo()
    assert (policy.active_model, policy.fallback_model, policy.updated_by) == (models["large"], models["sonnet"], ai_admin)
    assert (out.active_model, out.fallback_model) == (models["large"].pk, models["sonnet"].pk)
    [event] = OutboxEvent.objects.filter(name="assistant.policy.updated")
    assert event.payload == {
        "slot": "default",
        "active_model": str(models["large"].pk),
        "fallback_model": str(models["sonnet"].pk),
        "normal_effort": "medium",
        "deep_effort": "high",
    }


def test_the_agent_has_its_own_model_and_fallback_apart_from_the_assistants(ai_admin, models):
    update(ai_admin, active_model=models["large"].pk)

    update(ai_admin, slot="agent", active_model=models["small"].pk, fallback_model=models["sonnet"].pk)

    agent = AIRoutingPolicy.solo(AIRoutingPolicy.AGENT_SLOT)
    assert (agent.active_model, agent.fallback_model, agent.updated_by) == (models["small"], models["sonnet"], ai_admin)
    assistant = AIRoutingPolicy.solo()
    assert (assistant.active_model, assistant.fallback_model) == (models["large"], None)
    shown = queries.routing_policy.policy_show(staff_ctx(ai_admin), PolicyShowIn(slot="agent"))
    assert (shown.active_model, shown.fallback_model) == (models["small"].pk, models["sonnet"].pk)
    event = OutboxEvent.objects.filter(name="assistant.policy.updated").last()
    assert event.payload["slot"] == "agent"


def test_the_agents_route_is_its_own_policy(ai_admin, models, openai_key, settings):
    settings.ANTHROPIC_API_KEY = "sk-ant-test"
    AIProvider.objects.filter(slug="anthropic").update(key_variable="ANTHROPIC_API_KEY")
    update(ai_admin, active_model=models["large"].pk)
    update(ai_admin, slot="agent", active_model=models["small"].pk, fallback_model=models["sonnet"].pk)

    route = queries.routing_policy.route_resolve(platform_context(), RouteIn(slot="agent"))

    assert [candidate.model_id for candidate in route.candidates] == ["gpt-5.4-mini", "claude-sonnet-4-6"]


def test_the_agents_levels_start_at_the_middle_and_the_high_effort(ai_admin, models, openai_key):
    update(ai_admin, slot="agent", active_model=models["small"].pk)

    shown = queries.routing_policy.policy_show(staff_ctx(ai_admin), PolicyShowIn(slot="agent"))
    route = queries.routing_policy.route_resolve(platform_context(), RouteIn(slot="agent"))

    assert (shown.normal_effort, shown.deep_effort) == ("medium", "high")
    assert (route.normal_effort, route.deep_effort) == ("medium", "high")


def test_the_staff_change_how_hard_the_agent_thinks_at_each_level(ai_admin, models, openai_key):
    update(ai_admin, slot="agent", active_model=models["small"].pk, normal_effort="low", deep_effort="medium")

    agent = AIRoutingPolicy.solo(AIRoutingPolicy.AGENT_SLOT)
    assert (agent.normal_effort, agent.deep_effort) == ("low", "medium")
    route = queries.routing_policy.route_resolve(platform_context(), RouteIn(slot="agent"))
    assert (route.normal_effort, route.deep_effort) == ("low", "medium")
    event = OutboxEvent.objects.filter(name="assistant.policy.updated").last()
    assert (event.payload["normal_effort"], event.payload["deep_effort"]) == ("low", "medium")


def test_a_level_it_does_not_know_is_refused(ai_admin, models):
    with pytest.raises(ValidationError):
        PolicyIn(slot="agent", active_model=models["small"].pk, deep_effort="max")


def test_without_a_model_of_its_own_the_agents_route_is_refused_with_its_code(ai_admin, models, openai_key):
    update(ai_admin, active_model=models["large"].pk)

    with pytest.raises(OperationError) as refused:
        queries.routing_policy.route_resolve(platform_context(), RouteIn(slot="agent"))

    assert (refused.value.status, refused.value.code) == (409, "agent.no_model")


def test_the_fallback_can_be_left_empty_and_changing_again_keeps_one_row(ai_admin, models):
    update(ai_admin, active_model=models["large"].pk, fallback_model=models["sonnet"].pk)
    update(ai_admin, active_model=models["small"].pk)

    policy = AIRoutingPolicy.solo()
    assert (policy.active_model, policy.fallback_model) == (models["small"], None)
    assert AIRoutingPolicy.objects.count() == 1


def test_a_model_that_is_off_cannot_answer(ai_admin, models):
    with pytest.raises(OperationError) as refused:
        update(ai_admin, active_model=models["off"].pk)

    assert (refused.value.status, refused.value.code) == (422, "assistant.model_unavailable")
    assert "active_model" in refused.value.fields
    assert AIRoutingPolicy.solo().active_model is None


def test_a_model_of_a_provider_that_is_off_cannot_answer(ai_admin, models, provider):
    provider.is_enabled = False
    provider.save()

    with pytest.raises(OperationError) as refused:
        update(ai_admin, active_model=models["sonnet"].pk, fallback_model=models["large"].pk)

    assert refused.value.code == "assistant.model_unavailable"
    assert "fallback_model" in refused.value.fields


def test_the_fallback_must_be_another_model(ai_admin, models):
    with pytest.raises(OperationError) as refused:
        update(ai_admin, active_model=models["large"].pk, fallback_model=models["large"].pk)

    assert (refused.value.status, refused.value.code) == (422, "assistant.fallback_is_active")


def test_a_fallback_without_a_model_that_answers_is_refused(ai_admin, models):
    with pytest.raises(OperationError) as refused:
        update(ai_admin, fallback_model=models["large"].pk)

    assert refused.value.code == "assistant.fallback_without_model"


def test_an_unknown_model_is_refused(ai_admin, models):
    with pytest.raises(OperationError) as refused:
        update(ai_admin, active_model="0190b3a0-0000-7000-8000-000000000000")

    assert refused.value.code == "assistant.model_unavailable"


def test_changing_needs_the_change_permission(make_user, models):
    viewer = grant(make_user("viewer@erplora.com", is_staff=True), "view_airoutingpolicy")

    with pytest.raises(PermissionDenied):
        update(viewer, active_model=models["large"].pk)

    assert AIRoutingPolicy.solo().active_model is None


def test_the_policy_shows_its_choice_and_the_models_that_can_answer(ai_admin, models, provider):
    update(ai_admin, active_model=models["large"].pk)

    out = queries.routing_policy.policy_show(staff_ctx(ai_admin), PolicyShowIn())

    assert out.active_model == models["large"].pk and out.fallback_model is None
    assert out.updated_by == "ai-admin@erplora.com"
    labels = [choice.label for choice in out.choices]
    assert labels == ["Anthropic · Sonnet (claude-sonnet-4-6)", "OpenAI · GPT-5.4 mini (gpt-5.4-mini)", "OpenAI · GPT-5.5 (gpt-5.5)"]


def test_seeing_the_policy_needs_its_view_permission(make_user, models):
    member = grant(make_user("member@erplora.com", is_staff=True), "view_aimodel")

    with pytest.raises(PermissionDenied):
        queries.routing_policy.policy_show(staff_ctx(member), PolicyShowIn())
