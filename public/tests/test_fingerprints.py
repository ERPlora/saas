"""The fingerprint of a public page: what tells the daily IndexNow run that a page changed.

A page is read as a crawler reads it, through the whole middleware stack at its own address. Two responses of the same
page differ in the CSP nonce, the CSRF token and, after a build of the styles or the scripts, the names of the static
files: none of that is the page saying something new, so none of it changes the fingerprint.
"""

import logging
from urllib.parse import urlsplit

import pytest
from django.test import Client
from django.urls import reverse
from django.utils import translation

from public import fingerprints

pytestmark = pytest.mark.django_db

HOST = "erplora.com"
PAGE = """<html><head><script nonce="{nonce}" src="/static/assets/public-{build}.js"></script>
<link rel="stylesheet" href="/static/assets/public-{build}.css"></head>
<body><form><input type="hidden" name="csrfmiddlewaretoken" value="{token}"></form>
<img srcset="/static/img/hero-{build}.webp 1x, /static/img/hero-{build}@2x.webp 2x" alt="">
<a href="/en/pricing/">{says}</a></body></html>"""


def page(says="Plans and prices", nonce="n1", token="t1", build="abc123") -> str:
    return PAGE.format(says=says, nonce=nonce, token=token, build=build)


@pytest.fixture(autouse=True)
def allowed_host(settings):
    settings.ALLOWED_HOSTS = [HOST]


def address(name: str, language: str = "en") -> str:
    with translation.override(language):
        return f"https://{HOST}{reverse(name)}"


def rendered(url: str) -> str:
    return Client().get(urlsplit(url).path, headers={"host": HOST}, secure=True).content.decode()


def test_the_tokens_of_each_response_are_not_a_change():
    assert fingerprints.fingerprint(page(nonce="n1", token="t1")) == fingerprints.fingerprint(
        page(nonce="n2", token="t2")
    )


def test_a_new_build_of_the_static_files_is_not_a_change():
    assert fingerprints.fingerprint(page(build="abc123")) == fingerprints.fingerprint(page(build="def456"))


def test_what_the_page_says_is_a_change():
    assert fingerprints.fingerprint(page(says="Plans and prices")) != fingerprints.fingerprint(
        page(says="Plans, prices and VeriFactu")
    )


def test_where_a_link_leads_is_a_change():
    assert fingerprints.fingerprint(page()) != fingerprints.fingerprint(
        page().replace('href="/en/pricing/"', 'href="/en/features/"')
    )


class TestTheRealTokens:
    """With the random tokens of production, not the fixed ones every other test of the public web gets."""

    @pytest.fixture
    def fixed_response_tokens(self):
        """Overrides the autouse fixture of conftest.py for this class."""

    def test_two_responses_of_the_same_page_have_one_fingerprint(self):
        url = address("public:contact")
        first, second = rendered(url), rendered(url)

        assert first != second, "the control: each response draws its own tokens"
        assert fingerprints.fingerprint(first) == fingerprints.fingerprint(second)


def test_each_page_is_read_at_its_own_address_on_the_host():
    urls = [address("public:about"), address("public:about", "es")]

    assert fingerprints.page_fingerprints(urls, HOST) == {
        url: fingerprints.fingerprint(rendered(url)) for url in urls
    }


def test_a_page_that_does_not_answer_is_left_out_and_logged(caplog):
    about = address("public:about")
    missing = f"https://{HOST}{reverse('public:store_detail', kwargs={'app_id': 'no-such-app'})}"

    with caplog.at_level(logging.ERROR, logger="public.fingerprints"):
        found = fingerprints.page_fingerprints([missing, about], HOST)

    assert list(found) == [about]
    assert any(
        "/no-such-app/" in record.getMessage() and "404" in record.getMessage()
        for record in caplog.records
        if record.name == "public.fingerprints"
    )


def test_a_page_that_breaks_does_not_stop_the_others(monkeypatch, caplog):
    def broken(*args, **kwargs):
        raise RuntimeError("the template blew up")

    monkeypatch.setattr("public.company.render", broken)
    about, legal = address("public:about"), address("public:legal_notice")

    with caplog.at_level(logging.ERROR, logger="public.fingerprints"):
        found = fingerprints.page_fingerprints([about, legal], HOST)

    assert list(found) == [legal]
    assert any("500" in record.getMessage() for record in caplog.records if record.name == "public.fingerprints")
