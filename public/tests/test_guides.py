"""The buyer's guides (public/guides.py, ``docs/<lang>/guides/<id>.md``): ``/guides/`` and ``/es/guias/``.

Each guide answers a question somebody choosing a POS or an ERP in Spain asks, with an address per language, its own
canonical and ``hreflang`` (tested with every page in test_i18n.py), its ``Article`` and ``FAQPage`` data, and a place
in the sitemap and in ``llms.txt``. The text lives in one markdown file per language; these tests also keep it honest:
an answer and not a stub, question headings, a frequently asked questions block, and no count of apps nor a plan's
devices or users written by hand.
"""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

import pytest
from django.conf import settings
from django.http import Http404
from django.utils import translation
from django.utils.html import escape

from public import guides
from public.tests.pages import address, page, untranslated
from public.tests.template_messages import template_messages

pytestmark = pytest.mark.django_db

LANGUAGES = pytest.mark.parametrize("language", ["en", "es"])
EACH_GUIDE = pytest.mark.parametrize("guide", guides.GUIDES, ids=lambda guide: guide.id)
INDEX = "/en/guides/"
SPANISH_INDEX = "/es/guias/"

#: A count of apps written by hand goes out of date the day an app is added (the home reads it from the catalog).
APP_COUNT = re.compile(r"\b\d+\s*(?:apps|aplicaciones|modules|módulos)\b", re.IGNORECASE)
#: A plan's devices and users, written by hand, go out of date the day the plan changes: a guide links the pricing page.
PLAN_LIMIT = re.compile(
    r"\b(?:\d+|one|two|three|four|five|un|una|uno|dos|tres|cuatro|cinco)\s+(?:devices?|users?|dispositivos?|usuarios?)\b",
    re.IGNORECASE,
)


def raw(guide: guides.Guide, language: str) -> str:
    return guides.source_path(guide, language).read_text(encoding="utf-8")


def text_of(guide: guides.Guide, language: str) -> guides.GuideText:
    with translation.override(language):
        return guides.read(guide)


def json_ld_blocks(html: str) -> dict[str, dict]:
    blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
    return {block["@type"]: block for block in map(json.loads, blocks)}


