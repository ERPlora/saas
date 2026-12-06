"""ASSISTANT-F28 · The Hub's assistant searches ERPlora's documentation through erplora.com: the Hub keeps no index of
its own, so it sends the person's question to ``POST /internal/assistant/docs/search`` (signed as every ``/internal``
call, the business or the demo in ``hub``) and gets the cited excerpts of the same index the panel's assistant reads
(``assistant.DocChunk``: the public help, the user part of every Hub app's WORKBOOK, the SaaS's WORKBOOKs and the
plans).

erplora.com runs the very search of ``assistant.docs.search``, Postgres's full-text search: the excerpts that share
words with the question, best first, in the ``language`` asked, with the English excerpts after them when fewer than
three of those answer; at most 12. It calls no provider. Its own budget per business (``ASSISTANT_DOCS_RATELIMIT``).
An empty index: no excerpt.
"""

import pytest
from django.core.cache import cache
from django.test import Client

from assistant.tests.doors import door, error_code
from assistant.tests.excerpts import excerpt as written

DOCS = "/internal/assistant/docs/search"
QUESTION_TEXT = "¿Cómo abro la caja?"

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def empty_cache():
    cache.clear()


@pytest.fixture
def client():
    return Client()


def excerpt(lang: str, text: str, **where):
    return written(lang, text, **{"source": "app_doc", "path": "app_doc:cash", "heading": "Caja > Abrir", **where})


def ask(client, hub, query=QUESTION_TEXT, language="es", **extra):
    return door(client, DOCS, {"hub": hub, "query": query, "language": language, **extra})


def texts(response) -> list[str]:
    return [result["text"] for result in response.json()["results"]]


class TestTheSearch:
    def test_a_signed_call_gets_the_excerpts_that_answer_with_where_they_come_from(self, client, internal, business):
        excerpt("es", "Abre la caja con el efectivo inicial.")
        excerpt("es", "Cierra la caja al final del día.", heading="Cierre")
        excerpt("es", "Los clientes se crean desde Clientes.", path="app_doc:customer", heading="Clientes")

        response = ask(client, business.slug)

        assert response.status_code == 200
        first, second = response.json()["results"]
        assert {key: value for key, value in first.items() if key != "score"} == {
            "source": "app_doc",
            "path": "app_doc:cash",
            "heading": "Caja > Abrir",
            "text": "Abre la caja con el efectivo inicial.",
            "lang": "es",
        }
        assert second["heading"] == "Cierre"
        assert 1 > first["score"] > second["score"] > 0

    def test_only_the_language_asked_comes_back_when_enough_of_it_answers(self, client, internal, business):
        for number in range(3):
            excerpt("en", f"Open the register, step {number}.", heading=f"Cash > Open {number}")
        excerpt("es", "Abre la caja (register).")

        response = ask(client, business.slug, query="How do I open the register?", language="en")

        assert response.status_code == 200
        assert {result["lang"] for result in response.json()["results"]} == {"en"}
        assert "Abre la caja (register)." not in texts(response)

    def test_with_few_spanish_ones_the_english_ones_join_after_them(self, client, internal, business):
        excerpt("es", "Abre la caja desde Caja > Abrir.")
        excerpt("en", "Open the register from the «Caja» app.", heading="Cash > Open")
        excerpt("en", "Unrelated English page.", path="app_doc:customer", heading="Customers")

        response = ask(client, business.slug, language="es")

        assert texts(response) == ["Abre la caja desde Caja > Abrir.", "Open the register from the «Caja» app."]

    def test_at_most_twelve_excerpts_whatever_is_asked(self, client, internal, business):
        for number in range(14):
            excerpt("es", f"Paso {number} de la caja.", heading=f"Caja > Paso {number:02d}")

        assert len(ask(client, business.slug, limit=50).json()["results"]) == 12
        assert len(ask(client, business.slug, limit=2).json()["results"]) == 2

    def test_an_empty_index_answers_no_excerpt(self, client, internal, business):
        response = ask(client, business.slug)

        assert (response.status_code, response.json()) == (200, {"results": []})

    def test_a_demo_searches_the_same_documentation(self, client, internal):
        excerpt("es", "Abre la caja desde Caja > Abrir.")

        response = ask(client, "demo-1a2b3c4d")

        assert response.status_code == 200
        assert texts(response) == ["Abre la caja desde Caja > Abrir."]


class TestItNeedsNoProvider:
    def test_without_the_services_provider_it_still_finds_the_excerpts(self, client, internal, business, settings):
        settings.ASSISTANT_SERVICE_PROVIDER = "nobody"
        excerpt("es", "Abre la caja desde Caja > Abrir.")

        response = ask(client, business.slug)

        assert response.status_code == 200
        assert texts(response) == ["Abre la caja desde Caja > Abrir."]

    def test_nor_calls_the_one_there_is(self, client, internal, business, answering, fake_provider):
        excerpt("es", "Abre la caja desde Caja > Abrir.")

        assert ask(client, business.slug).status_code == 200
        assert fake_provider.requests == []


class TestTheDoor:
    def test_an_unsigned_call_is_refused(self, client, internal, business):
        response = door(client, DOCS, {"hub": business.slug, "query": QUESTION_TEXT, "language": "es"}, signed=False)

        assert (response.status_code, error_code(response)) == (401, "unauthorized")

    def test_a_call_signed_with_another_secret_is_refused(self, client, internal, business):
        payload = {"hub": business.slug, "query": QUESTION_TEXT, "language": "es"}

        response = door(client, DOCS, payload, secret="somebody-else")

        assert (response.status_code, error_code(response)) == (401, "unauthorized")

    def test_a_business_the_saas_does_not_know_is_refused(self, client, internal, business):
        response = ask(client, "nobody-here")

        assert (response.status_code, error_code(response)) == (404, "hub_unknown")

    @pytest.mark.parametrize(
        "body",
        [
            {"query": "", "language": "es"},
            {"query": "x" * 501, "language": "es"},
            {"query": "   ", "language": "es"},
            {"query": QUESTION_TEXT, "language": "fr"},
            {"query": QUESTION_TEXT},
            {"query": QUESTION_TEXT, "language": "es", "limit": 0},
        ],
    )
    def test_a_body_out_of_the_contract_is_refused(self, client, internal, business, body):
        response = door(client, DOCS, {"hub": business.slug, **body})

        assert (response.status_code, error_code(response)) == (422, "invalid_payload")

    def test_the_searches_have_their_own_budget(self, client, internal, business, settings):
        """The same rate as the turn's, so only the budget's own name keeps them apart."""
        settings.ASSISTANT_DOCS_RATELIMIT = settings.ASSISTANT_TURN_RATELIMIT = "1/h"
        assert ask(client, business.slug).status_code == 200

        refused = ask(client, business.slug)

        assert (refused.status_code, error_code(refused)) == (429, "rate_limited")
        assert door(client, "/internal/assistant/usage", {"hub": business.slug}).status_code == 200

    def test_the_budget_is_six_hundred_an_hour_by_default(self):
        from django.conf import settings

        assert settings.ASSISTANT_DOCS_RATELIMIT == "600/h"


class TestTheFingerprintsDoorIsGone:
    def test_nobody_computes_fingerprints_for_a_hub(self, client, internal, business):
        """No Hub keeps an index of its own: they search ERPlora's documentation through this door."""
        response = door(client, "/internal/assistant/embeddings", {"hub": business.slug, "texts": ["Abre la caja."]})

        assert response.status_code == 404
