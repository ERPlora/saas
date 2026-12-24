"""The public web's routes (``public/urls.py``) and how the project mounts them (``config/urls.py``): before the
SPA's catch-all, its first segments out of the SPA. Its pages (namespace ``public``) answer at an address per
language; the switcher and the files for machines, without a namespace, at one."""

import pytest
from django.urls import resolve, reverse

from config.urls import NON_SPA_PREFIXES
from public.urls import PUBLIC_PREFIXES

HOST = "localhost:8001"


@pytest.mark.parametrize(
    ("name", "path"),
    [
        ("set_language", "/set-language/"),
        ("robots_txt", "/robots.txt"),
        ("llms_txt", "/llms.txt"),
        ("sitemap", "/sitemap.xml"),
        # django-cookie-consent's own names, without a namespace: its templates reverse them so.
        ("cookie_consent_cookie_group_list", "/en/cookies/"),
        ("cookie_consent_accept", "/en/cookies/accept/"),
        ("cookie_consent_decline", "/en/cookies/decline/"),
        ("cookie_consent_status", "/en/cookies/status/"),
    ],
)
def test_the_public_routes(name, path):
    assert reverse(name) == path
    assert resolve(path).view_name == name


def test_the_indexnow_key_file_route():
    assert (
        reverse("indexnow_key", args=["0123456789abcdef"])
        == "/0123456789abcdef.txt"
    )


def test_robots_and_llms_win_over_the_key_file():
    assert resolve("/robots.txt").view_name == "robots_txt"
    assert resolve("/llms.txt").view_name == "llms_txt"


# Each first segment the public web serves (its pages' languages first) and the retired ones that must answer 404,
# never the SPA's shell.
PUBLIC_SEGMENTS = (
    "en",
    "es",
    "set-language",
    "robots.txt",
    "llms.txt",
    "sitemap.xml",
    "cookies",
    "legal",
    "pricing",
    "industries",
    "apps",
    "app",
    "devices",
    "about",
    "company",
    "collaborate",
    "blog",
    "careers",
    "press",
    "features",
    "security",
    "updates",
    "documentation",
    "support",
    "help",
    "guides",
    "contact",
    "download",
    "demo",
    "try",
    "marketplace",
    "solutions",
    "modules",
    "compliance",
)
#: The retired segments: only these two answer 404.
RETIRED_SEGMENTS = ("developers", "bridge")


@pytest.mark.parametrize("segment", [*PUBLIC_SEGMENTS, *RETIRED_SEGMENTS])
def test_the_public_segments_never_reach_the_spa(segment):
    assert segment in PUBLIC_PREFIXES
    assert segment in NON_SPA_PREFIXES


def test_the_public_web_declares_exactly_its_segments():
    """The app owns its first segments (public/urls.py); the project only mounts them."""
    assert sorted(PUBLIC_PREFIXES) == sorted((*PUBLIC_SEGMENTS, *RETIRED_SEGMENTS))


@pytest.mark.django_db
@pytest.mark.usefixtures("spa_manifest")
@pytest.mark.parametrize(
    "path", ["/developers/", "/bridge/", "/en/pricing/nope/"]
)
def test_a_retired_or_unknown_public_page_is_a_404_not_the_shell(client, path):
    response = client.get(path, HTTP_HOST=HOST)

    assert response.status_code == 404
    assert '<div id="app"></div>' not in response.content.decode()