def plain(html: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", html).split())


# --- The text ----------------------------------------------------------------------------------------------------


def test_there_are_fifteen_guides_with_distinct_ids():
    assert len(guides.GUIDES) == 15
    assert len({guide.id for guide in guides.GUIDES}) == 15


@EACH_GUIDE
@LANGUAGES
def test_every_guide_is_written_in_both_languages_with_a_title_and_a_short_summary(guide, language):
    text = text_of(guide, language)

    assert text.title
    assert 50 <= len(text.summary) <= 200, text.summary
    assert "](" not in text.summary, "the summary is the meta description: plain text, no links"


@EACH_GUIDE
@LANGUAGES
def test_every_guide_is_an_answer_and_not_a_stub(guide, language):
    words = len(re.sub(r"\]\([^)]*\)", "]", raw(guide, language)).split())

    assert 450 <= words <= 1200, f"{guide.id} ({language}): {words} words"


@EACH_GUIDE
@LANGUAGES
def test_every_section_heading_is_the_question_a_reader_asks(guide, language):
    headings = re.findall(r"^## (.+)$", raw(guide, language), re.M)
    questions = [heading for heading in headings if heading not in guides.CLOSING_HEADINGS[language]]

    assert len(questions) >= 3
    assert [heading for heading in questions if not heading.rstrip().endswith("?")] == []


@EACH_GUIDE
def test_every_guide_ends_with_the_same_frequently_asked_questions_in_both_languages(guide):
    english, spanish = text_of(guide, "en"), text_of(guide, "es")

    assert len(english.faq) >= 3
    assert len(english.faq) == len(spanish.faq)
    for item in (*english.faq, *spanish.faq):
        assert item["question"].endswith("?") and item["answer"].strip()


@EACH_GUIDE
@LANGUAGES
def test_no_guide_writes_a_count_of_apps_by_hand(guide, language):
    assert APP_COUNT.findall(raw(guide, language)) == []


@EACH_GUIDE
@LANGUAGES
def test_no_guide_writes_the_devices_or_users_of_a_plan_by_hand(guide, language):
    assert PLAN_LIMIT.findall(raw(guide, language)) == []


@pytest.mark.parametrize("sentence", ["El plan Gratis incluye un dispositivo y 3 usuarios.", "Free: one device"])
def test_a_plan_limit_written_by_hand_is_caught(sentence):
    assert PLAN_LIMIT.findall(sentence)


@LANGUAGES
def test_the_verifactu_guide_cites_the_tax_agency_and_the_official_gazette(language):
    source = raw(guides.by_id("verifactu"), language)

    assert "https://sede.agenciatributaria.gob.es/" in source
    assert "https://www.boe.es/" in source


SENT_WITH_THE_BUSINESS_CERTIFICATE = {
    "en": "To send them for real, the business uploads its own digital certificate.",
    "es": "Para enviarlos de verdad, el negocio sube su propio certificado digital.",
}
SENT_BY_ERPLORA = re.compile(r"en su nombre|on its behalf|representaci[oó]n|representation", re.IGNORECASE)


@LANGUAGES
def test_the_verifactu_guide_only_offers_to_send_with_the_certificate_of_the_business(language):
    source = raw(guides.by_id("verifactu"), language)

    assert SENT_WITH_THE_BUSINESS_CERTIFICATE[language] in source
    assert SENT_BY_ERPLORA.findall(source) == []


@pytest.mark.parametrize(("language", "agent", "assistant"), [("en", "the agent", "the assistant"), ("es", "el agente", "el asistente")])
def test_the_salon_guide_says_the_agent_answers_whatsapp_on_the_paid_plans(language, agent, assistant):
    """The assistant only helps who has ERPlora open; the agent answers the clients, and the Free plan has none."""
    salon = next(guide for guide in guides.GUIDES if guide.id == "salon-software")
    (sentence,) = [part for part in plain(text_of(salon, language).html).split(". ") if "WhatsApp Business" in part]

    assert agent in sentence and assistant not in sentence
    assert {"en": "paid plans", "es": "planes de pago"}[language] in sentence


@pytest.mark.parametrize(("language", "question"), [("en", "How is it different from the agent?"), ("es", "¿En qué se diferencia del agente?")])
def test_the_assistant_guide_tells_it_apart_from_the_agent(language, question):
    guide = next(guide for guide in guides.GUIDES if guide.id == "ai-assistant")

    assert question in [item["question"] for item in text_of(guide, language).faq]


def test_an_unknown_id_is_no_guide():
    assert guides.by_id("no-such-guide") is None


def test_a_faq_answer_keeps_its_links_and_the_marker_never_reaches_the_page():
    text = text_of(guides.by_id("verifactu"), "es")

    assert guides.FAQ_MARKER not in text.html
    assert any("<a href=" in item["answer"] for item in text.faq)


# --- The pages ---------------------------------------------------------------------------------------------------


@LANGUAGES
def test_the_index_links_every_guide_in_the_language_of_the_page(client, language):
    html = page(client, INDEX, language)

    assert re.search(r"<h1[^>]*>", html)
    with translation.override(language):
        for guide in guides.GUIDES:
            assert f'href="{guide.url()}"' in html
            assert guides.read(guide).title in html


def test_the_index_has_its_spanish_address():
    assert address(INDEX, "es") == SPANISH_INDEX


@EACH_GUIDE
@LANGUAGES
def test_a_guide_page_shows_its_title_summary_date_and_questions(client, guide, language):
    text = text_of(guide, language)
    html = page(client, guide.url(), language)
    with translation.override(language):
        updated = guides.updated_label(guide)

    assert re.search(r"<title>\s*(.*?)\s*</title>", html, re.S).group(1).startswith(text.title)
    assert plain(re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S).group(1)) == text.title
    assert f'<meta name="description" content="{escape(text.summary)}">' in html
    assert updated in plain(html)
    for item in text.faq:
        assert item["question"] in plain(html)


@EACH_GUIDE
@LANGUAGES
def test_a_guide_carries_its_article_and_its_visible_questions_as_structured_data(client, guide, language):
    text = text_of(guide, language)
    html = page(client, guide.url(), language)
    blocks = json_ld_blocks(html)
    article = blocks["Article"]

    assert article["headline"] == text.title
    assert article["description"] == text.summary
    assert article["inLanguage"] == language
    assert article["url"] == f"https://testserver{address(guide.url(), language)}"
    assert article["datePublished"] == guide.published.isoformat()
    assert article["dateModified"] == guide.updated.isoformat()
    assert article["author"]["name"] == "ERPlora"
    questions = [question["name"] for question in blocks["FAQPage"]["mainEntity"]]
    assert questions == [item["question"] for item in text.faq]
    assert all(question in plain(html) for question in questions)


