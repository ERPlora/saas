"""ERPlora's identity says the same everywhere: the home's structured data names the official profiles the footer
links, and the company and the tax ID of the legal notice, in each language. No founding date and no street: the web
publishes neither outside the legal notice."""

import re

import pytest
from django.urls import reverse
from django.utils import translation

from public.tests.pricing_pages import json_ld_blocks

pytestmark = pytest.mark.django_db

LANGUAGES = ["en", "es"]
FOOTER_PROFILES = re.compile(r'<div class="ep-footer__social">(.*?)</div>', re.S)
#: The lines of the legal notice's identification: «<strong>Company name:</strong> ERPLORA CLOUD S.L.», and so on.
IDENTIFICATION_LINE = re.compile(r"<p><strong>[^<]+</strong> ([^<]+)</p>")


def html_at(client, name: str, language: str) -> str:
    with translation.override(language):
        response = client.get(reverse(name))
    assert response.status_code == 200, name
    return response.content.decode()


def organization_of(html: str) -> dict:
    (block,) = [block for block in json_ld_blocks(html) if block.get("@type") == "Organization"]
    return block


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_home_names_the_official_profiles_its_footer_links(client, language):
    html = html_at(client, "public:home", language)

    (footer,) = FOOTER_PROFILES.findall(html)
    profiles = re.findall(r'href="([^"]+)"', footer)
    assert len(profiles) == 5
    assert organization_of(html)["sameAs"] == profiles


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_home_names_the_company_of_the_legal_notice(client, language):
    legal_name, tax_id, *_ = IDENTIFICATION_LINE.findall(html_at(client, "public:legal_notice", language))

    organization = organization_of(html_at(client, "public:home", language))

    assert organization["@context"] == "https://schema.org"
    assert (organization["legalName"], organization["taxID"]) == (legal_name, tax_id)
    assert "foundingDate" not in organization
    assert set(organization["address"]) == {"@type", "addressRegion", "addressCountry"}
