"""The assistant and the agent, told apart on ``/pricing/`` and ``/features/`` (public/agent_copy.py): the assistant
helps the person who has ERPlora open and is on every plan; the agent works with nobody in front, has its own replies a
month and comes only with the paid plans. Every figure is read from the plans and from the capacity levels on sale."""

from __future__ import annotations

import re
from html import unescape

import pytest

from apps.models import Module
from hubs.models import Plan
from public import agent_copy, pricing
from public.tests.pricing_pages import (
    INDEX,
    card_items,
    column_cells,
    faq_page_of,
    html_of,
    make_plan,
    plan_table,
    table_head,
    visible_text,
)

pytestmark = [pytest.mark.django_db]

FEATURES = "/en/features/"
AGENT_QUESTIONS = ("assistant_agent", "agent_never", "agent_quota", "agent_more")
SECTION = '<section id="assistant-and-agent"'


@pytest.fixture
def levels(db):
    """The two capacity levels, on sale."""
    for slug, replies, cents in (("agent_10000", 10000, 14999), ("agent_5000", 5000, 7999)):
        Module.objects.update_or_create(
            slug=slug,
            defaults={"agent_replies_per_month": replies, "price_monthly_cents": cents, "is_active": True},
        )


def answers(html: str) -> dict[str, str]:
    """The marked-up answers of the page's questions, by question."""
    return {entry["name"]: entry["acceptedAnswer"]["text"] for entry in faq_page_of(html)["mainEntity"]}


def answer(key: str) -> str:
    (item,) = [item for item in pricing.faq_items() if item["key"] == key]
    return item["answer"]


def section(html: str) -> str:
    assert SECTION in html, "/features/ lost its section on the assistant and the agent"
    return unescape(html.split(SECTION, 1)[1].split("</section>", 1)[0])


# --- The replies a month of each plan ------------------------------------------------------------


def test_each_card_of_a_paid_plan_says_the_agents_replies_after_the_assistants_messages(client, seeded):
    items = card_items(html_of(client), "Starter")

    assert items[-2:] == ["AI assistant: 500 messages a month", "AI agent: 1,000 replies a month"]
    assert "AI agent: 2,000 replies a month" in card_items(html_of(client), "Standard")
    assert "AI agent: 5,000 replies a month" in card_items(html_of(client), "Max")


def test_the_free_card_names_no_agent(client, seeded):
    assert not any("agent" in item for item in card_items(html_of(client), "Free"))


def test_the_cards_read_the_replies_in_spanish(client, seeded):
    assert "Agente de IA: 1.000 respuestas al mes" in card_items(html_of(client, language="es"), "Starter")


def test_one_reply_reads_in_the_singular(no_plans, client):
    make_plan("starter", agent_replies_per_month=1)

    assert "AI agent: 1 reply a month" in card_items(html_of(client), "Starter")


@pytest.mark.parametrize(
    ("language", "header", "none", "cells"),
    [
        ("en", "AI agent", "Not included", ["1,000", "2,000", "1,000", "2,000", "5,000"]),
        ("es", "Agente de IA", "No incluido", ["1.000", "2.000", "1.000", "2.000", "5.000"]),
    ],
)
def test_the_table_compares_the_agent_of_each_plan_next_to_the_assistant(client, seeded, language, header, none, cells):
    table = plan_table(html_of(client, language=language))
    head = table_head(table)
    unit = "replies a month" if language == "en" else "respuestas al mes"

    assert head[head.index(header) - 1] == ("AI assistant" if language == "en" else "Asistente de IA")
    assert column_cells(table, header) == [none, *(f"{cell} {unit}" for cell in cells)]


def test_the_figures_follow_the_row_when_staff_change_them(client, seeded):
    Plan.objects.filter(slug="starter").update(agent_replies_per_month=1234)
    html = html_of(client)

    assert "AI agent: 1,234 replies a month" in card_items(html, "Starter")
    assert "1,234 replies a month" in column_cells(plan_table(html), "AI agent")


