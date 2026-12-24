"""``/industries/<slug>/`` paints the business type's own description from the taxonomy, under the lead: it is what
sets the page of a bar apart from that of a pub, which otherwise read the same but for the type's name."""

from __future__ import annotations

from io import StringIO

import pytest
from django.core.management import call_command
from django.utils.html import strip_tags

from hubs.models import BusinessType
from public.tests.industry_pages import _page

pytestmark = [pytest.mark.django_db]

LANGUAGES = pytest.mark.parametrize("language", ["en", "es"])
NOTE_CLASS = 'class="ep-hero__note"'


@pytest.fixture
def taxonomy(entry_plan):
    call_command("seed_taxonomy", stdout=StringIO())


def hero(html: str) -> str:
    start = html.index('<section class="ep-hero')
    return html[start : html.index("</section>", start)]


def hero_text(client, code: str, language: str) -> str:
    """The hero's words with the business type's own phrase taken out, spaces folded."""
    response = _page(client, code, language=language)
    phrase = response.context["industry"]["subject"]
    return " ".join(strip_tags(hero(response.content.decode())).split()).replace(phrase, "{type}")


@LANGUAGES
@pytest.mark.parametrize("code", ["bar", "pub", "restaurant", "hair_salon"])
def test_the_hero_paints_the_business_types_own_description(client, taxonomy, code, language):
    description = getattr(BusinessType.objects.get(code=code), f"description_{language}")
    html = hero(_page(client, code, language=language).content.decode())

    assert description
    assert f"<p {NOTE_CLASS}>{description}</p>" in html


def test_a_business_type_without_a_description_paints_no_small_print(client, salon, entry_plan):
    assert NOTE_CLASS not in hero(_page(client).content.decode())


@LANGUAGES
def test_a_bar_and_a_pub_no_longer_read_the_same(client, taxonomy, language):
    assert hero_text(client, "bar", language) != hero_text(client, "pub", language)


@LANGUAGES
def test_without_their_descriptions_a_bar_and_a_pub_read_the_same(client, taxonomy, language):
    """Control: the description is what tells the two apart, so the comparison above is not passing for another
    reason."""
    BusinessType.objects.filter(code__in=["bar", "pub"]).update(description_en="", description_es="")

    assert hero_text(client, "bar", language) == hero_text(client, "pub", language)
