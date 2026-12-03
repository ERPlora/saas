"""ASSISTANT-F18 · ERPlora's own business (``Hub.is_platform``) has the assistant too. It has no plan, no
subscription and no charge, so its people get a fixed allowance a month (``ASSISTANT_PLATFORM_MESSAGES``), counted on
its own rows like any business's, and a spent month never asks them to upgrade a plan it cannot have. Every other
business, demo and account keeps its own allowance and its own refusal.
"""

from decimal import Decimal

import pytest
from django.test import Client
from django.utils import timezone

from assistant import queries
from assistant.models import AssistantUsage
from assistant.schemas import Caller
from assistant.services.platform_actor import platform_context
from assistant.tests.conftest import openai_answer
from assistant.tests.doors import door, frames
from hubs.models import Plan, Subscription
from hubs.tests.conftest import platform_row

STREAM = "/internal/assistant/chat/stream"
JSON = "/internal/assistant/chat"
USAGE = "/internal/assistant/usage"
COMPLETIONS = "/v1/chat/completions"
#: The model the routing policy asks first (``answering``).
MODEL = "gpt-test"
DEMO = "demo-1a2b3c4d"

pytestmark = pytest.mark.django_db


@pytest.fixture
def client():
    return Client()


@pytest.fixture
def own():
    return platform_row()


def ask(hub: str) -> dict:
    return {"hub": hub, "messages": [{"role": "user", "content": "Hello"}]}


def this_month():
    return queries.usage.month_of(timezone.now())


def chat_requests(fake_provider) -> list:
    return [seen for seen in fake_provider.requests if seen.path.endswith("/chat/completions")]


def limit_of(caller: Caller) -> int:
    return queries.usage.usage_show(platform_context(), caller).limit


class TestErplorasOwnBusiness:
    def test_it_has_five_thousand_messages_a_month_without_a_plan(self, client, internal, own):
        response = door(client, USAGE, {"hub": own.slug})

        assert response.status_code == 200
        shown = response.json()
        assert (shown["used"], shown["limit"], shown["demo"]) == (0, 5000, False)
        assert shown["resets_at"]
        assert not Subscription.objects.filter(hub=own).exists()

    def test_its_allowance_is_the_settings(self, client, internal, own, settings):
        settings.ASSISTANT_PLATFORM_MESSAGES = 12

        assert door(client, USAGE, {"hub": own.slug}).json()["limit"] == 12

    def test_a_live_turn_takes_its_message_and_records_what_it_spent_on_its_row(
        self, client, internal, own, answering, fake_provider
    ):
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Hola", "."))

        got = frames(door(client, STREAM, ask(own.slug)))

        assert "".join(frame["text"] for frame in got if isinstance(frame, dict) and frame["type"] == "text_delta") == "Hola."
        assert got[-2] == {"type": "usage", "used": 1, "limit": 5000, "resets_at": got[-2]["resets_at"], "demo": False}
        assert got[-1] == "[DONE]"
        row = AssistantUsage.objects.get(hub=own, month=this_month(), model=MODEL)
        assert (row.messages, row.tokens_input, row.tokens_output) == (1, 100, 20)
        assert row.cost_usd > Decimal("0")

    def test_a_turn_answered_at_once_counts_the_same(self, client, internal, own, answering, fake_provider):
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Ok"))

        response = door(client, JSON, ask(str(own.id)))

        assert response.status_code == 200
        assert (response.json()["quota"]["used"], response.json()["quota"]["limit"]) == (1, 5000)

    def test_a_spent_month_is_refused_without_asking_to_upgrade(
        self, client, internal, own, answering, fake_provider, settings
    ):
        settings.ASSISTANT_PLATFORM_MESSAGES = 2
        AssistantUsage.objects.create(hub=own, model=MODEL, month=this_month(), messages=2)

        response = door(client, STREAM, ask(own.slug))

        assert response.status_code == 429
        error = response.json()["error"]
        assert error["code"] == "assistant.quota_exceeded"
        assert (error["used"], error["limit"], error["demo"], error["upgrade_required"]) == (2, 2, False, False)
        assert error["resets_at"]
        assert chat_requests(fake_provider) == []


class TestEveryoneElseKeepsTheirOwn:
    """The platform's allowance and its refusal reach nobody else, whatever the setting says."""

    @pytest.fixture(autouse=True)
    def platform_messages(self, settings):
        settings.ASSISTANT_PLATFORM_MESSAGES = 7

    def test_a_business_keeps_its_plans_allowance(self, business):
        assert limit_of(Caller(hub_id=business.id, slug=business.slug)) == 30

    def test_a_business_without_a_plan_still_has_none(self, business):
        Subscription.objects.filter(hub=business).delete()
        Plan.objects.filter(price_monthly=0).update(is_active=False)

        assert limit_of(Caller(hub_id=business.id, slug=business.slug)) == 0

    def test_a_demo_keeps_its_ten(self):
        assert limit_of(Caller(demo=DEMO, slug=DEMO)) == 10

    def test_an_account_keeps_its_thirty(self, owner):
        assert limit_of(Caller(user_id=owner.id)) == 30

    def test_a_business_without_a_plan_is_still_refused_with_an_upgrade(
        self, client, internal, business, answering, fake_provider
    ):
        Subscription.objects.filter(hub=business).delete()
        Plan.objects.filter(price_monthly=0).update(is_active=False)

        response = door(client, STREAM, ask(business.slug))

        error = response.json()["error"]
        assert (response.status_code, error["code"], error["limit"], error["upgrade_required"]) == (
            429,
            "assistant.quota_exceeded",
            0,
            True,
        )
        assert chat_requests(fake_provider) == []

    def test_a_spent_demo_is_still_refused_with_an_upgrade(self, client, internal, answering, fake_provider):
        AssistantUsage.objects.create(demo=DEMO, model=MODEL, month=this_month(), messages=10)

        response = door(client, STREAM, ask(DEMO))

        error = response.json()["error"]
        assert (response.status_code, error["code"], error["upgrade_required"], error["demo"]) == (
            429,
            "assistant.quota_exceeded",
            True,
            True,
        )
