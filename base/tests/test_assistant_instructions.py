"""ASSISTANT-F25 · The system message of every turn of erplora.com's panel assistant
(``base.assistant_instructions.instructions``): who it serves and its businesses, in which language, the rules of its
tools and money, and the screens it may link.
"""

import json

import pytest
from django.contrib.auth import get_user_model
from live import assistant as shared

from base import assistant, assistant_instructions
from hubs.tests.conftest import ctx_for

pytestmark = pytest.mark.django_db


@pytest.fixture
def account():
    """An account in English, with no business yet."""
    return get_user_model().objects.create_user(email="lena@example.com", password=None, first_name="Lena", language="en")


class TestTheInstructions:
    def test_they_name_the_account_its_language_and_the_panels_screens(self, account):
        text = assistant_instructions.instructions(
            language="es",
            account=assistant.Account("Lena (lena@example.com)"),
            screens=assistant.screens(ctx_for(account, "es")),
        )

        assert "«Lena (lena@example.com)»" in text
        assert "Spanish" in text
        assert "[Negocios](/dashboard/businesses)" in text
        assert "[Facturación](/dashboard/billing)" in text
        assert "open the business" in text
        assert "never invent a plan, a price or an invoice" in text

    @pytest.mark.parametrize("language", ["es", "en"])
    def test_where_nothing_is_sold_they_give_the_sentences_of_the_screens(self, account, language, settings):
        """The very sentences the panel paints there, in the person's language."""
        billing = json.loads((settings.BASE_DIR / f"billing/frontend/locale/{language}.json").read_text("utf-8"))
        hubs = json.loads((settings.BASE_DIR / f"hubs/frontend/locale/{language}.json").read_text("utf-8"))
        buy = hubs["hubs"]["common"]["storeInBrowser"]
        pay = billing["billing"]["notice"]["app"]

        text = assistant_instructions.instructions(
            language=language, account=assistant.Account("Lena"), screens={}, sells=False
        )

        assert f"«{buy}»" in text and f"«{pay}»" in text
        assert "even if the documentation explains it" in text
        rules = text.split("\n- ")
        assert rules[1].startswith("FIRST RULE"), "it must not lose to «say on which screen»"

    @pytest.mark.parametrize(
        "topic", ["cancelling a plan", "undoing its cancellation", "catalogue of apps", "an app in it", "add-ons"]
    )
    def test_where_nothing_is_sold_the_first_rule_names_the_whole_store(self, topic):
        """Asked in the app for a business's add-ons, the app catalogue or cancelling a plan, the real model sent people
        to Businesses or Billing, or said it only helps with ERPlora: the rule names them as the Store's too."""
        text = assistant_instructions.instructions(
            language="es", account=assistant.Account("Lena"), screens={}, sells=False
        )

        first_rule = " ".join(text.split("\n- ")[1].split())
        assert topic in first_rule

    def test_where_nothing_is_sold_a_search_that_finds_nothing_sends_to_no_screen(self):
        """The Store's tools are not offered in the app, so a search for them finds nothing; the real model then followed
        «say on which screen it is done» and sent people to Billing. The first rule answers before any tool."""
        text = assistant_instructions.instructions(
            language="es", account=assistant.Account("Lena"), screens={}, sells=False
        )

        first_rule = " ".join(text.split("\n- ")[1].split())
        assert "without calling any tool" in first_rule
        assert "even when a search finds no tool for it" in first_rule

    @pytest.mark.parametrize(
        "looked_up",
        ["what a business of this account is charged now", "the card or payment method on file", "the tax its fee"],
    )
    def test_where_nothing_is_sold_what_the_account_has_and_pays_is_read_and_answered(self, looked_up):
        """Asked in the app what it is charged each month for a business, which card it has on file or what tax its fee
        would carry, the real model answered only the Store's sentence, even after reading the subscriptions: the rule
        leaves them out before it says that sentence, and has them answered from what their tools return."""
        text = assistant_instructions.instructions(
            language="en", account=assistant.Account("Lena"), screens={}, sells=False
        )

        first_rule = " ".join(text.split("\n- ")[1].split())
        assert 0 <= first_rule.find(looked_up) < first_rule.index("your whole answer")
        assert "answer from what they return" in first_rule

    @pytest.mark.parametrize("language", ["es", "en"])
    def test_where_it_sells_a_paid_plan_is_linked_to_the_store_and_to_no_other_screen(self, account, language):
        """No tool puts a business on a paid plan; asked for it, the real model sent people to Billing or Businesses."""
        offered = assistant.screens(ctx_for(account, language))
        text = assistant_instructions.instructions(language=language, account=assistant.Account("Lena"), screens=offered)

        lines = {path: next(line for line in text.splitlines() if f"]({path})" in line) for path in offered}
        assert [path for path, line in lines.items() if "paid plan" in line] == ["/dashboard/store"]
        assert f"[{offered['/dashboard/store']}](/dashboard/store)" in lines["/dashboard/store"]
        assert "the only place" in lines["/dashboard/store"]
        assert "asks for the card there" in lines["/dashboard/store"]
        assert "cannot do it in this chat, and link it alone" in lines["/dashboard/store"]

    def test_where_nothing_is_sold_no_screen_is_said_to_be_for_a_paid_plan(self, account, rf):
        request = rf.get("/")
        request.session = {"base.surface": "account"}
        offered = assistant.screens(ctx_for(account), request)

        text = assistant_instructions.instructions(
            language="en", account=assistant.Account("Lena"), screens=offered, sells=False
        )
        assert "paid plan" not in text

    @pytest.mark.parametrize("language", ["es", "en"])
    def test_where_it_sells_they_send_nobody_to_the_browser(self, account, language):
        text = assistant_instructions.instructions(language=language, account=assistant.Account("Lena"), screens={})

        assert "erplora.com desde el navegador" not in text and "erplora.com in your browser" not in text
        assert "FIRST RULE" not in text and "Never say that something cannot be done here" in text

    def test_the_store_is_not_offered_where_nothing_is_sold(self, account, rf):
        request = rf.get("/")
        request.session = {"base.surface": "account"}
        ctx = ctx_for(account)
        sold = assistant.screens(ctx)
        unsold = assistant.screens(ctx, request)

        assert "/dashboard/store" in sold
        assert "/dashboard/store" not in unsold and "/dashboard/billing" in unsold

    def test_they_name_the_accounts_businesses_and_still_link_the_store_alone_for_a_paid_plan(self, account):
        """The businesses' names (a person writes «switch Base Camp to Spanish» without saying it is a business) and
        the Store as the only place for a paid plan are both in the same message."""
        offered = assistant.screens(ctx_for(account, "en"))
        text = assistant_instructions.instructions(
            language="en", account=assistant.Account("Lena", ("Base Camp", "Bar Lena")), screens=offered
        )

        assert "Its businesses: «Base Camp», «Bar Lena»." in text
        assert "look it up before changing anything of the account" in text
        store = next(line for line in text.splitlines() if "](/dashboard/store)" in line)
        assert "the only place to put a business on a paid plan" in store