@EACH_GUIDE
@LANGUAGES
@pytest.mark.usefixtures("what_the_guides_link")
def test_the_links_of_a_guide_stay_in_its_language_and_answer(client, guide, language):
    html = page(client, guide.url(), language)
    elsewhere = ("/static/", "/launch", "/shell/", "/dashboard")
    links = {href for href in re.findall(r'href="(/[^"#]*)', html) if not href.startswith(elsewhere)}

    assert links
    assert {href for href in links if href.startswith("/es/") != (language == "es")} == set()
    for href in links:
        assert client.get(href).status_code == 200, href


@LANGUAGES
def test_a_guide_links_back_to_the_index(client, language):
    html = page(client, guides.GUIDES[0].url(), language)

    assert f'href="{address(INDEX, language)}"' in html.split("<footer", 1)[0]


@pytest.mark.parametrize("path", ["/guides/no-such-guide/", "/es/guias/no-such-guide/"])
def test_an_unknown_guide_is_a_404_of_the_public_web_and_not_the_panel(client, path):
    response = client.get(path)

    assert response.status_code == 404
    assert '<div id="app"></div>' not in response.content.decode()


def test_the_view_answers_404_for_an_id_that_is_no_guide(rf):
    with pytest.raises(Http404):
        guides.detail(rf.get("/guides/no-such-guide/"), "no-such-guide")


@LANGUAGES
def test_the_footer_links_the_guides(client, language):
    html = page(client, "/", language)
    footer = html[html.index("<footer") :]

    assert f'href="{address(INDEX, language)}"' in footer


# --- Search engines and assistants -------------------------------------------------------------------------------


def test_the_index_and_every_guide_are_in_the_sitemap_at_both_addresses(client):
    sitemap = client.get("/sitemap.xml").content.decode()

    assert "<loc>https://testserver/en/guides/</loc>" in sitemap
    assert "<loc>https://testserver/es/guias/</loc>" in sitemap
    for guide in guides.GUIDES:
        for language in ("en", "es"):
            assert f"<loc>https://testserver{address(guide.url(), language)}</loc>" in sitemap


def test_a_guide_tells_the_sitemap_when_it_was_last_updated(client):
    sitemap = client.get("/sitemap.xml").content.decode()
    guide = guides.GUIDES[0]
    entry = sitemap.split(f"<loc>https://testserver{guide.url()}</loc>", 1)[1].split("</url>", 1)[0]

    assert f"<lastmod>{guide.updated.isoformat()}</lastmod>" in entry


def test_llms_txt_lists_every_guide_at_both_addresses(client):
    llms = client.get("/llms.txt").content.decode()

    assert "## Guides" in llms
    for guide in guides.GUIDES:
        with translation.override("en"):
            assert f"[{guides.read(guide).title}](https://testserver{guide.url()})" in llms
        with translation.override("es"):
            assert f"[{guides.read(guide).title}](https://testserver{guide.url()})" in llms


def test_every_message_of_the_guides_has_its_spanish_entry():
    templates = Path(settings.BASE_DIR) / "public" / "templates" / "public"
    messages = [
        *template_messages(templates / "guides" / "index.html"),
        *template_messages(templates / "guides" / "detail.html"),
        *template_messages(templates / "partials" / "footer_links.html"),
        "guides/",
        *(str(guide.route) for guide in guides.GUIDES),
    ]

    with translation.override("en"):
        assert untranslated(messages) == []


def test_the_dates_are_real_days_and_never_in_the_future():
    for guide in guides.GUIDES:
        assert isinstance(guide.published, date) and guide.published <= guide.updated <= date.today()


def test_the_image_keeps_the_guides_although_it_drops_docs():
    """The build context drops ``docs/`` but for what the web serves: without this the guides answer 500 in production."""
    rules = [
        line.strip()
        for line in (Path(settings.BASE_DIR) / ".dockerignore").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    ]
    dropping = [index for index, rule in enumerate(rules) if rule.removesuffix("/**").rstrip("/") in {"docs", "/docs"}]

    assert dropping, "the check is moot: docs/ is no longer dropped"
    for lang in guides.SUPPORTED_LANGS:
        keep = f"!docs/{lang}/guides/**"
        assert keep in rules and rules.index(keep) > max(dropping), keep
