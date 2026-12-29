"""The fingerprint of a public page: what tells the daily IndexNow run that a page changed.

A page is read as a crawler reads it, through the whole middleware stack at its own address. The fingerprint covers
what a search engine reads of it: the title, the description and the robots rule, the canonical and language
addresses, the structured data, the text, where its links lead and what its images show. The look and the build do
not count: the classes, the inline styles and scripts, the stylesheets and scripts the build links and their names,
the per-response tokens and how the template lays the markup out.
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
PAGE = """<!DOCTYPE html><html lang="en"><head>
<title>Plans and prices</title>
<meta name="description" content="Every plan with VeriFactu included.">
<meta name="robots" content="index, follow">
<meta name="theme-color" content="#0091ce">
<link rel="canonical" href="https://erplora.com/en/pricing/">
<link rel="alternate" hreflang="es" href="https://erplora.com/es/pricing/">
<script nonce="n1">document.documentElement.classList.add('ep-js');</script>
<link rel="stylesheet" href="/static/assets/public-abc123.css">
<script type="module" src="/static/assets/public-abc123.js" nonce="n1"></script>
<script type="application/ld+json">{"@type": "Product", "name": "ERPlora", "offers": {"price": "0"},
"logo": "https://erplora.com/static/public/img/logo.abc123.png"}</script>
</head><body>
<nav class="ep-navbar"><a class="ep-link" href="/en/pricing/">Pricing</a></nav>
<main><h1 class="ep-title">Plans and prices</h1>
<img srcset="/static/img/hero-abc123.webp 1x, /static/img/hero-abc123@2x.webp 2x" alt="A till on a counter">
<script nonce="n1">var CSRF = "t1";</script>
<p style="margin: 0">Start for free.</p>
<form><input type="hidden" name="csrfmiddlewaretoken" value="t1"></form>
<style nonce="n1">.ep-title { color: #0091ce; }</style>
</main></body></html>"""

STYLESHEET = '<link rel="stylesheet" href="/static/assets/public-abc123.css">'


def edited(*replacements: tuple[str, str]) -> str:
    page = PAGE
    for old, new in replacements:
        assert page.count(old) >= 1, f"the control: the page has {old!r}"
        page = page.replace(old, new)
    return page


@pytest.fixture(autouse=True)
def allowed_host(settings):
    settings.ALLOWED_HOSTS = [HOST]


def address(name: str, language: str = "en") -> str:
    with translation.override(language):
        return f"https://{HOST}{reverse(name)}"


def rendered(url: str) -> str:
    return Client().get(urlsplit(url).path, headers={"host": HOST}, secure=True).content.decode()


@pytest.mark.parametrize(
    "replacements",
    [
        pytest.param([('nonce="n1"', 'nonce="n2"'), ('"t1"', '"t2"')], id="the tokens of each response"),
        pytest.param([("abc123", "def456")], id="a new build of the static files"),
        pytest.param(
            [
                (
                    STYLESHEET,
                    '<link rel="stylesheet" href="/static/assets/fonts-aaa111.css">\n'
                    + STYLESHEET
                    + '\n<link rel="modulepreload" href="/static/assets/shared-bbb222.js" nonce="n1">',
                )
            ],
            id="other stylesheets and scripts linked by the build",
        ),
        pytest.param(
            [
                ('class="ep-title"', 'class="ep-title ep-title--strong"'),
                ('style="margin: 0"', 'style="margin: 1rem"'),
                ("#0091ce", "#0070a8"),
            ],
            id="another look",
        ),
        pytest.param([("classList.add('ep-js')", "classList.add('ep-js', 'ep-motion')")], id="an inline script"),
        pytest.param([("\n", "\n    "), ("><", ">\n  <")], id="the markup laid out otherwise"),
        pytest.param(
            [("Plans and prices</h1>", "Plans <span>and</span> prices</h1>"), ("for free", "<strong>for</strong> free")],
            id="words wrapped in a tag",
        ),
    ],
)
def test_what_a_search_engine_does_not_read_is_not_a_change(replacements):
    assert fingerprints.fingerprint(edited(*replacements)) == fingerprints.fingerprint(PAGE)


@pytest.mark.parametrize(
    "replacements",
    [
        pytest.param([("<title>Plans and prices", "<title>Plans, prices and VeriFactu")], id="the title"),
        pytest.param([("VeriFactu included.", "VeriFactu and support included.")], id="the description"),
        pytest.param([('content="index, follow"', 'content="noindex"')], id="the robots rule"),
        pytest.param([("com/en/pricing/", "com/en/plans/")], id="the canonical address"),
        pytest.param([("com/es/pricing/", "com/es/precios/")], id="the address in the other language"),
        pytest.param([('"price": "0"', '"price": "29"')], id="the structured data"),
        pytest.param([("Start for free.", "Start for free, no card needed.")], id="the text"),
        pytest.param([('href="/en/pricing/">Pricing', 'href="/en/features/">Pricing')], id="where a link leads"),
        pytest.param([('alt="A till on a counter"', 'alt="A till and a printer"')], id="what an image shows"),
    ],
)
def test_what_a_search_engine_reads_is_a_change(replacements):
    assert fingerprints.fingerprint(edited(*replacements)) != fingerprints.fingerprint(PAGE)


def test_reading_a_page_another_way_comes_with_a_new_recipe():
    """The fingerprints kept in production were computed this way. Reading a page another way changes every one of
    them at once: raise ``RECIPE`` by one and write the new fingerprint here, in that same change, so the next run
    replaces the kept ones instead of sending the whole web."""
    assert (fingerprints.RECIPE, fingerprints.fingerprint(PAGE)) == (
        2,
        "074fb1eb487513ffc731f5fb59c6b5ceb9a4f3a21654ddaaf2444093c8bcebd7",
    )


def test_a_build_that_links_other_files_leaves_every_page_as_it_was(rebuild_public_entry):
    """The day the public entry's stylesheets were merged, every page linked another number of files and IndexNow
    was sent the whole web."""
    url = address("public:about")
    before = rendered(url)
    rebuild_public_entry()

    after = rendered(url)

    assert after.count("<link") > before.count("<link"), "the control: the new build links more files"
    assert fingerprints.fingerprint(after) == fingerprints.fingerprint(before)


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
