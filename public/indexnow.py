"""IndexNow: push the public URLs to Bing the day they change.

Being allowed to crawl is not being crawled: a young domain waits weeks for a spontaneous recrawl, and IndexNow is
one HTTP call that gets the page fetched in hours. ChatGPT search leans on Bing's index, so this is
the shortest path from «we published a page» to «an assistant can cite it».

Two halves, both mandatory: the key file at ``/<key>.txt`` (proof we control the domain) and the
submission carrying the same key. With ``INDEXNOW_KEY`` empty the whole thing is inert on purpose.
The daily run is the ``indexnow_submit`` command in a scheduled ECS task.

The protocol is for added, updated and deleted URLs only (https://www.indexnow.org/faq: «Do not resubmit unchanged
URLs»), so each run sends the new addresses, the ones whose page changed (``public.fingerprints``) and the ones gone
from the sitemaps since the last batch IndexNow accepted, which the SaaS's database remembers.
"""

from __future__ import annotations

import logging
from urllib.parse import urlsplit

import requests
from django.conf import settings
from django.http import Http404, HttpRequest, HttpResponse
from django.views.decorators.http import require_safe

from public import fingerprints, queries, services
from public.crawlers import private_prefixes
from public.sitemaps import SITEMAPS

logger = logging.getLogger(__name__)

ENDPOINT = "https://api.indexnow.org/indexnow"
TIMEOUT_SECONDS = 15


def key() -> str:
    return (settings.INDEXNOW_KEY or "").strip()


def public_urls(host: str) -> list[str]:
    """Every public URL worth pushing, from the same sitemaps the crawlers read (two hand-kept
    lists drift), each built on ``host``: one off-host URL makes IndexNow reject the batch."""
    urls: list[str] = []
    for sitemap_class in SITEMAPS.values():
        for entry in sitemap_class(host).get_urls():
            url = entry["location"]
            location = urlsplit(url).path
            # The last gate before we actively announce a URL to a search engine.
            if location.startswith(private_prefixes()):
                logger.warning(
                    "indexnow: skipping a private path from the sitemap: %s", location
                )
                continue
            if url not in urls:
                urls.append(url)
    return urls


class SubmissionFailed(Exception):
    """IndexNow did not take the batch: it answered with a rejection, or never answered.

    Its message carries the HTTP status or the kind of network error, never the key."""


def _redacted(text: str, api_key: str) -> str:
    """``text`` without the key: an answer or a library error may echo the payload back."""
    return text.replace(api_key, "[INDEXNOW_KEY]")


def submit_sitemap_urls(host: str) -> int | None:
    """Tell IndexNow what changed on ``host`` since the last batch it accepted; how many URLs were sent.

    ``None`` when nothing was attempted (no key, the legitimate state in development, or no URLs), logged; 0 when no
    page changed, logged, and IndexNow is not called. A rejected or unanswered submission raises ``SubmissionFailed``
    after logging it and remembers nothing, so the next run sends the same URLs again: the daily command turns it
    into a failed exit, the only thing its alarm sees."""
    api_key = key()
    if not api_key:
        logger.info("indexnow: INDEXNOW_KEY is not set, nothing submitted")
        return None
    urls = public_urls(host)
    if not urls:
        logger.warning("indexnow: the sitemaps produced no URLs, nothing submitted")
        return None
    current = fingerprints.page_fingerprints(urls, host)
    known = queries.indexnow_fingerprints(host, recipe=fingerprints.RECIPE)
    outdated = _fingerprinted_again(host, current, known)
    changed = {url: fp for url, fp in current.items() if url not in outdated and known.get(url) != fp}
    gone = sorted(set(known) - set(urls))
    if not changed and not gone:
        logger.info("indexnow: no page changed on %s since the last submission (%s read)", host, len(current))
        return 0
    batch = [*changed, *gone]
    _post(host, api_key, batch)
    services.record_indexnow_submission(changed, gone, recipe=fingerprints.RECIPE)
    logger.info(
        "indexnow: submitted %s URLs for %s (%s new or changed, %s gone, %s unchanged)",
        len(batch),
        host,
        len(changed),
        len(gone),
        len(current) - len(changed),
    )
    return len(batch)


def _fingerprinted_again(host: str, current: dict[str, str], known: dict[str, str | None]) -> dict[str, str]:
    """The pages IndexNow already has whose kept fingerprint an older recipe computed: they get today's, and are not
    sent, since nothing says they changed."""
    outdated = {url: fp for url, fp in current.items() if url in known and known[url] is None}
    if outdated:
        services.record_indexnow_fingerprints(outdated, recipe=fingerprints.RECIPE)
        logger.info(
            "indexnow: %s pages of %s kept from an older fingerprint recipe, fingerprinted again and not sent",
            len(outdated),
            host,
        )
    return outdated


def _post(host: str, api_key: str, urls: list[str]) -> None:
    """One batch to IndexNow; ``SubmissionFailed``, logged, unless it answers 200 or 202."""
    payload = {
        "host": host,
        "key": api_key,
        "keyLocation": f"https://{host}/{api_key}.txt",
        "urlList": urls,
    }
    try:
        response = requests.post(
            ENDPOINT,
            json=payload,
            timeout=TIMEOUT_SECONDS,
            headers={"Content-Type": "application/json; charset=utf-8"},
        )
    except requests.RequestException as error:
        logger.error(
            "indexnow: the submission did not reach %s (%s)",
            ENDPOINT,
            _redacted(str(error), api_key),
        )
        raise SubmissionFailed(
            f"the submission did not reach {ENDPOINT} ({type(error).__name__})"
        ) from None
    if response.status_code not in (200, 202):
        logger.error(
            "indexnow: submission rejected with %s (%s)",
            response.status_code,
            _redacted(response.text or "", api_key)[:200],
        )
        raise SubmissionFailed(
            f"the submission was rejected with HTTP {response.status_code}"
        )


@require_safe
def key_file(request: HttpRequest, requested_key: str) -> HttpResponse:
    """``GET /<key>.txt``: the ownership proof, served only for OUR key (matching any key would
    hand anybody a verified key file for our domain)."""
    api_key = key()
    if not api_key or requested_key != api_key:
        raise Http404
    return HttpResponse(api_key, content_type="text/plain; charset=utf-8")
