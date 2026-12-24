"""Who may crawl what: the private half of erplora.com is never indexable.

robots.txt (``public/seo.py``, ``test_seo.py``) is only a polite request; the ``X-Robots-Tag``
header is the enforcement. In saas-next the private half is the account and sign-in flows (allauth,
its headless API, the jump to a hub), the API, the internal calls, the admin and every page of the
Ionic Vue SPA, which is the account panel: none of it belongs in a search index.
"""

import pytest

from public.crawlers import (
    ANSWER_ENGINE_AGENTS,
    NOINDEX_HEADER,
    is_private,
    private_prefixes,
)

HOST = "localhost:8001"


def test_the_private_prefixes_are_those_of_saas_next():
    assert private_prefixes() == (
        "/admin/",
        "/api/",
        "/internal/",
        "/_allauth/",
        "/accounts/",
        "/auth/",
        "/hub-login/",
        "/webhooks/",
        "/whatsapp/",
        "/launch",
        "/login",
        "/password/reset",
        "/verify-email",
        "/2fa",
        "/reauthenticate",
        "/dashboard",
        "/businesses",
        "/account",
        "/billing",
        "/store",
        "/report-a-problem",
    )


def test_the_answer_engines_are_named_one_by_one():
    """Named explicitly, so a managed robots.txt upstream cannot silently speak for us."""
    assert ANSWER_ENGINE_AGENTS == (
        "OAI-SearchBot",
        "ChatGPT-User",
        "PerplexityBot",
        "Perplexity-User",
        "ClaudeBot",
        "Claude-User",
        "Google-Extended",
        "Applebot-Extended",
        "GPTBot",
        "CCBot",
        "meta-externalagent",
        "Amazonbot",
        "Bytespider",
    )


@pytest.mark.django_db
@pytest.mark.parametrize(
    "path",
    [
        "/admin/",
        "/accounts/login/",
        "/hub-login/",
        "/api/nope",
        "/_allauth/nope",
        "/webhooks/stripe/",
        # The panel's old addresses, now 301s to it: a redirect to the
        # panel is still a URL a crawler can index, as it was when the SPA answered them.
        "/businesses",
        "/account/profile?surface=account",
        "/store/plans?business=1",
        "/billing",
        "/report-a-problem",
        "/dashboard/",
    ],
)
def test_the_private_paths_carry_noindex(client, path):
    """A redirect to the login is still a URL a crawler can index: the header rides on it too."""
    response = client.get(path, HTTP_HOST=HOST, follow=False)

    assert (
        response.get("X-Robots-Tag") == NOINDEX_HEADER == "noindex, nofollow, noarchive"
    )


@pytest.mark.django_db
@pytest.mark.usefixtures("spa_manifest")
@pytest.mark.parametrize(
    "path", ["/login/error", "/launch", "/2fa", "/a-panel-page-not-built-yet"]
)
def test_every_page_of_the_spa_carries_noindex(client, path):
    """The SPA is the account panel: a page it gains later is private without touching this list."""
    response = client.get(path, HTTP_HOST=HOST)

    assert response.status_code == 200
    assert response.get("X-Robots-Tag") == NOINDEX_HEADER


@pytest.mark.django_db
def test_the_public_files_stay_indexable(client):
    response = client.get("/robots.txt", HTTP_HOST=HOST)

    assert response.status_code == 200
    assert response.get("X-Robots-Tag") is None


@pytest.mark.django_db
@pytest.mark.parametrize("path", ["/es/", "/es/precios/", "/es/legal/condiciones/", "/en/", "/en/pricing/"])
def test_the_spanish_pages_stay_indexable(client, path):
    response = client.get(path, HTTP_HOST=HOST)

    assert response.status_code == 200
    assert response.get("X-Robots-Tag") is None


@pytest.mark.django_db
@pytest.mark.usefixtures("spa_manifest")
@pytest.mark.parametrize("prefix", private_prefixes())
def test_nothing_private_answers_under_a_language(client, prefix):
    """robots.txt keeps out the private half at its one address: none of it lives under a language."""
    assert client.get(f"/es{prefix}", HTTP_HOST=HOST).status_code == 404
    assert client.get(f"/en{prefix}", HTTP_HOST=HOST).status_code == 404


def test_is_private_needs_the_path_or_the_spa_route(rf):
    """Unit cover: a public path resolved to a public route is not private."""
    request = rf.get("/robots.txt")
    request.resolver_match = None

    assert is_private(request) is False
    assert is_private(rf.get("/login")) is True


@pytest.mark.django_db
@pytest.mark.usefixtures("spa_manifest")
@pytest.mark.parametrize(
    "path", ["/en/", "/en/features/", "/robots.txt", "/llms.txt", "/sitemap.xml", "/login", "/accounts/login/"]
)
def test_disabled_indexing_marks_every_response_noindex(client, settings, path):
    """Disabling indexing protects even public pages, regardless of the metric label."""
    settings.ERPLORA_ENVIRONMENT = "prod"
    settings.PUBLIC_INDEXING_ENABLED = False

    response = client.get(path, HTTP_HOST=HOST)

    assert response.get("X-Robots-Tag") == NOINDEX_HEADER
