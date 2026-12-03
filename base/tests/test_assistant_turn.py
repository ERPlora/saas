"""ASSISTANT-F25 · The assistant of erplora.com's own panel answers a turn of the signed-in account:
``POST /api/assistant/turn`` (``base.assistant.turn``), the same frames
as the Hub's panel (``executed``, ``confirm``, ``text``, ``usage``, ``error``, ``done``), with the SaaS's own
operations as its tools and the gateway called in process (no ``/internal``, no signature).

The tools are the operations whose ``ai=`` is an ``AI(...)`` that the account may run (``base.assistant.catalog``); a
read runs alone, a write waits for its card and runs only with the person's yes (``risk="high"``: typing the word); a
tool it was not offered never runs. The account's own allowance (``ASSISTANT_ACCOUNT_MESSAGES``) is spent once per
request of the person: the answer to the tools the model asked for (its ``continuation``) costs nothing. What the
gateway refuses before the model is the stream's first frame (``assistant.quota_exceeded``,
``assistant.rate_limited``…), as the Hub's panel reads it; what the operation refuses is the HTTP envelope (401
without a session). The provider is the local fake (``fake_provider``), never a real one.
"""

import json
from datetime import datetime

import pytest
from django.utils import timezone
from live import assistant as assistant_shared
from live.assistant import risk
from live.operations import Operation, registry
from live.operations import get as get_operation
from ninja import Schema

from assistant import queries
from assistant.models import AssistantUsage
from assistant.tests.conftest import (  # noqa: F401 - the gateway's fixtures
    answering,
    fake_provider,
    openai_answer,
    openai_key,
    openai_tool_call,
    provider,
)
from assistant.tests.doors import frames
from assistant.tests.test_attachments import b64, scanned_pdf
from base import assistant
from base.services import NOT_CONFIRMED_CODE
from hubs.models import Hub, HubMember, Plan, Subscription
from hubs.tests.conftest import create_business, ctx_for, make_user, plans  # noqa: F401 - shared fixtures

pytestmark = pytest.mark.django_db

HOST = "localhost:8001"
TURN = "/api/assistant/turn"
COMPLETIONS = "/v1/chat/completions"


def post_turn(client, body: dict, **extra):
    return client.post(TURN, json.dumps(body), content_type="application/json", HTTP_HOST=HOST, **extra)


def ask(text: str) -> dict:
    return {"role": "user", "content": text}


def types(got: list) -> list:
    return [frame["type"] if isinstance(frame, dict) else frame for frame in got]


def model_requests(fake_provider) -> list:
    return [seen for seen in fake_provider.requests if seen.path.endswith("/chat/completions")]


def tool_rounds(count: int) -> list:
    """``count`` rounds of the model asking for a tool, as the browser keeps them in the conversation."""
    return [
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {"id": f"r{i}", "type": "function", "function": {"name": "hubs__business__list", "arguments": "{}"}}
            ],
        }
        for i in range(count)
    ]


@pytest.fixture
def account(make_user, plans):
    """An account in English, with no business yet."""
    return make_user("lena@example.com", first_name="Lena", language="en")


@pytest.fixture
def signed_in(client, account):
    client.force_login(account)
    return client


def used_by(account) -> int:
    row = AssistantUsage.objects.filter(user=account, month=queries.usage.month_of(timezone.now())).first()
    return row.messages if row is not None else 0


# --- The tools of an account ---------------------------------------------------------------------------------


class TestTheCatalog:
    def test_the_account_gets_the_saas_tools_and_none_of_what_is_internal(self, account):
        tools = assistant.catalog(ctx_for(account))

        assert {"hubs.business.list", "hubs.business.create", "billing.invoice.list", "accounts.preferences.get"} <= set(
            tools
        )
        assert {"apps.app.list", "billing.plan.cancel", "hubs.business.delete", "hubs.data_copy.list"} <= set(tools)
        for internal in (
            "accounts.apikey.create",
            "hubs.business.open",
            "accounts.data.export",
            # It charges now, so it is done in the Store, whose dialog shows the charge first (saas#211, ASSISTANT-F25).
            "billing.plan.change",
            # A link to download a whole copy of a business's data: the screen's button, never a chat bubble.
            "hubs.data_copy.link",
            # Its photo travels as a data URL of up to 150 KB: the model has the name and the email in its instructions.
            "accounts.profile.get",
            "billing.invoice.pdf",
            "billing.checkout.start",
            "base.session.me",
            "base.assistant.turn",
            "assistant.usage.show",
            "whatsapp.message.claim",
        ):
            assert internal not in tools

    def test_it_gets_the_tools_of_each_part_of_the_panel(self, account):
        """Its businesses and their people, the plans, its invoices and subscriptions, its account and the catalogue of
        apps (ASSISTANT-F25, step 3)."""
        tools = assistant.catalog(ctx_for(account))

        for name in (
            "hubs.business.list",
            "hubs.member.list",
            "hubs.plan.list",
            "billing.invoice.list",
            "billing.subscription.list",
            "accounts.preferences.get",
            "apps.app.list",
        ):
            assert name in tools, name

    def test_only_the_five_dangerous_writes_ask_to_type_the_word(self, account):
        """Creating, deleting or changing the address of a business, offering it to another and cancelling its plan ask
        to type the word; any other write, only «Run» (ASSISTANT-F25, step 5)."""
        tools = assistant.catalog(ctx_for(account))

        typed = {name for name, op in tools.items() if risk(op) == "high"}

        assert typed == {
            "hubs.business.create",
            "hubs.business.delete",
            "hubs.business.change_address",
            "hubs.ownership.transfer",
            "billing.plan.cancel",
        }

    def test_of_the_assistants_own_only_the_documentation_search_is_a_tool(self, account):
        """ASSISTANT-F27 (``assistant/tests/test_docs_search.py``); the gateway's other operations are the platform's."""
        assert [name for name in assistant.catalog(ctx_for(account)) if name.startswith("assistant.")] == [
            "assistant.docs.search"
        ]

    def test_where_nothing_is_sold_the_stores_tools_are_not_offered(self, account, rf):
        """The app's account surface sells nothing: neither does its assistant."""
        import dataclasses

        request = rf.post(TURN)
        request.session = {"base.surface": "account"}
        unsold = assistant.catalog(dataclasses.replace(ctx_for(account), request=request))

        for sold in ("billing.plan.keep", "billing.plan.cancel", "billing.store.catalog", "apps.app.list", "hubs.plan.list"):
            assert sold in assistant.catalog(ctx_for(account))
            assert sold not in unsold
        assert {"hubs.business.list", "billing.invoice.list", "accounts.preferences.get"} <= set(unsold)

    def test_nobody_signed_in_has_no_tools(self):
        assert assistant.catalog(ctx_for(None)) == {}

    def test_the_businesses_come_first_whatever_is_asked(self, account):
        tools = assistant.catalog(ctx_for(account))

        offered = assistant.relevant(tools, ["How much do I pay?"], "en")

        assert offered[0].name == "hubs.business.list"
        assert len(offered) <= assistant.MAX_TOOLS

    def test_a_question_in_spanish_finds_the_screen_it_names(self, account):
        tools = assistant.catalog(ctx_for(account, "es"))

        offered = [op.name for op in assistant.relevant(tools, ["Enséñame mis facturas"], "es")[:6]]

        assert "billing.invoice.list" in offered


