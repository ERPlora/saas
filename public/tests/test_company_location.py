"""The public web presents ERPlora as a company from Madrid.

Outside the legal texts (where the registered address is required and stays as it is), the web says where the company
is from in one word, Madrid: in the footer of every page, on «About us» and in the ``Organization`` JSON-LD, which names
the region and the country but no town nor street.
"""

from __future__ import annotations

import json
import re

import pytest

from public.tests.pages import page

pytestmark = [pytest.mark.django_db]

MADE_IN_MADRID = {"en": "Made in Madrid", "es": "Hecho en Madrid"}


def organization(html: str) -> dict:
    blocks = [json.loads(block) for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)]
    (found,) = [block for block in blocks if block.get("@type") == "Organization"]
    return found


def test_the_organization_is_in_the_community_of_madrid_and_serves_spain(client):
    found = organization(page(client, "/"))

    assert found["address"] == {"@type": "PostalAddress", "addressRegion": "Comunidad de Madrid", "addressCountry": "ES"}
    assert found["areaServed"] == "ES"


@pytest.mark.parametrize("language", ["en", "es"])
@pytest.mark.parametrize("path", ["/", "/pricing/", "/about/"])
def test_the_footer_of_every_page_says_it_is_made_in_madrid(client, path, language):
    footer = page(client, path, language).split("<footer", 1)[1]

    assert MADE_IN_MADRID[language] in footer


ABOUT = {
    "en": "ERPlora is a company from Madrid that builds the modular cloud ERP for small and medium businesses.",
    "es": "ERPlora es una empresa de Madrid que hace el ERP modular en la nube para pymes y autónomos.",
}


@pytest.mark.parametrize("language", ["en", "es"])
def test_about_us_says_the_company_is_from_madrid(client, language):
    html = page(client, "/about/", language)
    description = re.search(r'<meta name="description" content="([^"]*)"', html).group(1)

    assert ABOUT[language] in html
    assert "Madrid" in description


@pytest.mark.parametrize("language", ["en", "es"])
@pytest.mark.parametrize("path", ["/", "/pricing/", "/about/"])
def test_no_marketing_page_names_the_town_of_the_registered_address(client, path, language):
    assert "Coslada" not in page(client, path, language)
