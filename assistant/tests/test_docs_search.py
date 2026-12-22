"""The panel's assistant searches ERPlora's documentation (``assistant.docs.search``): a tool of every account
(``assistant.ask``), for how-to questions.

The search is Postgres's full-text search over the excerpts ``index_docs`` keeps: each excerpt is read with the
dictionary of its language (Spanish or English, so «invito» finds «Invitar»), and an excerpt that shares any word of
the question is found, the ones sharing more words, or sharing them in their headings, first. Only the question's
words are read, never a search syntax. In the person's language; when fewer than three excerpts of it answer, the
English ones join after them. At most 12, whatever is asked; each with its headings, to cite it by. No provider is
called: the search works with none configured.
"""

import dataclasses
import json

import pytest
from live.assistant import tool_name
from live.errors import PermissionDenied
from live.operations import AI, get

from assistant import queries
from assistant.queries.docs import docs_language
from assistant.schemas import DocsSearchIn
from assistant.tests.conftest import (  # noqa: F401 - the gateway's fixtures
    answering,
    fake_provider,
    openai_answer,
    openai_tool_call,
    provider,
)
from assistant.tests.doors import frames
from assistant.tests.excerpts import excerpt
from base import assistant, assistant_instructions
from hubs.tests.conftest import ctx_for, make_user, plans  # noqa: F401 - shared fixtures

pytestmark = pytest.mark.django_db

COMPLETIONS = "/v1/chat/completions"


@pytest.fixture
def account(make_user, plans):
    return make_user("lena@example.com", first_name="Lena", language="es")


def search(account, query="¿Cómo invito a alguien a mi negocio?", language="es", **extra):
    return queries.docs.docs_search(ctx_for(account, language), DocsSearchIn(query=query, **extra)).results


def texts(results) -> list[str]:
    return [result.text for result in results]


