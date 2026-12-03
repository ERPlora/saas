"""The panel's assistant searches ERPlora's documentation (``assistant.docs.search``): a tool of every account
(``assistant.ask``), for how-to questions.

The question is embedded by the services' provider before the search runs and outside any transaction
(``queries.docs.prepare_questions``, which the panel's turn calls for every search the model asked for, so no connection
waits on the provider inside a transaction), cached a day by the hash of the question as it was asked (spaces and case
aside); the search itself never calls the provider. The excerpts of ``index_docs`` come back nearest first by the
cosine of their fingerprints, in the person's language; when fewer than three of them are close (a distance under ``CLOSE``), the English ones join.
At most 12, whatever is asked; each with where it comes from, to cite it. Without the provider: 409
``assistant.provider_not_configured`` (the model says the documentation is not available). The provider is the
local fake.
"""

import dataclasses
import json

import pytest
from django.core.cache import cache
from django.db import connection, transaction
from django.utils import timezone
from live.assistant import tool_name
from live.errors import OperationError, PermissionDenied
from live.operations import AI, get

from assistant import queries
from assistant.media import EMBEDDING_MODEL
from assistant.models import EMBEDDING_DIMENSIONS, DocChunk, content_hash
from assistant.schemas import DocsSearchIn
from assistant.tests.conftest import (  # noqa: F401 - the gateway's fixtures
    answering,
    fake_provider,
    openai_answer,
    openai_tool_call,
    provider,
)
from assistant.tests.doors import frames
from base import assistant, assistant_instructions
from hubs.tests.conftest import ctx_for, make_user, plans  # noqa: F401 - shared fixtures

pytestmark = pytest.mark.django_db

EMBEDDINGS = "/v1/embeddings"
COMPLETIONS = "/v1/chat/completions"


def axis(*weights: float) -> list[float]:
    """A fingerprint pointing along the first axes with ``weights`` (the rest near zero)."""
    vector = [0.0001] * EMBEDDING_DIMENSIONS
    for index, weight in enumerate(weights):
        vector[index] = weight
    return vector


#: The question points along the first axis; an excerpt along it is the same meaning (distance 0).
QUESTION = axis(1.0)
SAME = axis(1.0)
NEAR = axis(1.0, 0.5)  # distance ≈ 0.106
FAR = axis(0.0, 1.0)  # distance ≈ 1


def answer_with(vector):
    def answer(body):
        data = [{"object": "embedding", "index": index, "embedding": vector} for index in range(len(body["input"]))]
        return {"object": "list", "data": data, "model": EMBEDDING_MODEL, "usage": {"prompt_tokens": 5, "total_tokens": 5}}

    return answer


@pytest.fixture(autouse=True)
def empty_cache():
    cache.clear()


@pytest.fixture
def embedder(answering, fake_provider):
    fake_provider.reply("POST", EMBEDDINGS, always=True, answer=answer_with(QUESTION))
    return fake_provider


@pytest.fixture
def account(make_user, plans):
    return make_user("lena@example.com", first_name="Lena", language="es")


def excerpt(lang: str, text: str, embedding, *, source="help", path=None, heading="FAQ") -> DocChunk:
    path = path or f"docs/{lang}/help/05-faq.md"
    return DocChunk.objects.create(
        source=source,
        path=path,
        lang=lang,
        heading=heading,
        text=text,
        content_hash=content_hash(source, path, lang, heading, text),
        embedding=embedding,
        indexed_at=timezone.now(),
    )


def prepare(*questions: str) -> None:
    from asgiref.sync import async_to_sync

    async_to_sync(queries.docs.prepare_questions)(list(questions))


def search(account, query="¿Cómo invito a alguien a mi negocio?", language="es", *, prepared=True, **extra):
    """The search as the panel's turn runs it: the question's fingerprint first, outside the operation."""
    if prepared:
        prepare(query)
    return queries.docs.docs_search(ctx_for(account, language), DocsSearchIn(query=query, **extra)).results


def texts(results) -> list[str]:
    return [result.text for result in results]


def embedding_calls(fake_provider) -> list:
    return [seen for seen in fake_provider.requests if seen.path == EMBEDDINGS]


