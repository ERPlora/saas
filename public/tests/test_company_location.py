"""The public web presents ERPlora as a company from Madrid.

The registered office (its town, its postal code and its street) is written only where a rule asks for it in so many
words: the legal notice and the responsible declaration of the invoicing system. Anywhere else a reader, a search
engine or an assistant quotes it as the place the company is from. The privacy policy and the terms name the company
and send to the legal notice for its registered office. The web says where the company is from in one word, Madrid: on
the home, on «About us», in the footer of every page, in ``llms.txt`` and in the ``Organization`` JSON-LD, which names
the region and the country but no town nor street.

The pages come from the routes of ``public/urls.py`` (``test_site_consistency.PATHS``), so a new page is read without
adding it here.
"""

import re

import pytest
from django.urls import reverse

from apps.tests.factories import make_app
from public.tests.industry_pages import make_business_type
from public.tests.landing_pages import section
from public.tests.pages import address
from public.tests.pricing_pages import json_ld_blocks
from public.tests.template_pages import region
from public.tests.test_site_consistency import NOT_FOUND, PATHS, shown

pytestmark = pytest.mark.django_db

REGISTERED_OFFICE = re.compile(r"Coslada|28822|Lisboa,?\s+(?:nº\s*)?17", re.IGNORECASE)
LEGAL_NOTICE = reverse("public:legal_notice")
DECLARATION = reverse("public:declaracion_responsable")
PRIVACY = reverse("public:privacy")
TERMS = reverse("public:terms")
ABOUT = reverse("public:about")
WITH_THE_REGISTERED_OFFICE = (LEGAL_NOTICE, DECLARATION)
FILES_FOR_MACHINES = ("/llms.txt", "/robots.txt", "/sitemap.xml")
LANGUAGES = ("en", "es")

FROM_MADRID = {
    "en": "ERPlora is a company from Madrid that sells across Spain.",
    "es": "ERPlora es una empresa de Madrid que vende en toda España.",
}
ABOUT_US = {
    "en": "ERPlora is a company from Madrid that builds the modular cloud ERP for small and medium businesses.",
    "es": "ERPlora es una empresa de Madrid que hace el ERP modular en la nube para pymes y autónomos.",
}
MADE_IN_MADRID = {"en": "Made in Madrid.", "es": "Hecho en Madrid."}
IN_MADRID = {"en": "Madrid, Spain.", "es": "Madrid, España."}


@pytest.fixture
def catalogue():
    make_business_type("hair_salon")
    make_app("sale", category="sales")


def html_at(client, path: str, language: str) -> str:
    response = client.get(address(path, language), follow=True)
    assert response.status_code == (404 if path == NOT_FOUND else 200), path
    return response.content.decode()


def text_of(html: str) -> str:
    return " ".join(shown(html).split())


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("path", [path for path in PATHS if path not in WITH_THE_REGISTERED_OFFICE])
def test_no_other_page_names_the_registered_office(client, catalogue, path, language):
    assert REGISTERED_OFFICE.findall(html_at(client, path, language)) == []


@pytest.mark.parametrize("path", FILES_FOR_MACHINES)
def test_the_files_for_machines_do_not_name_the_registered_office(client, public_indexing, catalogue, path):
    response = client.get(path)

    assert response.status_code == 200
    assert REGISTERED_OFFICE.findall(response.content.decode()) == []


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("path", WITH_THE_REGISTERED_OFFICE)
def test_the_legal_notice_and_the_declaration_keep_the_whole_registered_office(client, path, language):
    found = {hit.lower() for hit in REGISTERED_OFFICE.findall(html_at(client, path, language))}

    assert {"coslada", "28822"} <= found
    assert any(hit.startswith("lisboa") for hit in found)


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("path", [PRIVACY, TERMS])
def test_privacy_and_terms_send_to_the_legal_notice_for_the_registered_office(client, path, language):
    text = region(html_at(client, path, language), "<article", "</article>")

    assert f'href="{address(LEGAL_NOTICE, language)}"' in text


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_privacy_policy_says_the_controller_is_in_madrid(client, language):
    controller = region(html_at(client, PRIVACY, language), "B27593136", "</p>")

    assert IN_MADRID[language] in text_of(controller)


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_home_says_erplora_is_from_madrid(client, language):
    contact = section(html_at(client, "/", language), "contacto")

    assert FROM_MADRID[language] in text_of(contact)


@pytest.mark.parametrize("language", LANGUAGES)
def test_about_us_says_the_company_is_from_madrid(client, language):
    html = html_at(client, ABOUT, language)
    description = re.search(r'<meta name="description" content="([^"]*)"', html).group(1)

    assert ABOUT_US[language] in text_of(region(html, 'class="ep-hero', "</section>"))
    assert "Madrid" in description


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("path", ["/", "/en/pricing/", ABOUT, LEGAL_NOTICE])
def test_the_footer_of_every_page_says_it_is_made_in_madrid(client, path, language):
    footer = region(html_at(client, path, language), "<footer", "</footer>")

    assert MADE_IN_MADRID[language] in text_of(footer)


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_organization_is_in_the_community_of_madrid_and_serves_spain(client, language):
    blocks = json_ld_blocks(html_at(client, "/", language))
    (organization,) = [block for block in blocks if block.get("@type") == "Organization"]

    assert organization["address"] == {
        "@type": "PostalAddress",
        "addressRegion": "Comunidad de Madrid",
        "addressCountry": "ES",
    }
    assert organization["areaServed"] == "ES"


def test_llms_txt_says_erplora_is_a_company_from_madrid_selling_across_spain(client):
    summary = next(line for line in client.get("/llms.txt").content.decode().splitlines() if line.startswith("> "))

    assert "a company from Madrid, Spain" in summary
    assert "sells it across Spain" in summary


def test_the_rule_catches_each_way_of_writing_the_registered_office():
    written = "Avda Lisboa nº 17 · Avda. de Lisboa, 17 · Lisboa 17 · 28822 · COSLADA"

    assert len(REGISTERED_OFFICE.findall(written)) == 5
