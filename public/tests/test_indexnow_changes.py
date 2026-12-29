"""IndexNow is told only what changed since the last batch it accepted: the new addresses, the ones whose page says
something else and the ones gone from the sitemaps. A day with nothing new calls nobody, and a batch IndexNow does not
take is remembered as not sent, so the next run sends it again. A fingerprint kept from an older recipe of
``public.fingerprints`` cannot tell whether the page changed: it is replaced with today's, and the page is not sent.
"""

import logging

import pytest
import requests

from public import fingerprints, indexnow
from public.models import IndexNowSubmission
from public.sitemaps import StaticPagesSitemap

pytestmark = pytest.mark.django_db

KEY = "0123456789abcdef0123456789abcdef"
HOST = "erplora.com"


@pytest.fixture(autouse=True)
def configured(settings):
    settings.INDEXNOW_KEY = KEY
    settings.ALLOWED_HOSTS = [HOST, f"www.{HOST}"]


@pytest.fixture
def pages(monkeypatch):
    """Which pages the sitemaps list: their URL names."""

    def listed(*names: str) -> list[str]:
        monkeypatch.setattr(StaticPagesSitemap, "pages", tuple((name, 0.5) for name in names))
        return indexnow.public_urls(HOST)

    return listed


@pytest.fixture
def sent(monkeypatch):
    """The URL list of each call to IndexNow's API, answered 200."""
    batches = []

    def fake_post(url, json, timeout, headers):
        batches.append(json["urlList"])
        return type("Answer", (), {"status_code": 200, "text": ""})()

    monkeypatch.setattr(indexnow.requests, "post", fake_post)
    return batches


def kept() -> dict[str, str]:
    return dict(IndexNowSubmission.objects.values_list("url", "fingerprint"))


def test_the_first_run_sends_every_page_and_remembers_each(pages, sent):
    urls = pages("public:about", "public:legal_notice")

    assert indexnow.submit_sitemap_urls(HOST) == len(urls)

    assert sent == [urls]
    assert sorted(kept()) == sorted(urls)


def test_with_nothing_changed_indexnow_is_not_called(pages, sent, caplog):
    pages("public:about", "public:legal_notice")
    indexnow.submit_sitemap_urls(HOST)

    with caplog.at_level(logging.INFO, logger="public.indexnow"):
        assert indexnow.submit_sitemap_urls(HOST) == 0

    assert len(sent) == 1
    assert any("no page changed" in record.getMessage() for record in caplog.records)


def test_a_page_that_changed_is_the_only_one_sent(pages, sent):
    urls = pages("public:about", "public:legal_notice")
    indexnow.submit_sitemap_urls(HOST)
    changed = urls[0]
    before = kept()
    IndexNowSubmission.objects.filter(url=changed).update(fingerprint="0" * 64)

    assert indexnow.submit_sitemap_urls(HOST) == 1

    assert sent[-1] == [changed]
    assert kept() == before


def test_a_new_page_is_sent(pages, sent):
    old = pages("public:about")
    indexnow.submit_sitemap_urls(HOST)
    new = [url for url in pages("public:about", "public:legal_notice") if url not in old]

    indexnow.submit_sitemap_urls(HOST)

    assert new and sent[-1] == new


def test_a_page_gone_from_the_sitemaps_is_sent_once_and_forgotten(pages, sent):
    both = pages("public:about", "public:legal_notice")
    indexnow.submit_sitemap_urls(HOST)
    stays = pages("public:about")
    gone = [url for url in both if url not in stays]

    assert indexnow.submit_sitemap_urls(HOST) == len(gone)
    assert sorted(sent[-1]) == sorted(gone)
    assert sorted(kept()) == sorted(stays)

    assert indexnow.submit_sitemap_urls(HOST) == 0
    assert len(sent) == 2


def test_a_build_that_links_other_files_sends_nothing(pages, sent, rebuild_public_entry):
    pages("public:about", "public:legal_notice")
    indexnow.submit_sitemap_urls(HOST)
    rebuild_public_entry()

    assert indexnow.submit_sitemap_urls(HOST) == 0

    assert len(sent) == 1