class TestTheInstructions:
    def test_they_name_the_account_its_language_and_the_panels_screens(self, account):
        text = assistant.instructions(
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

        text = assistant.instructions(language=language, account=assistant.Account("Lena"), screens={}, sells=False)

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
        text = assistant.instructions(language="es", account=assistant.Account("Lena"), screens={}, sells=False)

        first_rule = " ".join(text.split("\n- ")[1].split())
        assert topic in first_rule

    def test_where_nothing_is_sold_a_search_that_finds_nothing_sends_to_no_screen(self):
        """The Store's tools are not offered in the app, so a search for them finds nothing; the real model then followed
        «say on which screen it is done» and sent people to Billing. The first rule answers before any tool."""
        text = assistant.instructions(language="es", account=assistant.Account("Lena"), screens={}, sells=False)

        first_rule = " ".join(text.split("\n- ")[1].split())
        assert "without calling any tool" in first_rule
        assert "even when a search finds no tool for it" in first_rule

    @pytest.mark.parametrize("language", ["es", "en"])
    def test_where_it_sells_they_send_nobody_to_the_browser(self, account, language):
        text = assistant.instructions(language=language, account=assistant.Account("Lena"), screens={})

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


# --- A turn, through the route ---------------------------------------------------------------------------------


class TestARead:
    def test_a_read_the_model_asks_for_runs_alone_and_its_answer_costs_no_message(
        self, signed_in, account, answering, fake_provider
    ):
        create_business(account, name="Bar Lena")
        fake_provider.reply("POST", COMPLETIONS, sse=openai_tool_call("hubs__business__list", "{}"))
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("You have Bar Lena."))

        first = frames(post_turn(signed_in, {"messages": [ask("Which businesses do I have?")]}))

        assert types(first) == ["usage", "done"]
        done = first[-1]
        assert done["pending"] == [{"call_id": "call_1", "name": "hubs__business__list", "arguments": "{}"}]
        assert done["continuation"]
        assert used_by(account) == 1

        second = frames(
            post_turn(
                signed_in,
                {
                    "messages": [ask("Which businesses do I have?"), *done["append"]],
                    "pending": done["pending"],
                    "continuation": done["continuation"],
                },
            )
        )

        assert types(second) == ["executed", "text", "usage", "done"]
        executed = second[0]
        assert (executed["name"], executed["kind"], executed["outcome"]) == ("hubs.business.list", "query", "ok")
        assert (executed["app"], executed["screen"], executed["app_name"]) == ("hubs", "businesses", "Businesses")
        assert second[1]["text"] == "You have Bar Lena."
        assert second[2]["used"] == 1
        assert used_by(account) == 1
        tool_result = second[-1]["append"][0]
        assert tool_result["role"] == "tool" and "Bar Lena" in tool_result["content"]
        sent = model_requests(fake_provider)[-1].body["messages"]
        assert any(message["role"] == "tool" and "Bar Lena" in message["content"] for message in sent)

    def test_the_read_runs_as_the_person_never_seeing_anothers_business(
        self, signed_in, account, answering, fake_provider, make_user
    ):
        create_business(make_user("other@example.com"), name="Bar Ajeno")
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("None."))
        call = {"call_id": "c1", "name": "hubs__business__list", "arguments": "{}"}

        got = frames(post_turn(signed_in, {"messages": [ask("My businesses?")], "pending": [call]}))

        assert got[0]["outcome"] == "ok"
        assert "Bar Ajeno" not in got[-1]["append"][0]["content"]

    def test_the_answer_comes_piece_by_piece_as_the_model_writes_it(self, signed_in, account, answering, fake_provider):
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("You have ", "no business yet."))

        got = frames(post_turn(signed_in, {"messages": [ask("Which businesses do I have?")]}))

        assert [frame["text"] for frame in got if frame["type"] == "text"] == ["You have ", "no business yet."]
        assert got[-1]["append"] == [{"role": "assistant", "content": "You have no business yet."}]

    def test_a_scanned_pdf_attached_in_the_panel_reaches_a_model_that_sees_whole(self, signed_in, account, answering, fake_provider):
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Four lines."))
        scan = b64(scanned_pdf())
        attached = {"type": "input_file", "filename": "albaran.pdf", "mime_type": "application/pdf", "data": scan}

        frames(post_turn(signed_in, {"messages": [{"role": "user", "content": [{"type": "text", "text": "Read it"}, attached]}]}))

        question = model_requests(fake_provider)[0].body["messages"][-1]["content"]
        assert question[1] == {"type": "file", "file": {"filename": "albaran.pdf", "file_data": f"data:application/pdf;base64,{scan}"}}

    def test_it_answers_in_the_language_of_the_person(self, client, make_user, plans, answering, fake_provider):
        client.force_login(make_user("sol@example.com", first_name="Sol", language="es"))
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Hola."))

        frames(post_turn(client, {"messages": [ask("¿Qué negocios tengo?")]}))

        system = model_requests(fake_provider)[0].body["messages"][0]["content"]
        assert "Answer in Spanish" in system
        assert "[Negocios](/dashboard/businesses)" in system

    def test_the_model_hears_the_accounts_businesses_by_name_and_no_one_elses(
        self, signed_in, account, answering, fake_provider, make_user
    ):
        """A name like «Base Camp» does not say it is a business: unnamed, «switch Base Camp to Spanish» changed the
        account's language instead of the business's (saas#750)."""
        create_business(account, name="Base Camp")
        create_business(make_user("other@example.com"), name="Bar Ajeno")
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Hi."))

        frames(post_turn(signed_in, {"messages": [ask("switch Base Camp to Spanish")]}))

        system = model_requests(fake_provider)[0].body["messages"][0]["content"]
        assert "Its businesses: «Base Camp»." in system
        assert "Bar Ajeno" not in system

    def test_an_account_without_businesses_hears_no_list_of_them(self, signed_in, account, answering, fake_provider):
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Hi."))

        frames(post_turn(signed_in, {"messages": [ask("Which businesses do I have?")]}))

        system = model_requests(fake_provider)[0].body["messages"][0]["content"]
        assert "Its businesses:" not in system

    def test_the_model_reads_the_tools_of_what_was_asked_and_the_panels_instructions(
        self, signed_in, account, answering, fake_provider
    ):
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Hi."))

        frames(post_turn(signed_in, {"messages": [ask("Which invoices do I have?")]}))

        sent = model_requests(fake_provider)[0].body
        names = [tool["function"]["name"] for tool in sent["tools"]]
        assert names[0] == "hubs__business__list"
        assert "billing__invoice__list" in names
        assert "accounts__apikey__create" not in names
        system = sent["messages"][0]
        assert (
            system["role"] == "system"
            and "erplora.com" in system["content"]
            and "lena@example.com" in system["content"]
        )


