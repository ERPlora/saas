"""What every page of the public web says the same way, read on the pages as a visitor gets them, in both languages.

* one support address, ``SUPPORT_EMAIL`` (settings): no page types another one;
* the free plan by the name it has in the language of the page: «Gratis» in Spanish, never «Free»;
* what ERPlora does, never the libraries it is built with;
* no promise that the data stays in the European Union: the privacy policy says the assistant's default model may
  process it outside;
* ERPlora only, never a product of the competition nor its price: written by hand, those figures go out of date
  without anybody noticing. Only the guides that answer «alternatives to X» name one (``alternatives.py``), and the
  pages that link them may show their title and their summary.

The pages come from the routes of ``public/urls.py``, so a new page is read without adding it here.
"""

import re
from html import unescape

import pytest
from django.urls import reverse
from django.urls.resolvers import RoutePattern

from apps.tests.factories import make_app
from public.tests.alternatives import addresses, without_their_cards
from public import guides
from public.tests.conftest import without_tokens
from public.tests.industry_pages import make_business_type
from public.tests.test_stack_copy import copy_of, names_the_stack
from public.urls import urlpatterns
from public.tests.pages import address

pytestmark = pytest.mark.django_db

SUPPORT = "help@erplora.test"
#: The mailboxes with a purpose of their own in the legal texts: the data protection rights and the legal notice.
LEGAL_MAILBOXES = {"privacy@erplora.com", "legal@erplora.com"}
ERPLORA_ADDRESS = re.compile(r"[\w.+-]+@erplora\.com")

FREE_PLAN_IN_ANOTHER_LANGUAGE = {"en": re.compile(r"\bGratis\b"), "es": re.compile(r"\bFree\b")}

DATA_STAYS_IN_THE_EU = re.compile(
    r"EU-only|only in the (?:EU|European Union)|(?:never|not|n't) leaves? the (?:EU|European Union)"
    r"|s[oó]lo en la (?:UE|Unión Europea)|(?:nunca|no) salen? de la (?:UE|Unión Europea)",
    re.IGNORECASE,
)

#: Products of the competition, as each brand writes itself and as whole words: the icon «message-square» is not Square.
COMPETITOR = re.compile(
    r"\b(?:Holded|FacturaDirecta|Zoho|Sortly|HubSpot|Pipedrive|Lightspeed|Square|SAP|Odoo|Factorial|Toast|Fresha"
    r"|Shopify|WooCommerce|Business Central|SumUp|Clover|QuickBooks|Revo|Ágora|Agora|Booksy)\b"
)

#: Routes that answer no text to read: form posts, the demo's JSON and its way back, and the sitemap.
WITHOUT_TEXT = {"set_language", "contact_submit", "demo_start", "demo_enter", "demo_status", "sitemap"}
NOT_FOUND = "/en/pricing/no-such-plan/"

PATHS = [
    *(
        reverse(f"public:{route.name}")
        for route in urlpatterns
        if isinstance(route.pattern, RoutePattern)
        and not route.pattern.converters
        and route.name not in WITHOUT_TEXT
    ),
    "/en/pricing/free/",
    "/en/industries/hair_salon/",
    "/en/apps/sale/",
    NOT_FOUND,
]


def shown(html: str) -> str:
    """What the page shows: its copy without the tags, and the sentences written in an attribute."""
    html = copy_of(html)
    attributes = re.findall(r'\b(?:content|aria-label|title|alt|placeholder)="([^"]*)"', html)
    return unescape(" ".join([re.sub(r"<[^>]+>", " ", html), *attributes]))


def contradictions(html: str, language: str) -> dict[str, list[str]]:
    text = " ".join(shown(html).split())
    found = {
        "support address": sorted(set(ERPLORA_ADDRESS.findall(html)) - LEGAL_MAILBOXES),
        "plan name": FREE_PLAN_IN_ANOTHER_LANGUAGE[language].findall(text),
        "library": names_the_stack(text),
        "data in the EU": DATA_STAYS_IN_THE_EU.findall(text),
        "competitor": COMPETITOR.findall(text),
    }
    return {rule: hits for rule, hits in found.items() if hits}


@pytest.mark.parametrize("language", ["en", "es"])
@pytest.mark.parametrize("path", PATHS)
def test_the_page_does_not_contradict_the_rest_of_the_web(client, settings, path, language):
    settings.SUPPORT_EMAIL = SUPPORT
    make_business_type("hair_salon")
    make_app("sale", category="sales")

    response = client.get(address(path, language), follow=True)

    assert response.status_code == (404 if path == NOT_FOUND else 200)
    # The files for programs (robots.txt, llms.txt) are always in English.
    written_in = "en" if path.endswith(".txt") else language
    found = contradictions(without_their_cards(without_tokens(response.content.decode())), written_in)
    if address(path, language) in addresses():
        assert found.pop("competitor")
    assert found == {}


def test_only_the_card_of_a_guide_of_alternatives_may_name_a_competitor():
    card = guides.read(guides.by_id("revo-agora-alternatives"), "es")
    html = f"<h2>{card.title}</h2><p>{card.summary}</p>"

    assert contradictions(html, "es") == {"competitor": COMPETITOR.findall(f"{card.title} {card.summary}")}
    assert contradictions(without_their_cards(html), "es") == {}
    assert contradictions(without_their_cards(f"{html}<p>Mejor que Revo</p>"), "es") == {"competitor": ["Revo"]}


@pytest.mark.parametrize(
    ("language", "sentence", "rule"),
    [
        ("es", '<a href="mailto:soporte@erplora.com">Escríbenos</a>', "support address"),
        ("es", "<p>el plan Free es gratis para siempre</p>", "plan name"),
        ("en", "<p>the Gratis plan is free forever</p>", "plan name"),
        ("es", "<li>Consentimiento de cookies (django-cookie-consent)</li>", "library"),
        ("en", "<td>Spanish-language support, EU-only data</td>", "data in the EU"),
        ("es", "<td>Soporte en español, datos solo en la UE</td>", "data in the EU"),
        ("en", "<p>Your data never leaves the EU.</p>", "data in the EU"),
        ("es", "<p>Tus datos nunca salen de la UE.</p>", "data in the EU"),
        ("es", '<meta name="description" content="Tus datos, sólo en la Unión Europea">', "data in the EU"),
        ("en", "<th>SAP Business One</th><th>Odoo Enterprise</th>", "competitor"),
        ("es", "<td>Lightspeed / Square</td><td>74 €</td>", "competitor"),
        ("es", "<p>Como Ágora, Revo o Booksy</p>", "competitor"),
        ("en", '<ion-textarea placeholder="Migrate from Holded, looking to add payroll"></ion-textarea>', "competitor"),
    ],
)
def test_each_rule_catches_the_sentence_it_is_for(language, sentence, rule):
    assert list(contradictions(sentence, language)) == [rule]


@pytest.mark.parametrize(
    ("language", "sentence"),
    [
        ("en", '<p>The Free plan is free forever. <a href="mailto:privacy@erplora.com">Write</a></p>'),
        ("es", "<p>El plan Gratis es gratis para siempre.</p>"),
        ("es", "<p>Dentro de la Unión Europea: en Amazon Web Services, en su región de Irlanda.</p>"),
        ("en", '<a href="/en/contact/"><svg data-icon="lucide:message-square"></svg> Write to us</a>'),
        ("en", "<p>A square table for four, and toast for breakfast.</p>"),
        ("es", "<!-- Holded and Odoo publish their country list --><p>Cumplimiento</p>"),
    ],
)
def test_the_rules_leave_alone_what_is_true(language, sentence):
    assert contradictions(sentence, language) == {}