class TestTheSearch:
    def test_the_excerpts_that_answer_come_with_the_headings_to_cite_them_by(self, account):
        excerpt("es", "Pulsa «Invitar» y escribe su correo.", source="workbook", path="hubs/WORKBOOK.md", heading="Negocios > Invitar")
        excerpt("es", "Cambia la contraseña en Cuenta.", heading="Cuenta > Contraseña")

        [found] = search(account)

        assert (found.heading, found.lang) == ("Negocios > Invitar", "es")
        assert found.text == "Pulsa «Invitar» y escribe su correo."
        assert 0 < found.score < 1

    def test_any_word_of_the_question_finds_an_excerpt(self, account):
        excerpt("es", "Arrastra cada panel a su sitio.", heading="Paneles")

        results = search(account, query="¿Dónde se cambia el orden de los paneles del Inicio?")

        assert texts(results) == ["Arrastra cada panel a su sitio."]

    def test_the_excerpts_that_share_more_words_come_first(self, account):
        excerpt("es", "El Inicio enseña las ventas del día.", heading="Inicio")
        excerpt("es", "Arrastra los paneles del Inicio para cambiar su orden.", heading="Inicio > Paneles")

        results = search(account, query="¿Dónde se cambia el orden de los paneles del Inicio?")

        assert texts(results) == ["Arrastra los paneles del Inicio para cambiar su orden.", "El Inicio enseña las ventas del día."]
        assert results[0].score > results[1].score

    def test_a_word_in_the_headings_weighs_more_than_in_the_text(self, account):
        # The shorter excerpt has the word in its text: without the weight of the headings it would come first.
        excerpt("es", "Impresoras.", heading="Ajustes")
        excerpt("es", "Se añaden desde la pantalla de Ajustes del negocio.", heading="Impresoras")

        results = search(account, query="impresoras")

        assert [result.heading for result in results] == ["Impresoras", "Ajustes"]

    def test_a_long_excerpt_does_not_win_by_repeating_a_word(self, account):
        excerpt("es", "Abre la caja.", heading="Abrir")
        excerpt("es", " ".join(f"La caja número {number} y la caja de reserva." for number in range(30)), heading="Listado")

        results = search(account, query="caja")

        assert [result.heading for result in results] == ["Abrir", "Listado"]

    def test_each_language_finds_the_other_forms_of_its_words(self, account):
        excerpt("es", "Configuración de las impresoras.", heading="Ajustes")
        excerpt("en", "Opening the registers.", heading="Cash")

        assert texts(search(account, query="¿Cómo configuro la impresora?")) == ["Configuración de las impresoras."]
        assert texts(search(account, query="How do I open a register?", language="en")) == ["Opening the registers."]

    @pytest.mark.parametrize("query", ['-caja "cerrar', "caja OR -caja", "(caja) & !caja | <->"])
    def test_only_the_words_of_the_question_are_read_never_a_search_syntax(self, account, query):
        excerpt("es", "Abre la caja.", heading="Caja")

        assert texts(search(account, query=query)) == ["Abre la caja."]

    def test_a_question_of_words_that_say_nothing_finds_nothing(self, account):
        excerpt("es", "Y eso es de ella.", heading="Nada")

        assert search(account, query="¿Y eso es de ella?") == []

    def test_only_the_persons_language_while_three_of_it_answer(self, account):
        for number in range(3):
            excerpt("es", f"Abre la caja, paso {number}.", heading=f"Caja {number}")
        excerpt("en", "The «Caja» app opens the register.", heading="Cash")

        results = search(account, query="¿Cómo abro la caja?")

        assert {result.lang for result in results} == {"es"}
        assert len(results) == 3

    def test_with_fewer_than_three_the_english_join_after_them(self, account):
        excerpt("es", "Conecta WhatsApp desde la bandeja.", heading="WhatsApp")
        excerpt("en", "Connect WhatsApp from the inbox.", heading="WhatsApp")
        excerpt("en", "WhatsApp templates need Meta's approval.", heading="WhatsApp > Templates")
        excerpt("en", "Open the register.", heading="Cash")

        results = search(account, query="¿Cómo conecto WhatsApp?")

        assert [result.lang for result in results] == ["es", "en", "en"]
        assert texts(results)[0] == "Conecta WhatsApp desde la bandeja."

    def test_english_is_read_in_english_alone(self, account):
        excerpt("es", "Abre la caja (register).", heading="Caja")
        excerpt("en", "Open the register.", heading="Cash")

        assert texts(search(account, query="How do I open the register?", language="en")) == ["Open the register."]

    def test_a_language_without_documentation_reads_english(self, account):
        excerpt("es", "Abre la caja (register).", heading="Caja")
        excerpt("en", "Open the register.", heading="Cash")

        assert texts(search(account, query="Comment ouvrir le register ?", language="fr")) == ["Open the register."]

    def test_eight_excerpts_unless_asked_and_never_more_than_twelve(self, account):
        for number in range(20):
            excerpt("es", f"Paso {number} de la caja.", heading=f"Caja {number}")

        assert len(search(account, query="caja")) == 8
        assert len(search(account, query="caja", limit=3)) == 3
        assert len(search(account, query="caja", limit=50)) == 12

    def test_an_empty_index_finds_nothing(self, account):
        assert search(account) == []


class TestTheLanguageOfTheDocumentation:
    @pytest.mark.parametrize("language", ["es", "es-ES", "es_ES", " ES ", "es-419"])
    def test_any_spanish_reads_the_spanish_documentation(self, language):
        assert docs_language(language) == "es"

    @pytest.mark.parametrize("language", ["en", "en-US", "fr", "ca-ES", "eu_ES", ""])
    def test_any_other_language_reads_the_english_one(self, language):
        assert docs_language(language) == "en"


class TestItNeedsNoProvider:
    def test_it_searches_with_no_provider_at_all(self, account):
        excerpt("es", "Invita desde la ficha del negocio.", heading="Negocios > Invitar")

        assert texts(search(account)) == ["Invita desde la ficha del negocio."]

    def test_nor_calls_the_one_there_is(self, account, answering, fake_provider):
        excerpt("es", "Invita desde la ficha del negocio.", heading="Negocios > Invitar")

        search(account)

        assert fake_provider.requests == []


