"""The agent's monthly replies (``assistant.agent_reply.claim`` / ``.release`` and ``assistant.agent_usage.show``).

A business's replies are its plan's (``Plan.agent_replies_per_month``; 0 = no agent); ERPlora's own business, with no
plan, has its fixed ones (``AGENT_PLATFORM_REPLIES``); a demo and an account have none. They are counted on the
business's rows of the ``agent`` mode, one per model and month, which never add to the assistant's messages: the
assistant's allowance counts only its own modes, and the agent's only ``agent``."""

import pytest
from django.utils import timezone
from live.errors import PermissionDenied
from live.models import OutboxEvent

from assistant import queries, services
from assistant.models import AssistantUsage
from assistant.schemas import AgentReplyIn, AgentReplyReleaseIn, Caller, ClaimIn
from assistant.services.platform_actor import platform_context
from assistant.tests.conftest import on_plan, staff_ctx
from hubs.tests.conftest import platform_row

pytestmark = pytest.mark.django_db

MODEL = "gpt-6-luna"


def caller_of(hub) -> Caller:
    return Caller(hub_id=hub.pk, slug=hub.slug, is_platform=hub.is_platform)


def claim(caller: Caller, replies: int = 1, model: str = MODEL):
    return services.agent_usage.reply_claim(platform_context(), AgentReplyIn(caller=caller, model=model, replies=replies))


def this_month():
    return queries.usage.month_of(timezone.now())


def test_a_claim_takes_a_reply_of_the_plan_on_the_agents_row(business):
    on_plan(business, "starter", agent_replies_per_month=3)

    out = claim(caller_of(business))

    assert (out.claimed, out.used, out.limit) == (True, 1, 3)
    [row] = AssistantUsage.objects.filter(hub=business)
    assert (row.mode, row.model, row.messages, row.month) == ("agent", MODEL, 1, this_month())
    [event] = OutboxEvent.objects.filter(name="assistant.agent_reply.claimed")
    assert event.payload == {"hub": str(business.pk), "replies": 1, "used": 1, "limit": 3}


def test_a_deep_reply_takes_two(business):
    on_plan(business, "starter", agent_replies_per_month=3)

    assert claim(caller_of(business), replies=2).used == 2


def test_the_claim_past_the_replies_is_refused_and_takes_nothing(business):
    on_plan(business, "starter", agent_replies_per_month=2)
    caller = caller_of(business)
    claim(caller)
    claim(caller, model="claude-haiku-5-5")

    refused = claim(caller)
    elsewhere = claim(caller, model="gpt-other")

    assert (refused.claimed, refused.used, refused.limit) == (False, 2, 2)
    assert elsewhere.claimed is False
    assert sum(AssistantUsage.objects.filter(hub=business).values_list("messages", flat=True)) == 2
    assert not AssistantUsage.objects.filter(hub=business, model="gpt-other").exists()


def test_two_replies_never_fit_in_the_last_one(business):
    on_plan(business, "starter", agent_replies_per_month=3)
    caller = caller_of(business)
    claim(caller, replies=2)

    refused = claim(caller, replies=2)

    assert (refused.claimed, refused.used) == (False, 2)


def test_the_agents_replies_and_the_assistants_messages_are_counted_apart(business):
    on_plan(business, "starter", agent_replies_per_month=1, assistant_messages_per_month=1)
    caller = caller_of(business)

    assert claim(caller).claimed
    assistant = services.turn_usage.message_claim(platform_context(), ClaimIn(caller=caller, model=MODEL))

    assert (assistant.claimed, assistant.used) == (True, 1)
    assert queries.usage.usage_show(platform_context(), caller).used == 1
    assert queries.agent_usage.agent_usage_show(platform_context(), caller).used == 1


def test_a_release_gives_back_what_the_claim_took(business):
    on_plan(business, "starter", agent_replies_per_month=3)
    caller = caller_of(business)
    taken = claim(caller, replies=2)

    out = services.agent_usage.reply_release(
        platform_context(), AgentReplyReleaseIn(caller=caller, month=taken.month, model=MODEL, replies=2)
    )

    assert out.used == 0
    assert OutboxEvent.objects.filter(name="assistant.agent_reply.released").count() == 1


def test_a_release_never_goes_below_zero(business):
    on_plan(business, "starter", agent_replies_per_month=3)
    caller = caller_of(business)
    claim(caller)

    out = services.agent_usage.reply_release(
        platform_context(), AgentReplyReleaseIn(caller=caller, month=this_month(), model=MODEL, replies=2)
    )

    assert out.used == 0
    assert AssistantUsage.objects.get(hub=business).messages == 0


@pytest.mark.parametrize("slug", ["free", "starter", "standard", "pro", "enterprise", "max"])
def test_the_limit_is_the_plans(business, slug):
    plan = on_plan(business, slug)

    assert queries.agent_usage.agent_usage_show(platform_context(), caller_of(business)).limit == plan.agent_replies_per_month


def test_erploras_own_business_has_its_fixed_replies(settings):
    settings.AGENT_PLATFORM_REPLIES = 7

    shown = queries.agent_usage.agent_usage_show(platform_context(), caller_of(platform_row()))

    assert shown.limit == 7


def test_a_demo_and_an_account_have_no_agent(owner):
    for caller in (Caller(demo="demo-1a2b3c4d", slug="demo-1a2b3c4d"), Caller(user_id=owner.pk)):
        assert queries.agent_usage.agent_usage_show(platform_context(), caller).limit == 0
        assert claim(caller).claimed is False


def test_only_the_platform_claims_and_the_staff_with_its_permission_look(business, make_user):
    caller = caller_of(business)
    member = make_user("staff@erplora.com", is_staff=True)

    with pytest.raises(PermissionDenied):
        services.agent_usage.reply_claim(staff_ctx(member), AgentReplyIn(caller=caller, model=MODEL))
    with pytest.raises(PermissionDenied):
        queries.agent_usage.agent_usage_show(staff_ctx(member), caller)


def bought_level(hub, slug="agent_5000"):
    """The agent's capacity level ``slug`` (as the migrations leave it) bought by ``hub``."""
    from importlib import import_module

    from django.apps import apps as global_apps

    from hubs.models import Subscription, SubscriptionItem

    import_module("apps.migrations.0007_agent_levels").add_levels(global_apps, None)
    SubscriptionItem.objects.create(subscription=Subscription.objects.get(hub=hub), module_slug=slug)


def test_a_bought_level_gives_its_replies_instead_of_the_plans(business):
    on_plan(business, "starter")
    bought_level(business)

    out = claim(caller_of(business))

    assert (out.claimed, out.used, out.limit) == (True, 1, 5000)
    assert queries.agent_usage.usage_of(caller_of(business), timezone.now())["limit"] == 5000


def test_a_level_gives_the_agent_to_a_business_whose_plan_has_none(business):
    on_plan(business, "free")
    assert claim(caller_of(business)).claimed is False

    bought_level(business)

    assert (claim(caller_of(business)).claimed, claim(caller_of(business)).limit) == (True, 5000)
