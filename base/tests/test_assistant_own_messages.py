"""ASSISTANT-F26 · The panel's assistant knows its own messages: the account's, a fixed number a month whatever the
plans of its businesses. Asked whether a paid plan gives more messages with it, the real model said yes, taking the
messages each plan includes (those of the assistant inside each business) for its own; it had no way to read what was
left of the account's month either.
"""

import json

import pytest
from django.contrib.auth import get_user_model
from live import assistant as shared
from live.operations import AI
from live.operations import get as get_operation

from assistant.schemas import Caller, ClaimIn
from assistant.services import turn_usage
from assistant.services.platform_actor import platform_context
from base import assistant, assistant_instructions
from hubs.tests.conftest import ctx_for

pytestmark = pytest.mark.django_db

USAGE = "base.assistant.usage"


@pytest.fixture
def account():
    return get_user_model().objects.create_user(email="lena@example.com", password=None, first_name="Lena", language="en")


class TestTheInstructions:
    @pytest.mark.parametrize("sells", [True, False])
    def test_they_say_the_accounts_messages_and_that_no_plan_gives_more(self, settings, sells):
        settings.ASSISTANT_ACCOUNT_MESSAGES = 25

        text = assistant_instructions.instructions(
            language="en", account=assistant.Account("Lena"), screens={}, sells=sells
        )

        assert "25 messages a month with you" in text
        assert "no plan" in text
        assert shared.tool_name(USAGE) in text

    def test_they_say_a_plans_messages_are_those_of_the_assistant_inside_each_business(self):
        text = assistant_instructions.instructions(language="en", account=assistant.Account("Lena"), screens={})

        assert "assistant inside each business" in text


class TestTheToolOfItsMessages:
    @pytest.mark.parametrize("surface", assistant.SURFACES)
    def test_it_is_a_tool_of_every_account_wherever_the_panel_is_used(self, surface):
        assert USAGE in assistant.role_catalog("account", surface=surface)

    def test_its_description_says_they_are_the_accounts_whatever_the_plans(self):
        spec = get_operation(USAGE).ai_spec()

        assert isinstance(spec, AI)
        assert set(spec.asks) == {"en", "es"}
        assert "whatever the plans" in spec.description

    def test_it_reads_what_is_left_of_the_accounts_month(self, account):
        turn_usage.message_claim(platform_context(), ClaimIn(caller=Caller(user_id=account.pk), model="gpt-test"))

        outcome = shared.run_tool(ctx_for(account), get_operation(USAGE), {})

        told = json.loads(outcome.content)
        assert (outcome.outcome, told["used"], told["limit"]) == ("ok", 1, 30)

    def test_the_plans_say_their_assistant_messages_are_those_inside_each_business(self):
        assert "assistant inside each business" in get_operation("hubs.plan.list").ai_spec().description

    def test_the_search_of_the_tools_is_still_no_tool_of_the_account(self):
        assert assistant.FIND_TOOLS not in assistant.role_catalog("account")