class TestWhereNothingIsSold:
    """The account the app opens sells nothing: the documentation is not a side door to how to
    pay, what a plan costs or the store. The rest of the documentation is still read."""

    QUESTION = "¿Qué hace ERPlora?"

    def unsold(self, account, rf, language="es"):
        request = rf.post("/api/assistant/turn")
        request.session = {"base.surface": "account"}
        return dataclasses.replace(ctx_for(account, language), request=request)

    @pytest.fixture
    def everything(self):
        excerpt("es", "Plan Starter de ERPlora, 19 € al mes.", source="plans", path="plans", heading="Planes")
        for app in ("billing", "apps", "public"):
            excerpt("es", f"Lo que vende ERPlora en {app}.", source="workbook", path=f"{app}/WORKBOOK.md", heading=app)
        excerpt("en", "What ERPlora's billing sells.", source="workbook", path="billing/WORKBOOK.en.md", heading="billing")
        excerpt("es", "Invita a alguien a ERPlora.", source="workbook", path="hubs/WORKBOOK.md", heading="Invitar")
        excerpt("es", "Tu cuenta de ERPlora.", source="workbook", path="accounts/WORKBOOK.md", heading="Cuenta")
        excerpt("es", "Instala la app de ERPlora.", source="help", heading="Instalar")
        excerpt("es", "Abre la caja de ERPlora.", source="app_doc", path="app_doc:cash", heading="Caja")

    def test_what_only_sells_is_not_found(self, account, rf, everything):
        results = queries.docs.docs_search(self.unsold(account, rf), DocsSearchIn(query=self.QUESTION, limit=12)).results

        assert sorted(texts(results)) == [
            "Abre la caja de ERPlora.",
            "Instala la app de ERPlora.",
            "Invita a alguien a ERPlora.",
            "Tu cuenta de ERPlora.",
        ]

    def test_nor_in_english(self, account, rf, everything):
        excerpt("en", "Open ERPlora's register.", source="app_doc", path="app_doc:cash", heading="Register")

        results = queries.docs.docs_search(
            self.unsold(account, rf, "en"), DocsSearchIn(query="What does ERPlora do?", limit=12)
        ).results

        assert texts(results) == ["Open ERPlora's register."]

    def test_nor_when_the_english_join_a_spanish_search(self, account, rf):
        excerpt("es", "ERPlora lejos.", source="help", heading="Lejos")
        excerpt("en", "What ERPlora's billing sells.", source="workbook", path="billing/WORKBOOK.en.md", heading="billing")
        excerpt("en", "ERPlora's Starter plan.", source="plans", path="plans", heading="Plans")
        excerpt("en", "Open ERPlora's register.", source="app_doc", path="app_doc:cash", heading="Register")

        results = queries.docs.docs_search(self.unsold(account, rf), DocsSearchIn(query=self.QUESTION, limit=12)).results

        assert sorted(texts(results)) == ["ERPlora lejos.", "Open ERPlora's register."]

    def test_the_manuals_left_out_are_named_as_the_index_names_them(self, settings):
        """So that renaming a manual or how the index names them does not bring its excerpts back."""
        from pathlib import Path

        from assistant import knowledge

        indexed = {chunk.path for chunk in knowledge.workbook_chunks(Path(settings.BASE_DIR))}

        assert set(queries.docs.SELLING_WORKBOOKS) <= indexed

    def test_on_the_web_everything_is_found(self, account, everything):
        results = search(account, query=self.QUESTION, limit=12)

        assert len(results) == 8
        assert {"Planes", "billing", "apps", "public"} <= {result.heading for result in results}

    def test_the_hubs_search_has_no_surface(self, account, rf, everything):
        """A context without a session (the signed door of the Hub) is not the app's account."""
        request = rf.post("/internal/assistant/docs/search")
        ctx = dataclasses.replace(ctx_for(account, "es"), request=request)

        results = queries.docs.docs_search(ctx, DocsSearchIn(query=self.QUESTION, limit=12)).results

        assert "Planes" in {result.heading for result in results}


class TestWhatItRefuses:
    def test_without_the_permission_to_ask_nothing(self, account):
        with pytest.raises(PermissionDenied):
            queries.docs.docs_search(dataclasses.replace(ctx_for(account), permissions=frozenset()), DocsSearchIn(query="x"))

    @pytest.mark.parametrize("query", ["", "   ", "x" * 501])
    def test_a_question_that_is_empty_or_too_long_is_refused(self, query):
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            DocsSearchIn(query=query)