class TestTheToolsOfErplora:
    def test_the_panels_model_is_offered_the_rate_and_hears_it_may_answer_it(self, signed_in, account, answering, fake_provider):
        """Its instructions turn down anything but ERPlora: the gateway's rules open what its own tools answer."""
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Hi."))

        frames(post_turn(signed_in, {"messages": [ask("How much is a dollar in euros?")]}))

        sent = model_requests(fake_provider)[0].body
        assert "currency_rate" in [tool["function"]["name"] for tool in sent["tools"]]
        assert "`currency_rate`" in sent["messages"][0]["content"]
        assert "erplora.com" in sent["messages"][0]["content"]

    def test_with_the_search_key_the_panels_model_is_offered_the_search_and_told_of_it(
        self, signed_in, account, answering, fake_provider, settings
    ):
        """Only the door whose answer the caller keeps goes without it (ASSISTANT-F13): the panel keeps none."""
        settings.BRAVE_SEARCH_API_KEY = "made-up-brave-key"
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Hi."))

        frames(post_turn(signed_in, {"messages": [ask("What does the new law say?")]}))

        sent = model_requests(fake_provider)[0].body
        assert "web_search" in [tool["function"]["name"] for tool in sent["tools"]]
        assert "`web_search`" in sent["messages"][0]["content"]

    def test_the_panel_shows_where_a_rate_comes_from(self, signed_in, account, answering, fake_provider, settings):
        settings.ASSISTANT_RATES_URL = f"{fake_provider.url}/v1/latest"
        fake_provider.reply("GET", "/v1/latest", json={"base": "USD", "date": "2026-11-04", "rates": {"EUR": 0.88755}})
        fake_provider.reply("POST", COMPLETIONS, sse=openai_tool_call("currency_rate", '{"from": "USD", "to": "EUR"}'))
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("1 USD is 0.89 EUR."))

        got = frames(post_turn(signed_in, {"messages": [ask("How much is a dollar in euros?")]}))

        said = "".join(frame["text"] for frame in got if frame["type"] == "text")
        assert said == "1 USD is 0.89 EUR.\n\nhttps://frankfurter.dev"
        assert got[-1]["type"] == "done" and got[-1]["web"] is False

    def test_the_panel_hears_that_an_answer_brought_pages_from_the_web(self, signed_in, account, answering, fake_provider, settings):
        """The browser keeps the mark with the answer and sends it back with a report of it (saas#287)."""
        settings.BRAVE_SEARCH_API_KEY = "made-up-brave-key"
        settings.ASSISTANT_SEARCH_URL = f"{fake_provider.url}/res/v1/web/search"
        page = {"url": "https://www.boe.es/ley", "title": "BOE", "description": "Ley de ejemplo"}
        fake_provider.reply("GET", "/res/v1/web/search", json={"type": "search", "web": {"type": "search", "results": [page]}})
        fake_provider.reply("POST", COMPLETIONS, sse=openai_tool_call("web_search", '{"query": "ley", "language": "es"}'))
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("La ley cambió: https://www.boe.es/ley"))

        got = frames(post_turn(signed_in, {"messages": [ask("¿Qué dice la ley nueva?")]}))

        assert got[-1]["type"] == "done" and got[-1]["web"] is True