def test_a_page_whose_text_changed_is_sent_that_day_and_one_that_only_looks_different_is_not(pages, sent, monkeypatch):
    urls = pages("public:about", "public:legal_notice")
    indexnow.submit_sitemap_urls(HOST)
    read = fingerprints._read
    text, look = ("</h1>", " and a new line</h1>"), ("<body", '<body data-look="other"')

    def read_edited(url, host):
        old, new = text if url == urls[0] else look
        html = read(url, host)
        assert old in html, f"the control: the page has {old!r}"
        return html.replace(old, new)

    monkeypatch.setattr(fingerprints, "_read", read_edited)

    assert indexnow.submit_sitemap_urls(HOST) == 1

    assert sent[-1] == [urls[0]]


def broken(*args, **kwargs):
    raise RuntimeError("the template blew up")


def rejected(url, json, timeout, headers):
    return type("Answer", (), {"status_code": 429, "text": ""})()


def unanswered(url, json, timeout, headers):
    raise requests.ConnectionError("no route to host")


def test_a_page_that_does_not_answer_is_neither_sent_nor_taken_for_gone(pages, sent, monkeypatch):
    about = pages("public:about")
    both = pages("public:about", "public:legal_notice")
    legal = [url for url in both if url not in about]
    indexnow.submit_sitemap_urls(HOST)
    IndexNowSubmission.objects.update(fingerprint="0" * 64)
    monkeypatch.setattr("public.company.render", broken)

    indexnow.submit_sitemap_urls(HOST)

    assert sent[-1] == legal
    assert sorted(kept()) == sorted(both)
    assert all(kept()[url] == "0" * 64 for url in about), "what did not answer is not remembered as sent"


@pytest.mark.parametrize("fake_post", [rejected, unanswered], ids=["rejected", "unanswered"])
def test_a_batch_indexnow_does_not_take_is_remembered_as_not_sent(pages, sent, monkeypatch, fake_post):
    urls = pages("public:about", "public:legal_notice")
    indexnow.submit_sitemap_urls(HOST)
    IndexNowSubmission.objects.filter(url=urls[0]).update(fingerprint="0" * 64)
    before = kept()
    accepting = indexnow.requests.post
    monkeypatch.setattr(indexnow.requests, "post", fake_post)

    with pytest.raises(indexnow.SubmissionFailed):
        indexnow.submit_sitemap_urls(HOST)

    assert kept() == before
    monkeypatch.setattr(indexnow.requests, "post", accepting)
    assert indexnow.submit_sitemap_urls(HOST) == 1
    assert sent[-1] == [urls[0]]


def test_what_was_sent_for_another_host_is_neither_resent_nor_taken_for_gone(pages, sent):
    pages("public:about")
    indexnow.submit_sitemap_urls(f"www.{HOST}")

    urls = indexnow.public_urls(HOST)
    assert indexnow.submit_sitemap_urls(HOST) == len(urls)

    assert sent[-1] == urls
    assert len(kept()) == 2 * len(urls)


def test_pages_kept_with_an_older_recipe_are_fingerprinted_again_and_not_sent(pages, sent, caplog):
    urls = pages("public:about", "public:legal_notice")
    indexnow.submit_sitemap_urls(HOST)
    today = kept()
    sent_at = dict(IndexNowSubmission.objects.values_list("url", "submitted_at"))
    IndexNowSubmission.objects.update(fingerprint="0" * 64, recipe=fingerprints.RECIPE - 1)

    with caplog.at_level(logging.INFO, logger="public.indexnow"):
        assert indexnow.submit_sitemap_urls(HOST) == 0

    assert len(sent) == 1
    assert kept() == today
    assert set(IndexNowSubmission.objects.values_list("recipe", flat=True)) == {fingerprints.RECIPE}
    assert dict(IndexNowSubmission.objects.values_list("url", "submitted_at")) == sent_at, "they were not sent"
    assert any(f"{len(urls)} pages" in record.getMessage() for record in caplog.records)
    assert indexnow.submit_sitemap_urls(HOST) == 0


def test_with_an_older_recipe_a_new_page_and_one_gone_are_still_sent(pages, sent):
    both = pages("public:about", "public:legal_notice")
    indexnow.submit_sitemap_urls(HOST)
    IndexNowSubmission.objects.update(recipe=fingerprints.RECIPE - 1)
    now = pages("public:about", "public:privacy")
    gone = [url for url in both if url not in now]
    new = [url for url in now if url not in both]

    assert indexnow.submit_sitemap_urls(HOST) == len(new) + len(gone)

    assert sorted(sent[-1]) == sorted(new + gone)
