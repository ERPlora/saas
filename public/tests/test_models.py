"""What the public web keeps in the SaaS's database: what IndexNow last accepted for each address."""

import pytest
from django.db import IntegrityError
from django.utils import timezone

from public.models import IndexNowSubmission

pytestmark = pytest.mark.django_db

URL = "https://erplora.com/en/about/"


def test_each_address_is_kept_once():
    IndexNowSubmission.objects.create(url=URL, fingerprint="a" * 64, submitted_at=timezone.now())

    with pytest.raises(IntegrityError):
        IndexNowSubmission.objects.create(url=URL, fingerprint="b" * 64, submitted_at=timezone.now())


def test_its_key_is_a_uuidv7():
    row = IndexNowSubmission.objects.create(url=URL, fingerprint="a" * 64, submitted_at=timezone.now())

    assert row.pk.version == 7
