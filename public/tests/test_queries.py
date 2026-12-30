"""Reads of the public web as operations: ``public.app.release``.

``GET /api/v1/app/release/`` is a ninja route bound to this query, so the route, the API keys and any later caller
run the same function. The version comes from ``public.appdist.published_release`` (the bucket read and its cache);
the query neither touches the ORM nor needs a permission: the installed app asks before any account exists.
"""

from unittest.mock import patch

import pytest
from django.utils import timezone
from live.context import OperationContext, Scope
from live.operations import get

from public import queries
from public.models import IndexNowSubmission
from public.schemas import AppReleaseIn

pytestmark = pytest.mark.django_db


def visitor():
    return OperationContext(scope=Scope("user", "anonymous"), actor=None, language="en")


def test_the_operation_is_a_query_open_to_anyone():
    operation = get("public.app.release")

    assert operation.kind == "query"
    assert operation.permission is None
    assert operation is queries.app_release


def test_it_answers_the_published_version():
    with patch("public.appdist.published_release", return_value="1.4.0"):
        result = queries.app_release(visitor(), AppReleaseIn())

    assert result.version == "1.4.0"


def test_it_answers_null_when_the_version_is_unknown():
    with patch("public.appdist.published_release", return_value=None):
        result = queries.app_release(visitor(), AppReleaseIn())

    assert result.version is None


def test_it_asks_for_the_current_time_bucket(monkeypatch):
    """The bucket is ``time() // RELEASE_CACHE_TTL``: the cache key that expires the reading."""
    from public import appdist

    monkeypatch.setattr(queries.time, "time", lambda: appdist.RELEASE_CACHE_TTL * 7 + 5)
    with patch("public.appdist.published_release", return_value=None) as release:
        queries.app_release(visitor(), AppReleaseIn())

    release.assert_called_once_with(7)


def test_what_indexnow_last_accepted_is_read_for_one_host_only():
    now = timezone.now()
    IndexNowSubmission.objects.create(url="https://erplora.com/en/about/", fingerprint="a" * 64, submitted_at=now)
    IndexNowSubmission.objects.create(url="https://erplora.com.evil.test/about/", fingerprint="e" * 64, submitted_at=now)
    IndexNowSubmission.objects.create(url="https://www.erplora.com/en/about/", fingerprint="w" * 64, submitted_at=now)

    assert queries.indexnow_fingerprints("erplora.com", recipe=1) == {"https://erplora.com/en/about/": "a" * 64}


def test_a_fingerprint_another_recipe_computed_is_read_as_unknown():
    now = timezone.now()
    IndexNowSubmission.objects.create(url="https://erplora.com/en/about/", fingerprint="a" * 64, submitted_at=now)
    IndexNowSubmission.objects.create(
        url="https://erplora.com/en/pricing/", fingerprint="p" * 64, recipe=2, submitted_at=now
    )

    assert queries.indexnow_fingerprints("erplora.com", recipe=2) == {
        "https://erplora.com/en/about/": None,
        "https://erplora.com/en/pricing/": "p" * 64,
    }