class TestTheSearch:
    def test_the_nearest_excerpts_come_first_with_where_they_come_from(self, account, embedder):
        excerpt("es", "Invita desde la ficha del negocio.", NEAR, heading="Negocios > Invitar")
        excerpt("es", "Pulsa «Invitar».", SAME, source="workbook", path="hubs/WORKBOOK.md", heading="Negocios > HUBS-F05")
        excerpt("es", "Cambia la contraseña en Cuenta.", FAR)

        results = search(account)

        assert texts(results) == ["Pulsa «Invitar».", "Invita desde la ficha del negocio.", "Cambia la contraseña en Cuenta."]
        first = results[0]
        assert (first.source, first.path, first.heading, first.lang) == ("workbook", "hubs/WORKBOOK.md", "Negocios > HUBS-F05", "es")
        assert first.score == pytest.approx(1.0, abs=1e-3)
        assert results[1].score == pytest.approx(0.894, abs=1e-3)
        assert results[2].score < 0.01

    def test_the_question_is_embedded_as_asked(self, account, embedder):
        search(account, query="  ¿Cómo invito a alguien?  ")

        [call] = embedding_calls(embedder)
        assert call.body == {"model": EMBEDDING_MODEL, "input": ["¿Cómo invito a alguien?"]}

    def test_only_the_persons_language_while_enough_of_it_is_close(self, account, embedder):
        for number in range(3):
            excerpt("es", f"Respuesta {number}.", NEAR, heading=f"FAQ {number}")
        excerpt("en", "Answer.", SAME)

        results = search(account)

        assert {result.lang for result in results} == {"es"}
        assert len(results) == 3

    def test_with_fewer_than_three_close_ones_the_english_join(self, account, embedder):
        excerpt("es", "Respuesta cercana.", NEAR)
        excerpt("es", "Respuesta lejana.", FAR, heading="Otra")
        excerpt("en", "The answer.", SAME)
        excerpt("en", "Another answer.", NEAR, heading="Other")

        results = search(account)

        assert texts(results) == ["The answer.", "Respuesta cercana.", "Another answer.", "Respuesta lejana."]
        assert [result.lang for result in results] == ["en", "es", "en", "es"]

    def test_english_is_read_in_english_alone(self, account, embedder):
        excerpt("es", "Respuesta.", SAME)
        excerpt("en", "Answer.", NEAR)

        assert texts(search(account, query="How do I invite someone?", language="en")) == ["Answer."]

    def test_a_language_without_documentation_reads_english(self, account, embedder):
        excerpt("es", "Respuesta.", SAME)
        excerpt("en", "Answer.", NEAR)

        assert texts(search(account, query="Comment inviter ?", language="fr")) == ["Answer."]

    def test_eight_excerpts_unless_asked_and_never_more_than_twelve(self, account, embedder):
        for number in range(20):
            excerpt("es", f"Respuesta {number}.", NEAR, heading=f"FAQ {number}")

        assert len(search(account)) == 8
        assert len(search(account, limit=3)) == 3
        assert len(search(account, limit=50)) == 12

    def test_an_empty_index_finds_nothing(self, account, embedder):
        assert search(account) == []


class Abandoned(Exception):
    """What undoes a batch of excerpts, leaving them dead in the index."""


def through_any_index() -> None:
    """Make this transaction's searches read an index if there is one, as they would once a table has its statistics:
    without them the planner reads a table this small in order, and nothing is ever lost. So an approximate index
    brought back fails these tests every time, not only when the statistics happen to favour it."""
    with connection.cursor() as cursor:
        cursor.execute("SET LOCAL enable_seqscan = off")


def around_the_question(count: int) -> list[list[float]]:
    """``count`` different fingerprints close to the question, closer than ``FAR`` and each with its own index node."""
    return [axis(1.0, 0.001 * number) for number in range(1, count + 1)]