class TestWhatItWrites:
    """The rules the Hub's assistant already follows on what it writes, for the panel's: everything in the person's
    language, and every record and datum by the name the screens give it."""

    @pytest.mark.parametrize("sells", [True, False])
    @pytest.mark.parametrize("language", ["es", "en"])
    def test_the_last_rule_is_that_everything_it_writes_is_in_the_persons_language(self, account, language, sells):
        """In Spanish, the real model wrote in English the sentence it writes before a tool («I need to see the members
        of QA Taller…»): it follows the English of the instructions and results it has just read."""
        offered = assistant.screens(ctx_for(account, language))
        text = assistant_instructions.instructions(
            language=language, account=assistant.Account("Lena"), screens=offered, sells=sells
        )

        last_rule = " ".join(text.split("\n- ")[-1].split())
        name = "Spanish" if language == "es" else "English"
        assert last_rule.startswith(f"Write everything you say in {name}, also what you say before or between your tools")
        assert ("results are in English: tell what they say in Spanish" in last_rule) == (language == "es")

    @pytest.mark.parametrize("sells", [True, False])
    @pytest.mark.parametrize("language", ["es", "en"])
    def test_they_say_only_its_last_message_reaches_the_person(self, language, sells):
        """The panel keeps as the answer only the model's last message, the one that calls no tool: what it writes beside
        a tool leaves the bubble, so the whole answer goes there."""
        text = assistant_instructions.instructions(
            language=language, account=assistant.Account("Lena"), screens={}, sells=sells
        )

        rules = [" ".join(rule.split()) for rule in text.split("\n- ")]
        assert "Only your last message, the one that calls no tool, reaches the person: write your whole answer there." in rules

    @pytest.mark.parametrize("sells", [True, False])
    def test_they_never_name_a_record_or_a_datum_by_its_code(self, sells):
        """The real model wrote «hub_alerts: activado», «app id cash_register» and «in_plan: false»: the names its tools
        give, which nobody recognises."""
        text = assistant_instructions.instructions(
            language="es", account=assistant.Account("Lena"), screens={}, sells=sells
        )

        rules = [" ".join(rule.split()) for rule in text.split("\n- ") if "never write an id" in rule]
        assert len(rules) == 1
        assert "never the name its tool gives a datum" in rules[0]
        assert f"in `{shared.SCREEN_NAMES}`, never by its code" in rules[0]