class TestTheTurnWhereNothingIsSold:
    def test_the_model_hears_that_nothing_is_sold_here(self, signed_in, account, answering, fake_provider):
        """The app opens the account with ``?surface=account``, sticky in the session; the turn comes after it."""
        session = signed_in.session
        session["base.surface"] = "account"
        session.save()
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Hi."))

        frames(post_turn(signed_in, {"messages": [ask("Is this coupon good to pay less?")]}))

        system = model_requests(fake_provider)[0].body["messages"][0]["content"]
        assert "«To change your plan or add modules, go to erplora.com in your browser.»" in system

    def test_on_the_web_it_does_not(self, signed_in, account, answering, fake_provider):
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Hi."))

        frames(post_turn(signed_in, {"messages": [ask("Is this coupon good to pay less?")]}))

        system = model_requests(fake_provider)[0].body["messages"][0]["content"]
        assert "erplora.com in your browser" not in system


class TestAWrite:
    CREATE = {"call_id": "c1", "name": "hubs__business__create", "arguments": '{"name": "Sol Hair", "country": "ES"}'}

    def asked(self) -> list:
        return [
            ask("Create the business Sol Hair in Spain"),
            {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {
                        "id": "c1",
                        "type": "function",
                        "function": {"name": "hubs__business__create", "arguments": self.CREATE["arguments"]},
                    }
                ],
            },
        ]

    def test_creating_a_business_stops_at_its_card_that_asks_to_type_the_word(
        self, signed_in, account, answering, fake_provider
    ):
        got = frames(post_turn(signed_in, {"messages": self.asked(), "pending": [self.CREATE], "continuation": "tok"}))

        assert types(got) == ["confirm", "done"]
        card = got[0]["card"]
        assert (card["operation"], card["risk"], card["confirm_word"], card["blocked"]) == (
            "hubs.business.create",
            "high",
            "CONFIRM",
            False,
        )
        assert {"name": "name", "value": "Sol Hair"}.items() <= next(
            f for f in card["fields"] if f["name"] == "name"
        ).items()
        assert card["app_name"] == "Businesses"
        assert got[0]["call"] == self.CREATE
        assert got[1]["pending"] == [self.CREATE] and got[1]["continuation"] == "tok"
        assert not Hub.objects.filter(name="Sol Hair").exists()
        assert model_requests(fake_provider) == [] and used_by(account) == 0

    def test_a_read_and_a_write_of_one_answer_run_the_read_and_stop_at_the_writes_card(
        self, signed_in, account, answering, fake_provider
    ):
        listed = {"call_id": "c0", "name": "hubs__business__list", "arguments": "{}"}
        messages = self.asked()
        messages[-1]["tool_calls"].insert(0, {"id": "c0", "type": "function", "function": {"name": listed["name"], "arguments": "{}"}})

        got = frames(post_turn(signed_in, {"messages": messages, "pending": [listed, self.CREATE]}))

        assert types(got) == ["executed", "confirm", "done"]
        assert (got[0]["name"], got[1]["call"], got[2]["pending"]) == ("hubs.business.list", self.CREATE, [self.CREATE])
        assert [m["tool_call_id"] for m in got[2]["append"]] == ["c0"]
        assert model_requests(fake_provider) == [] and not Hub.objects.filter(name="Sol Hair").exists()

    def test_two_writes_of_one_answer_show_one_card_at_a_time_and_a_yes_runs_only_its_own(
        self, signed_in, account, answering, fake_provider
    ):
        hub = create_business(account, name="Bar Lena")
        renames = [
            {"call_id": call_id, "name": "hubs__business__update", "arguments": json.dumps({"id": str(hub.id), "name": name})}
            for call_id, name in (("c1", "Bar Nuevo"), ("c2", "Bar Final"))
        ]
        asked = [{"id": c["call_id"], "type": "function", "function": {"name": c["name"], "arguments": c["arguments"]}} for c in renames]
        messages = [ask("Rename Bar Lena to Bar Nuevo, then to Bar Final"), {"role": "assistant", "content": "", "tool_calls": asked}]

        first = frames(post_turn(signed_in, {"messages": messages, "pending": renames}))

        assert types(first) == ["confirm", "done"]
        assert (first[0]["call"], first[1]["pending"]) == (renames[0], renames)
        yes = {"call_id": "c1", "accepted": True}

        then = frames(post_turn(signed_in, {"messages": messages, "pending": first[1]["pending"], "decision": yes}))

        assert types(then) == ["executed", "confirm", "done"]
        assert (then[0]["call_id"], then[0]["outcome"], then[1]["call"]) == ("c1", "ok", renames[1])
        assert [m["tool_call_id"] for m in then[2]["append"]] == ["c1"] and then[2]["pending"] == [renames[1]]
        hub.refresh_from_db()
        assert hub.name == "Bar Nuevo" and model_requests(fake_provider) == []

    def test_it_runs_only_with_the_word_typed(self, signed_in, account, answering, fake_provider):
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Done: Sol Hair is ready."))
        decision = {"call_id": "c1", "accepted": True, "typed": " confirm "}

        got = frames(post_turn(signed_in, {"messages": self.asked(), "pending": [self.CREATE], "decision": decision}))

        assert types(got)[:2] == ["executed", "text"]
        assert (got[0]["name"], got[0]["outcome"]) == ("hubs.business.create", "ok")
        hub = Hub.objects.get(name="Sol Hair")
        assert HubMember.objects.filter(hub=hub, user=account, role=HubMember.Role.OWNER).exists()

    @pytest.mark.parametrize(
        "decision", [{"accepted": True, "typed": "yes"}, {"accepted": False}, {"accepted": True, "stop": True}]
    )
    def test_without_the_word_or_with_a_no_nothing_is_created(
        self, signed_in, account, answering, fake_provider, decision
    ):
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Nothing was done."))

        got = frames(
            post_turn(
                signed_in,
                {"messages": self.asked(), "pending": [self.CREATE], "decision": {"call_id": "c1", **decision}},
            )
        )

        assert got[0]["type"] == "executed" and got[0]["outcome"] == "cancelled"
        assert not Hub.objects.filter(name="Sol Hair").exists()

    def test_data_the_write_would_refuse_show_no_card_and_the_model_corrects_them_in_the_same_turn(
        self, signed_in, account, answering, fake_provider
    ):
        """Otherwise the card would say «country: España», the person would type CONFIRMAR, the write would be refused
        and a second card would come. The model hears the refusal before any card, within the same turn, and its
        corrected call is the only card the person answers."""
        spain = {"call_id": "call_1", "name": "hubs__business__create", "arguments": '{"name": "Sol Hair", "country": "España"}'}
        fake_provider.reply("POST", COMPLETIONS, sse=openai_tool_call("hubs__business__create", spain["arguments"]))
        fake_provider.reply("POST", COMPLETIONS, sse=openai_tool_call("hubs__business__create", self.CREATE["arguments"]))
        first = frames(post_turn(signed_in, {"messages": [ask("Create the business Sol Hair in Spain")]}))
        done = first[-1]
        assert done["pending"] == [spain]

        second = frames(
            post_turn(
                signed_in,
                {
                    "messages": [ask("Create the business Sol Hair in Spain"), *done["append"]],
                    "pending": done["pending"],
                    "continuation": done["continuation"],
                },
            )
        )

        assert "confirm" not in types(second)
        assert (second[0]["type"], second[0]["outcome"], second[0]["code"]) == ("executed", "error", "invalid_payload")
        refusal = json.loads(second[-1]["append"][0]["content"])["error"]
        assert set(refusal["fields"]) == {"country"}
        assert json.loads(second[-1]["pending"][0]["arguments"])["country"] == "ES"
        assert not Hub.objects.filter(name="Sol Hair").exists()
        assert len(model_requests(fake_provider)) == 2 and used_by(account) == 1

    def test_the_model_is_told_the_countries_a_business_may_be_in(self):
        country = assistant.tool_spec(get_operation("hubs.business.create"))["parameters"]["properties"]["country"]
        assert "ES" in country["enum"] and "FR" in country["enum"] and "US" not in country["enum"]
        assert "ISO 3166-1 alpha-2" in country["description"]

    def test_the_card_of_a_change_names_the_business_never_its_id(self, signed_in, account, answering, fake_provider):
        hub = create_business(account, name="Bar Lena")
        rename = {
            "call_id": "c2",
            "name": "hubs__business__update",
            "arguments": json.dumps({"id": str(hub.id), "name": "Bar Nuevo"}),
        }

        got = frames(post_turn(signed_in, {"messages": [ask("Rename Bar Lena to Bar Nuevo")], "pending": [rename]}))

        card = got[0]["card"]
        values = [field["value"] for field in card["fields"]]
        assert (card["risk"], card["confirm_word"]) == ("normal", "")
        assert "Bar Lena" in values and "Bar Nuevo" in values
        assert str(hub.id) not in json.dumps(card)

    @pytest.mark.parametrize(
        ("operation", "where"),
        [
            ("hubs.business.update", "Negocios"),
            ("billing.vat_check.run", "Facturación"),
            ("accounts.preferences.update", "Cuenta"),
            ("billing.plan.keep", "Tienda"),
        ],
    )
    def test_the_card_says_on_which_of_the_panels_screens_it_happens(self, account, operation, where):
        """Where a change happens is the panel's screen as its menu names it (ASSISTANT-F25, step 5)."""
        card = assistant.card(get_operation(operation), {}, ctx_for(account, "es"))

        assert card["app_name"] == where

    def test_a_tool_the_account_was_not_offered_never_runs(self, signed_in, account, answering, fake_provider):
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("I cannot."))
        secret_key = {
            "call_id": "c3",
            "name": "accounts__apikey__create",
            "arguments": '{"name": "x", "scopes": ["hubs.read"]}',
        }

        got = frames(post_turn(signed_in, {"messages": [ask("Make me an API key")], "pending": [secret_key]}))

        assert (got[0]["name"], got[0]["outcome"], got[0]["code"]) == (
            "accounts.apikey.create",
            "refused",
            "not_available",
        )
        assert not account.api_keys.exists()