class TestTheIndexLosesNothing:
    """An approximate index loses excerpts that exist, so the table has none. HNSW hands over its 40 nearest rows and
    only then filters them by language (the first two cases, with every row alive: production); and rows left dead with
    the same few fingerprints leave live ones out of its graph (the third: run 41600831045 lost one of three)."""

    def test_english_excerpts_are_found_behind_the_nearer_spanish_ones(self, account, embedder):
        """No dead row here: every excerpt is alive, as in production, where both languages share the index."""
        for number, vector in enumerate(around_the_question(60)):
            excerpt("es", f"Texto {number} cerca de la pregunta.", vector, heading=f"Cerca {number}")
        for number in range(3):
            excerpt("en", f"Text {number} further away.", axis(0.2, 1.0, 0.1 * number), heading=f"Further {number}")
        through_any_index()

        results = search(account, query="How do I open the register?", language="en")

        assert sorted(result.heading for result in results) == ["Further 0", "Further 1", "Further 2"]

    def test_a_person_reads_their_language_when_it_is_close_behind_nearer_english_ones(self, account, embedder):
        """Spanish that is close enough stays alone: losing it behind the English would answer in the wrong language."""
        for number, vector in enumerate(around_the_question(60)):
            excerpt("en", f"Text {number} near the question.", vector, heading=f"Near {number}")
        for number in range(3):
            excerpt("es", f"Texto {number} también cerca.", axis(1.0, 0.5 + 0.01 * number), heading=f"Cerca {number}")
        through_any_index()

        results = search(account)

        assert [(result.heading, result.lang) for result in results] == [
            ("Cerca 0", "es"),
            ("Cerca 1", "es"),
            ("Cerca 2", "es"),
        ]

    def test_rows_of_an_undone_batch_take_no_place_from_the_live_ones(self, account, embedder):
        """A rolled back or deleted row stays in the index until the next vacuum: what ``index_docs --full`` leaves, and
        every test of this suite."""
        with pytest.raises(Abandoned), transaction.atomic():
            for number, vector in enumerate(around_the_question(60)):
                excerpt("es", f"Texto {number} deshecho.", vector, heading=f"Deshecho {number}")
            raise Abandoned
        excerpt("es", "Abre la caja.", SAME, heading="Same")
        excerpt("es", "Cierra la caja.", NEAR, heading="Near")
        excerpt("es", "Los clientes.", FAR, heading="Far")
        through_any_index()

        results = search(account)

        assert [result.heading for result in results] == ["Same", "Near", "Far"]


class TestWhereNothingIsSold:
    """The account the app opens sells nothing: the documentation is not a side door to how to
    pay, what a plan costs or the store. The rest of the documentation is still read."""

    def unsold(self, account, rf, language="es"):
        request = rf.post("/api/assistant/turn")
        request.session = {"base.surface": "account"}
        return dataclasses.replace(ctx_for(account, language), request=request)

    @pytest.fixture
    def everything(self):
        excerpt("es", "Plan Starter, 19 € al mes.", SAME, source="plans", path="plans", heading="Planes")
        for app in ("billing", "apps", "public"):
            excerpt("es", f"Lo que vende {app}.", SAME, source="workbook", path=f"{app}/WORKBOOK.md", heading=app)
        excerpt("en", "What billing sells.", SAME, source="workbook", path="billing/WORKBOOK.en.md", heading="billing")
        excerpt("es", "Invita a alguien.", SAME, source="workbook", path="hubs/WORKBOOK.md", heading="Invitar")
        excerpt("es", "Tu cuenta.", SAME, source="workbook", path="accounts/WORKBOOK.md", heading="Cuenta")
        excerpt("es", "Instala la app.", SAME, source="help", heading="Instalar")
        excerpt("es", "Abre la caja.", SAME, source="app_doc", path="app_doc:cash", heading="Caja")

    def test_what_only_sells_is_not_found(self, account, embedder, rf, everything):
        query = "¿Cómo pago con un cupón?"
        prepare(query)

        results = queries.docs.docs_search(self.unsold(account, rf), DocsSearchIn(query=query, limit=12)).results

        assert sorted(texts(results)) == ["Abre la caja.", "Instala la app.", "Invita a alguien.", "Tu cuenta."]

    def test_nor_in_english(self, account, embedder, rf, everything):
        excerpt("en", "Open the register.", SAME, source="app_doc", path="app_doc:cash", heading="Register")
        query = "How do I pay with a coupon?"
        prepare(query)

        results = queries.docs.docs_search(self.unsold(account, rf, "en"), DocsSearchIn(query=query, limit=12)).results

        assert texts(results) == ["Open the register."]

    def test_nor_when_the_english_join_a_spanish_search(self, account, embedder, rf):
        excerpt("es", "Lejos.", FAR, source="help", heading="Lejos")
        excerpt("en", "What billing sells.", SAME, source="workbook", path="billing/WORKBOOK.en.md", heading="billing")
        excerpt("en", "Plan Starter.", SAME, source="plans", path="plans", heading="Plans")
        excerpt("en", "Open the register.", NEAR, source="app_doc", path="app_doc:cash", heading="Register")
        query = "¿Cómo pago?"
        prepare(query)

        results = queries.docs.docs_search(self.unsold(account, rf), DocsSearchIn(query=query, limit=12)).results

        assert sorted(texts(results)) == ["Lejos.", "Open the register."]

    def test_the_manuals_left_out_are_named_as_the_index_names_them(self, settings):
        """So that renaming a manual or how the index names them does not bring its excerpts back."""
        from pathlib import Path

        from assistant import knowledge

        indexed = {chunk.path for chunk in knowledge.workbook_chunks(Path(settings.BASE_DIR))}

        assert set(queries.docs.SELLING_WORKBOOKS) <= indexed

    def test_on_the_web_everything_is_found(self, account, embedder, everything):
        results = search(account, limit=12)

        assert len(results) == 8
        assert {"plans", "billing/WORKBOOK.md", "apps/WORKBOOK.md", "public/WORKBOOK.md"} <= {r.path for r in results}

    def test_the_hubs_search_has_no_surface(self, account, embedder, rf, everything):
        """A context without a session (the signed door of the Hub) is not the app's account."""
        request = rf.post("/internal/assistant/docs/search")
        query = "¿Cómo pago con un cupón?"
        prepare(query)
        ctx = dataclasses.replace(ctx_for(account, "es"), request=request)

        results = queries.docs.docs_search(ctx, DocsSearchIn(query=query, limit=12)).results

        assert "plans" in {result.path for result in results}