class TestTheTool:
    def test_it_is_a_tool_of_the_assistant_with_its_description(self):
        op = get("assistant.docs.search")

        assert isinstance(op.ai_spec(), AI)
        assert op.ai_spec().description.startswith("Searches ERPlora's help, the documentation of its apps and the plans")
        assert (op.kind, op.permission) == ("query", "assistant.ask")

    def test_it_tells_the_model_to_search_with_key_words_and_try_others(self):
        description = get("assistant.docs.search").ai_spec().description

        assert "key words" in description
        assert "other words" in description

    @pytest.mark.parametrize(
        "language, asked",
        [
            # A how-to question shares no word with the tool's own: without being always at hand, it would be left out.
            ("es", "¿Cómo invito a alguien a mi negocio?"),
            ("en", "change my billing address and cancel my plan and see the invoices of my businesses"),
        ],
    )
    def test_every_account_is_offered_it_whatever_it_asks(self, account, language, asked):
        tools = assistant.catalog(ctx_for(account, language))
        offered = [op.name for op in assistant.relevant(tools, [asked], language)]

        assert "assistant.docs.search" in tools
        assert offered[:2] == ["hubs.business.list", "assistant.docs.search"]

    def test_the_model_never_reads_the_file_an_excerpt_is_kept_from(self, account):
        """It cited the panel's manual by it: «Fuente: Workbook del panel»."""
        excerpt("es", "Pulsa «Invitar».", source="workbook", path="hubs/WORKBOOK.md", heading="Negocios > Invitar")

        told = assistant.shared.run_tool(ctx_for(account, "es"), get("assistant.docs.search"), '{"query": "invitar"}')

        [result] = json.loads(told.content)["results"]
        assert sorted(result) == ["heading", "lang", "score", "text"]
        assert "workbook" not in told.content.lower()

    def test_the_instructions_ask_to_cite_an_excerpt_by_its_headings(self, account):
        text = assistant_instructions.instructions(language="en", account=assistant.Account("Lena"), screens={}, docs=True)

        assert "cite the excerpts you used by the titles in their `heading`." in text

    def test_the_instructions_name_it_as_the_gateway_calls_it(self, account):
        text = assistant_instructions.instructions(language="en", account=assistant.Account("Lena"), screens={}, docs=True)

        assert f"`{tool_name('assistant.docs.search')}`" in text
        assert tool_name("assistant.docs.search") == "assistant__docs__search"

    def test_the_model_reads_the_excerpts_through_the_panels_turn(self, client, account, answering, fake_provider):
        excerpt("es", "Invita desde la ficha del negocio.", heading="Negocios > Invitar")
        fake_provider.reply("POST", COMPLETIONS, sse=openai_tool_call("assistant__docs__search", '{"query": "¿Cómo invito?"}'))
        fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Desde la ficha del negocio."))
        client.force_login(account)
        question = {"role": "user", "content": "¿Cómo invito a alguien?"}

        first = frames(post_turn(client, {"messages": [question]}))
        done = first[-1]
        model_asked = [seen.body for seen in fake_provider.requests if seen.path == COMPLETIONS][0]
        second = frames(
            post_turn(
                client,
                {"messages": [question, *done["append"]], "pending": done["pending"], "continuation": done["continuation"]},
            )
        )

        assert "assistant__docs__search" in [tool["function"]["name"] for tool in model_asked["tools"]]
        assert "`assistant__docs__search`" in model_asked["messages"][0]["content"]
        executed = second[0]
        assert (executed["type"], executed["name"], executed["outcome"]) == ("executed", "assistant.docs.search", "ok")
        # Done on no screen of the panel: its receipt names the help, never «Cuenta».
        assert (executed["screen"], executed["app_name"]) == ("", "Ayuda")
        answered = [seen.body for seen in fake_provider.requests if seen.path == COMPLETIONS][1]["messages"]
        assert any(message["role"] == "tool" and "Invita desde la ficha del negocio." in message["content"] for message in answered)
        assert [seen.path for seen in fake_provider.requests] == [COMPLETIONS, COMPLETIONS]


def post_turn(client, body: dict):
    return client.post("/api/assistant/turn", json.dumps(body), content_type="application/json", HTTP_HOST="localhost:8001")