class TestTheCardIsTheOnlyQuestion:
    """saas#193 (ASSISTANT-F25 step 5, HUBS-F01): a change is asked once, on its card. The real model sometimes wrote a
    summary and «do you confirm?» instead, or refused a business on its own from what it knows of the Free plan. So
    calling the tool has to be right every time: an account the write would refuse hears why before any card."""

    @pytest.mark.parametrize("sells", [True, False])
    def test_the_instructions_leave_the_question_to_the_card(self, sells):
        text = assistant.instructions(language="es", account=assistant.Account("Lena"), screens={}, sells=sells)

        rule = next(one for one in text.split("\n- ") if one.startswith("To change something"))
        said = " ".join(rule.split())

        assert "call its tool as soon as you have the data it needs" in said
        assert "never ask in your text whether to go ahead" in said
        assert "never write a summary of the change" in said
        assert "ask only for a datum its tool requires, that no tool gives and the person has not said" in said
        assert "never refuse a change yourself" in said
        assert "«not confirmed» or with an error, nothing changed" in said, "what it had to say about a refusal stays"
        assert "«not confirmed» is the person's answer and its card is gone" in said
        assert "do not tell them to confirm it" in said
        assert "do not call that tool again unless they ask anew" in said

    def test_the_model_is_told_the_tool_decides_whether_a_free_business_fits(self):
        description = assistant.tool_spec(get_operation("hubs.business.create"))["description"]

        assert "hubs.free_hub_limit" in description
        assert "Change the plan" in description

    def test_an_account_with_no_room_hears_why_before_any_card(self, signed_in, account, answering, fake_provider):
        create_business(account, name="Bar Lena")
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("You already have your free business."))

        got = frames(post_turn(signed_in, {"messages": TestAWrite().asked(), "pending": [TestAWrite.CREATE]}))

        assert "confirm" not in types(got)
        assert (got[0]["type"], got[0]["name"], got[0]["outcome"], got[0]["code"]) == (
            "executed",
            "hubs.business.create",
            "error",
            "hubs.free_hub_limit",
        )
        sent = model_requests(fake_provider)[-1].body["messages"]
        assert "hubs.free_hub_limit" in next(m["content"] for m in sent if m["role"] == "tool")
        assert not Hub.objects.filter(name="Sol Hair").exists()

    def test_an_account_with_room_gets_its_card_with_nothing_more_on_it(self, signed_in, account, answering):
        hub = create_business(account, name="Bar Lena")
        Subscription.objects.filter(hub=hub).update(plan=Plan.objects.get(slug="starter"))

        got = frames(post_turn(signed_in, {"messages": TestAWrite().asked(), "pending": [TestAWrite.CREATE]}))

        assert types(got) == ["confirm", "done"]
        assert got[0]["card"]["operation"] == "hubs.business.create"
        assert got[0]["card"]["preview"] == []


