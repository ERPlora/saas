"""The write side of the public web: after IndexNow accepts a batch, what it was told is remembered."""

from datetime import timedelta

import pytest
from django.utils import timezone

from public import services
from public.models import IndexNowSubmission

pytestmark = pytest.mark.django_db

ABOUT = "https://erplora.com/en/about/"
PRICING = "https://erplora.com/en/pricing/"


def kept() -> dict[str, str]:
    return dict(IndexNowSubmission.objects.values_list("url", "fingerprint"))


def test_each_page_sent_is_remembered_with_its_fingerprint():
    services.record_indexnow_submission({ABOUT: "a" * 64, PRICING: "p" * 64}, gone=[])

    assert kept() == {ABOUT: "a" * 64, PRICING: "p" * 64}


def test_a_page_sent_again_keeps_one_row_with_its_new_fingerprint_and_time(monkeypatch):
    services.record_indexnow_submission({ABOUT: "a" * 64}, gone=[])
    first = IndexNowSubmission.objects.get(url=ABOUT)
    monkeypatch.setattr(services.timezone, "now", lambda: first.submitted_at + timedelta(days=1))

    services.record_indexnow_submission({ABOUT: "b" * 64}, gone=[])

    again = IndexNowSubmission.objects.get(url=ABOUT)
    assert again.pk == first.pk
    assert again.fingerprint == "b" * 64
    assert again.submitted_at == first.submitted_at + timedelta(days=1)


def test_an_address_sent_as_gone_is_forgotten():
    services.record_indexnow_submission({ABOUT: "a" * 64, PRICING: "p" * 64}, gone=[])

    services.record_indexnow_submission({}, gone=[PRICING])

    assert kept() == {ABOUT: "a" * 64}


def test_it_records_when_it_was_sent():
    before = timezone.now()

    services.record_indexnow_submission({ABOUT: "a" * 64}, gone=[])

    assert IndexNowSubmission.objects.get(url=ABOUT).submitted_at >= before