class TestTheQuestionsFingerprint:
    def test_the_search_itself_never_calls_the_provider(self, account, embedder):
        excerpt("es", "Respuesta.", SAME)
        prepare("¿Cómo invito a alguien?")
        calls = len(embedding_calls(embedder))

        results = search(account, query="¿Cómo invito a alguien?", prepared=False)

        assert texts(results) == ["Respuesta."]
        assert len(embedding_calls(embedder)) == calls == 1

    def test_a_question_nobody_prepared_cannot_be_searched_now(self, account, embedder):
        with pytest.raises(OperationError) as refused:
            search(account, prepared=False)

        assert (refused.value.status, refused.value.code) == (503, "assistant.provider_unavailable")
        assert embedding_calls(embedder) == []

    def test_preparing_asks_once_for_every_new_question(self, embedder):
        prepare("¿Cómo invito?", "  ¿Qué incluye Starter?", "¿cómo   INVITO?", "")

        [call] = embedding_calls(embedder)
        assert call.body["input"] == ["¿Cómo invito?", "¿Qué incluye Starter?"]

    def test_preparing_a_known_question_calls_nobody(self, embedder):
        prepare("¿Cómo invito?")
        prepare("¿Cómo invito?")

        assert len(embedding_calls(embedder)) == 1

    def test_preparing_never_fails_the_turn(self, answering, fake_provider, provider):
        fake_provider.reply("POST", EMBEDDINGS, always=True, status=503, json={"error": {"message": "down"}})

        prepare("¿Cómo invito?")

    def test_no_transaction_is_open_while_the_provider_computes_it(self, client, account, embedder, monkeypatch):
        """The panel's turn prepares the searches the model asked for before its operation opens a transaction:
        no connection of the request waits on the provider inside one."""
        from django.db import connections

        from assistant import media

        request_connection = connections["default"]
        outside = len(request_connection.atomic_blocks)
        seen = []
        embed = media.embed

        async def spy(service, texts, **options):
            seen.append(len(request_connection.atomic_blocks))
            return await embed(service, texts, **options)

        monkeypatch.setattr(media, "embed", spy)
        excerpt("es", "Invita desde la ficha del negocio.", SAME)
        embedder.reply("POST", COMPLETIONS, sse=openai_answer("Desde la ficha."))
        client.force_login(account)
        call = {"call_id": "c1", "name": "assistant__docs__search", "arguments": '{"query": "¿Cómo invito?"}'}

        got = frames(post_turn(client, {"messages": [{"role": "user", "content": "¿Cómo invito?"}], "pending": [call]}))

        assert seen == [outside]
        assert (got[0]["name"], got[0]["outcome"]) == ("assistant.docs.search", "ok")

    def test_the_same_question_is_embedded_once_a_day(self, account, embedder, settings):
        excerpt("es", "Respuesta.", SAME)

        search(account, query="¿Cómo invito a alguien?")
        again = search(account, query="  ¿cómo   INVITO a alguien?")

        assert len(embedding_calls(embedder)) == 1
        assert texts(again) == ["Respuesta."]

    def test_another_question_is_embedded_again(self, account, embedder):
        search(account, query="¿Cómo invito a alguien?")
        search(account, query="¿Cuánto cuesta Starter?")

        assert len(embedding_calls(embedder)) == 2

    def test_the_wait_for_it_is_short_inside_the_read_transaction(self, account, embedder, monkeypatch):
        """The turn waits 10 s at most for the question's fingerprint, never the 60 s of the index."""
        from assistant import media

        waits = []
        embed = media.embed

        async def spy(service, texts, **options):
            waits.append(options.get("timeout"))
            return await embed(service, texts, **options)

        monkeypatch.setattr(media, "embed", spy)

        search(account)

        assert [wait.read for wait in waits] == [10.0]
        assert waits[0].connect <= 5.0

    def test_it_is_kept_for_a_day(self, account, embedder, monkeypatch):
        kept = {}
        async def keep(data, timeout=None, version=None):
            kept.update(dict.fromkeys(data, timeout))

        monkeypatch.setattr(cache, "aset_many", keep)

        prepare("¿Cómo invito a alguien a mi negocio?")

        assert list(kept.values()) == [60 * 60 * 24]