class TestANoIsAnAnswer:
    """saas#193, QA with the real model: at «Cancel», the model called the same write again and the person got a second
    card (2 of 14 runs), up to «too many steps». A no stands until the person writes again: the model cannot ask twice."""

    CREATE = TestAWrite.CREATE
    NO = {"role": "tool", "tool_call_id": "c1", "content": assistant_shared.error_content(NOT_CONFIRMED_CODE, "No.")}

    def asked_again(self) -> dict:
        """What the model sends after the person's no to ``c1``: the same write, in a call of its own."""
        return {"call_id": "c2", "name": self.CREATE["name"], "arguments": self.CREATE["arguments"]}

    def round_of(self, *calls: dict) -> dict:
        return {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {"id": call["call_id"], "type": "function", "function": {"name": call["name"], "arguments": call["arguments"]}}
                for call in calls
            ],
        }

    def test_the_model_hears_a_no_and_a_closed_card_never_a_wait(self, signed_in, account, answering, fake_provider):
        """After «Cancel» the real model answered «confirm it on the card» (3 of 4 runs of the Spanish probe): «Not
        confirmed by the person» reads as still waiting, and that card is no longer on the screen."""
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("All right, I did not create it."))

        frames(
            post_turn(
                signed_in,
                {
                    "messages": TestAWrite().asked(),
                    "pending": [self.CREATE],
                    "decision": {"call_id": "c1", "accepted": False},
                },
            )
        )

        heard = next(m["content"] for m in model_requests(fake_provider)[-1].body["messages"] if m.get("tool_call_id") == "c1")
        error = json.loads(heard)["error"]
        assert error["code"] == NOT_CONFIRMED_CODE
        said = error["message"]
        assert "said no" in said
        assert "card is closed" in said
        assert "nothing was done" in said
        assert not said.startswith("Not confirmed")
        assert "nothing left to confirm" not in said, "read as all confirmed: the model answered «Switched to dark mode»"

    def test_the_same_write_asked_again_after_a_no_shows_no_second_card(self, signed_in, account, answering, fake_provider):
        again = self.asked_again()
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("All right, I did not create it."))
        messages = [ask("Create Sol Hair"), self.round_of(self.CREATE), self.NO, self.round_of(again)]

        got = frames(post_turn(signed_in, {"messages": messages, "pending": [again]}))

        assert "confirm" not in types(got)
        assert not Hub.objects.filter(name="Sol Hair").exists()
        heard = next(m["content"] for m in model_requests(fake_provider)[-1].body["messages"] if m.get("tool_call_id") == "c2")
        assert json.loads(heard)["error"]["code"] == NOT_CONFIRMED_CODE

    def test_the_person_sees_their_no_once(self, signed_in, account, answering, fake_provider):
        """Under the answer stays what was done of each change: asking again changed nothing they answered."""
        again = self.asked_again()
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("All right."))
        messages = [ask("Create Sol Hair"), self.round_of(self.CREATE), self.NO, self.round_of(again)]

        got = frames(post_turn(signed_in, {"messages": messages, "pending": [again]}))

        assert "executed" not in types(got)

    def test_a_write_asked_with_other_data_is_the_same_no(self, signed_in, account, answering, fake_provider):
        again = {"call_id": "c2", "name": self.CREATE["name"], "arguments": '{"name": "Sol Hair", "country": "ES", "slug": "sol"}'}
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("All right."))
        messages = [ask("Create Sol Hair"), self.round_of(self.CREATE), self.NO, self.round_of(again)]

        assert "confirm" not in types(frames(post_turn(signed_in, {"messages": messages, "pending": [again]})))

    def test_a_new_message_of_the_person_asks_it_again(self, signed_in, account, answering, fake_provider):
        again = self.asked_again()
        messages = [
            ask("Create Sol Hair"),
            self.round_of(self.CREATE),
            self.NO,
            {"role": "assistant", "content": "All right, I did not create it."},
            ask("Yes, create it after all"),
            self.round_of(again),
        ]

        got = frames(post_turn(signed_in, {"messages": messages, "pending": [again]}))

        assert types(got) == ["confirm", "done"]
        assert got[0]["card"]["operation"] == "hubs.business.create"

    def test_another_write_of_the_same_round_still_gets_its_card(self, signed_in, account, answering, fake_provider):
        """Two businesses asked at once: a no to the first says nothing of the second, which nobody has answered."""
        second = {"call_id": "c2", "name": self.CREATE["name"], "arguments": '{"name": "Luna", "country": "ES"}'}
        third = {"call_id": "c3", "name": self.CREATE["name"], "arguments": '{"name": "Mar", "country": "ES"}'}
        messages = [ask("Create Sol Hair, Luna and Mar"), self.round_of(self.CREATE, second, third), self.NO]

        got = frames(post_turn(signed_in, {"messages": messages, "pending": [third]}))

        assert types(got) == ["confirm", "done"]
        assert got[0]["call"] == third

    def test_a_no_to_one_write_leaves_another_write_free(self, signed_in, account, answering, fake_provider):
        other = {"call_id": "c2", "name": "accounts__preferences__update", "arguments": '{"language": "es"}'}
        messages = [ask("Create Sol Hair, or set my language"), self.round_of(self.CREATE), self.NO, self.round_of(other)]

        got = frames(post_turn(signed_in, {"messages": messages, "pending": [other]}))

        assert got[0]["type"] == "confirm"
        assert got[0]["card"]["operation"] == "accounts.preferences.update"

    @pytest.mark.parametrize(
        "broken",
        [
            {"role": "assistant", "tool_calls": "nonsense"},
            {"role": "assistant", "tool_calls": 7},
            {"role": "assistant", "tool_calls": ["nonsense"]},
            {"role": "assistant", "tool_calls": [{"id": "c1"}]},
            {"role": "assistant", "tool_calls": [{"id": "c1", "function": "nonsense"}]},
            {"role": "tool", "tool_call_id": ["c1"], "content": NOT_CONFIRMED_CODE},
        ],
    )
    def test_a_conversation_it_cannot_read_is_no_no(self, signed_in, account, answering, fake_provider, broken):
        """The browser keeps the conversation: a shape it does not expect is not a 500 and not a no."""
        again = self.asked_again()
        messages = [ask("Create Sol Hair"), broken, self.NO, self.round_of(again)]

        got = frames(post_turn(signed_in, {"messages": messages, "pending": [again]}))

        assert types(got) == ["confirm", "done"]