@pytest.mark.parametrize("language", ["en", "es"])
def test_the_page_tells_them_apart_under_the_table_and_links_the_detail(client, seeded, language):
    html = html_of(client, language=language)
    path = {"en": "/en/features/", "es": "/es/caracteristicas/"}[language]

    assert re.search(rf'<a href="{path}#assistant-and-agent"', html)


# --- The questions -------------------------------------------------------------------------------


@pytest.mark.parametrize("language", ["en", "es"])
def test_the_questions_are_on_the_page_and_in_its_structured_data(client, seeded, language):
    html = html_of(client, language=language)
    questions = {
        "en": "What is the difference between the assistant and the agent?",
        "es": "¿Qué diferencia hay entre el asistente y el agente?",
    }

    assert questions[language] in answers(html)
    for key in AGENT_QUESTIONS:
        assert f'<ion-accordion value="{key}">' in html, key


def test_the_difference_is_who_is_in_front_and_how_each_is_counted(seeded):
    text = answer("assistant_agent")

    for piece in ("helps you work", "works for you", "every plan", "paid plans", "WhatsApp"):
        assert piece in text, piece


def test_what_the_agent_never_does_is_told_whole(seeded):
    text = answer("agent_never")

    for piece in ("charges", "refunds", "voids", "issues invoices", "tax agency", "your team to say yes", "goes quiet"):
        assert piece in text, piece


def test_without_replies_the_customer_gets_an_apology_and_the_team_a_flag(seeded):
    text = answer("agent_quota")

    assert "apology" in text and "flagged for your team" in text


def test_the_capacity_levels_are_told_with_their_price_while_they_are_on_sale(client, seeded, levels):
    english, spanish = answers(html_of(client)), answers(html_of(client, language="es"))

    assert "5,000 replies a month for €79.99 or 10,000 replies a month for €149.99" in english[
        "How do I get more replies from the agent?"
    ]
    assert "5.000 respuestas al mes por 79,99\xa0€ o 10.000 respuestas al mes por 149,99\xa0€" in spanish[
        "¿Cómo consigo más respuestas del agente?"
    ]


def test_a_level_off_sale_is_not_offered(client, seeded, levels):
    Module.objects.filter(slug="agent_10000").update(is_active=False)

    text = answer("agent_more")

    assert "€79.99" in text and "10,000" not in text


def test_without_levels_on_sale_the_only_way_is_a_bigger_plan(client, seeded):
    Module.objects.filter(agent_replies_per_month__gt=0).update(is_active=False)

    text = answer("agent_more")

    assert text == agent_copy.bigger_plan() and "€" not in text


# --- /features/ ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("language", "pieces"),
    [
        ("en", ("It helps you work", "It works for you", "What the agent never does on its own", "Free plan has no agent")),
        ("es", ("Te ayuda a trabajar", "Trabaja para ti", "Lo que el agente nunca hace solo", "plan Gratis no tiene agente")),
    ],
)
def test_features_tells_the_assistant_and_the_agent_apart(client, language, pieces):
    text = section(html_of(client, FEATURES, language))

    for piece in pieces:
        assert piece in text, piece
    assert text.count('class="ep-feature-card"') == 3
    assert text.count("<li ") == 6


@pytest.mark.parametrize("path", [INDEX, FEATURES])
@pytest.mark.parametrize("language", ["en", "es"])
def test_no_page_promises_what_the_agent_does_not_answer_nor_speaks_in_jargon(client, seeded, levels, path, language):
    """The agent answers on WhatsApp only: neither the chat of a website nor email. And no word of how it is built."""
    text = unescape(visible_text(html_of(client, path, language)))

    assert re.search(r"\bagente?\b", text), "control: the page speaks of the agent"
    jargon = r"\b(tokens?|razonamiento|reasoning|generativ[ea]|(?:language )?model|modelo de lenguaje|web chat|chat web)\b"
    assert re.search(jargon, text, re.I) is None