class TestWhatItRefuses:
    def test_without_the_services_provider_a_409(self, account, provider):
        with pytest.raises(OperationError) as refused:
            search(account)  # nothing to prepare it with

        assert (refused.value.status, refused.value.code) == (409, "assistant.provider_not_configured")
        assert "documentación" in refused.value.message

    def test_a_provider_that_fails_says_the_documentation_cannot_be_read_now(self, account, answering, fake_provider):
        fake_provider.reply("POST", EMBEDDINGS, always=True, status=503, json={"error": {"message": "down"}})

        with pytest.raises(OperationError) as failed:
            search(account)

        assert (failed.value.status, failed.value.code) == (503, "assistant.provider_unavailable")

    def test_without_the_permission_to_ask_nothing(self, account, embedder):
        from dataclasses import replace

        with pytest.raises(PermissionDenied):
            queries.docs.docs_search(replace(ctx_for(account), permissions=frozenset()), DocsSearchIn(query="x"))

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

    def test_the_turn_prepares_only_the_questions_of_its_searches(self):
        from types import SimpleNamespace

        def call(name, arguments):
            return SimpleNamespace(call_id="c", name=name, arguments=arguments)

        pending = [
            call("assistant__docs__search", '{"query": "¿Cómo invito?"}'),
            call("hubs__business__list", '{"query": "not a search"}'),
            call("assistant__docs__search", "not json"),
            call("assistant__docs__search", '["a list"]'),
            call("assistant__docs__search", '{"query": 3}'),
            call("assistant__docs__search", '{"query": "¿Qué incluye Starter?", "limit": 3}'),
        ]

        assert assistant.searched_questions(pending) == ["¿Cómo invito?", "¿Qué incluye Starter?"]

    def test_the_instructions_name_it_as_the_gateway_calls_it(self, account):
        text = assistant_instructions.instructions(language="en", account=assistant.Account("Lena"), screens={}, docs=True)

        assert f"`{tool_name('assistant.docs.search')}`" in text
        assert tool_name("assistant.docs.search") == "assistant__docs__search"

    def test_the_model_reads_the_excerpts_through_the_panels_turn(self, client, account, embedder):
        excerpt("es", "Invita desde la ficha del negocio.", SAME, heading="Negocios > Invitar")
        embedder.reply("POST", COMPLETIONS, sse=openai_tool_call("assistant__docs__search", '{"query": "¿Cómo invito?"}'))
        embedder.reply("POST", COMPLETIONS, sse=openai_answer("Desde la ficha del negocio."))
        client.force_login(account)
        question = {"role": "user", "content": "¿Cómo invito a alguien?"}

        first = frames(post_turn(client, {"messages": [question]}))
        done = first[-1]
        model_asked = [seen.body for seen in embedder.requests if seen.path == COMPLETIONS][0]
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
        answered = [seen.body for seen in embedder.requests if seen.path == COMPLETIONS][1]["messages"]
        assert any(message["role"] == "tool" and "Invita desde la ficha del negocio." in message["content"] for message in answered)


def post_turn(client, body: dict):
    return client.post("/api/assistant/turn", json.dumps(body), content_type="application/json", HTTP_HOST="localhost:8001")