class ListedIn(Schema):
    """A write that sends lists: days (each said in words on its card) and codes nobody names (sent as they are)."""

    starts: list[datetime]
    codes: list[str]


#: No write of the panel sends a list today (saas#181): this one, test-only, is the shape of the first that will.
LISTED = Operation(
    name="hubs.business.settle",
    kind="command",
    permission="hubs.manage",
    input=ListedIn,
    output=ListedIn,
    expose_api=False,
    ai={"description": "Books a business on several days."},
    fn=lambda ctx, data: data,
)


class TestTheCardOfAList:
    """saas#181 · ASSISTANT-F25 step 5: the card of a write says its data by name. A list whose every item the server
    said in words carries ``named`` (``live.assistant.NAMED``) and the shared card says its items; the turn's schema
    had no place for it, so it was lost on its way out and the card said «2 items»."""

    CALL = {
        "call_id": "c4",
        "name": "hubs__business__settle",
        "arguments": json.dumps(
            {"starts": ["2026-11-02T09:00:00Z", "2026-11-09T09:00:00Z"], "codes": ["sale.sale.create"]}
        ),
    }

    def test_a_list_said_item_by_item_reaches_the_card_marked_named_and_one_of_codes_does_not(
        self, signed_in, account, answering, fake_provider, monkeypatch
    ):
        monkeypatch.setitem(registry, LISTED.name, LISTED)

        got = frames(post_turn(signed_in, {"messages": [ask("Book my business on two days")], "pending": [self.CALL]}))

        assert types(got) == ["confirm", "done"]
        assert [(field["name"], field["kind"], field.get("named")) for field in got[0]["card"]["fields"]] == [
            ("starts", "list", True),
            ("codes", "list", False),
        ]

    def test_nothing_the_card_says_of_a_datum_is_lost_on_its_way_out(
        self, signed_in, account, answering, fake_provider, monkeypatch
    ):
        """Every mark ``live`` puts on a datum of the card reaches the screen: the turn's schema drops none."""
        monkeypatch.setitem(registry, LISTED.name, LISTED)
        said = assistant.card(LISTED, json.loads(self.CALL["arguments"]), ctx_for(account))

        got = frames(post_turn(signed_in, {"messages": [ask("Book my business on two days")], "pending": [self.CALL]}))

        streamed = got[0]["card"]["fields"]
        assert [field["name"] for field in streamed] == [field["name"] for field in said["fields"]]
        lost = [
            {key: value for key, value in sent.items() if shown.get(key) != value}
            for sent, shown in zip(said["fields"], streamed, strict=True)
        ]
        assert lost == [{}, {}]


