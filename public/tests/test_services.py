"""The write side of the public web: after IndexNow accepts a batch, what it was told is remembered; a fingerprint an
older recipe computed is replaced without counting the page as sent."""

from datetime import timedelta

import pytest
from django.utils import timezone

from public import services
from public.models import IndexNowSubmission

pytestmark = pytest.mark.django_db

ABOUT = "https://erplora.com/en/about/"
PRICING = "https://erplora.com/en/pricing/"
RECIPE = 2


def kept() -> dict[str, str]:
    return dict(IndexNowSubmission.objects.values_list("url", "fingerprint"))


def test_each_page_sent_is_remembered_with_its_fingerprint():
    services.record_indexnow_submission({ABOUT: "a" * 64, PRICING: "p" * 64}, gone=[], recipe=RECIPE)

    assert kept() == {ABOUT: "a" * 64, PRICING: "p" * 64}


def test_a_page_sent_again_keeps_one_row_with_its_new_fingerprint_and_time(monkeypatch):
    services.record_indexnow_submission({ABOUT: "a" * 64}, gone=[], recipe=RECIPE)
    first = IndexNowSubmission.objects.get(url=ABOUT)
    monkeypatch.setattr(services.timezone, "now", lambda: first.submitted_at + timedelta(days=1))

    services.record_indexnow_submission({ABOUT: "b" * 64}, gone=[], recipe=RECIPE)

    again = IndexNowSubmission.objects.get(url=ABOUT)
    assert again.pk == first.pk
    assert again.fingerprint == "b" * 64
    assert again.submitted_at == first.submitted_at + timedelta(days=1)


def test_an_address_sent_as_gone_is_forgotten():
    services.record_indexnow_submission({ABOUT: "a" * 64, PRICING: "p" * 64}, gone=[], recipe=RECIPE)

    services.record_indexnow_submission({}, gone=[PRICING], recipe=RECIPE)

    assert kept() == {ABOUT: "a" * 64}


def test_it_records_when_it_was_sent():
    before = timezone.now()

    services.record_indexnow_submission({ABOUT: "a" * 64}, gone=[], recipe=RECIPE)

    assert IndexNowSubmission.objects.get(url=ABOUT).submitted_at >= before


def test_each_page_sent_is_remembered_with_the_recipe_of_its_fingerprint():
    services.record_indexnow_submission({ABOUT: "a" * 64}, gone=[], recipe=1)

    services.record_indexnow_submission({ABOUT: "b" * 64, PRICING: "p" * 64}, gone=[], recipe=RECIPE)

    assert set(IndexNowSubmission.objects.values_list("recipe", flat=True)) == {RECIPE}


def test_a_fingerprint_of_an_older_recipe_is_replaced_without_counting_the_page_as_sent():
    services.record_indexnow_submission({ABOUT: "a" * 64, PRICING: "p" * 64}, gone=[], recipe=1)
    before = dict(IndexNowSubmission.objects.values_list("url", "submitted_at"))

    services.record_indexnow_fingerprints({ABOUT: "b" * 64}, recipe=RECIPE)

    assert sorted(IndexNowSubmission.objects.values_list("url", "fingerprint", "recipe")) == [
        (ABOUT, "b" * 64, RECIPE),
        (PRICING, "p" * 64, 1),
    ]
    assert dict(IndexNowSubmission.objects.values_list("url", "submitted_at")) == before