class TestWhatStopsATurn:
    def test_a_spent_month_is_the_first_frame_and_the_model_is_not_called(
        self, signed_in, account, answering, fake_provider
    ):
        AssistantUsage.objects.create(user=account, month=queries.usage.month_of(timezone.now()), messages=30)

        got = frames(post_turn(signed_in, {"messages": [ask("Hello")]}))

        assert types(got) == ["error", "done"]
        assert got[0] == {
            "type": "error",
            "code": "assistant.quota_exceeded",
            "used": 30,
            "limit": 30,
            "resets_at": queries.usage.resets_at(queries.usage.month_of(timezone.now())).isoformat(),
            "demo": False,
        }
        assert got[1] == {"type": "done", "append": [], "pending": [], "continuation": None, "web": False}
        assert model_requests(fake_provider) == []

    def test_the_budget_of_turns_is_the_accounts(self, signed_in, account, answering, fake_provider, settings):
        settings.ASSISTANT_TURN_RATELIMIT = "1/h"
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Hi."))
        frames(post_turn(signed_in, {"messages": [ask("Hello")]}))

        got = frames(post_turn(signed_in, {"messages": [ask("Hello again")]}))

        assert got[0]["type"] == "error" and got[0]["code"] == "assistant.rate_limited"
        assert got[0]["retry_after"] > 0
        assert len(model_requests(fake_provider)) == 1 and used_by(account) == 1

    def test_without_a_model_that_answers_it_is_unavailable_and_nothing_counted(self, signed_in, account, provider):
        got = frames(post_turn(signed_in, {"messages": [ask("Hello")]}))

        assert got[0] == {"type": "error", "code": "assistant.unavailable", "retriable": True}
        assert used_by(account) == 0

    def test_a_failure_of_the_provider_gives_the_message_back(self, signed_in, account, answering, fake_provider):
        fake_provider.reply("POST", COMPLETIONS, status=400, json={"error": {"message": "bad"}})

        got = frames(post_turn(signed_in, {"messages": [ask("Hello")]}))

        assert {"type": "error", "code": "assistant.provider_failed", "retriable": False} in got
        assert got[-1] == {"type": "done", "append": [], "pending": [], "continuation": None, "web": False, "sources": []}
        assert used_by(account) == 0

    def test_too_many_rounds_of_tools_stop_before_the_model(self, signed_in, account, answering, fake_provider):
        got = frames(post_turn(signed_in, {"messages": [ask("Loop"), *tool_rounds(20)]}))

        assert types(got) == ["error", "done"]
        assert got[0] == {"type": "error", "code": "assistant.too_many_steps"}
        assert model_requests(fake_provider) == []

    def test_a_question_gets_twenty_rounds_of_tools_and_no_more(self, signed_in, account, answering, fake_provider):
        """The twenty rounds the WORKBOOK promises, as many as the Hub's assistant: after nineteen the model still
        answers; the twentieth stops (above). A read and a change for each day of the week take eight."""
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Here."))

        got = frames(post_turn(signed_in, {"messages": [ask("Loop"), *tool_rounds(19)]}))

        assert types(got) == ["text", "usage", "done"]
        assert len(model_requests(fake_provider)) == 1

    def test_without_a_session_it_is_the_envelopes_401(self, client):
        response = post_turn(client, {"messages": [ask("Hello")]})

        assert response.status_code == 401
        assert response.json()["error"]["code"] == "unauthorized"

    def test_a_turn_larger_than_djangos_ceiling_reaches_the_assistant(
        self, signed_in, account, answering, fake_provider, settings
    ):
        settings.DATA_UPLOAD_MAX_MEMORY_SIZE = 1000
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Read."))

        response = post_turn(signed_in, {"messages": [ask("x" * 5000)]})

        assert response.status_code == 200
        assert response["Content-Type"].startswith("text/event-stream")
        assert types(frames(response)) == ["text", "usage", "done"]
