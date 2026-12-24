"""Writes of the public web: what IndexNow was last told about each address."""

from django.db import transaction
from django.utils import timezone

from public.models import IndexNowSubmission


def record_indexnow_submission(fingerprints: dict[str, str], gone: list[str]) -> None:
    """Once IndexNow accepted a batch: remember the fingerprint of each page sent and forget each address sent because
    it left the sitemaps. Never before the acceptance, so a failed submission is sent again the next day."""
    now = timezone.now()
    with transaction.atomic():
        IndexNowSubmission.objects.bulk_create(
            [
                IndexNowSubmission(url=url, fingerprint=fingerprint, submitted_at=now)
                for url, fingerprint in fingerprints.items()
            ],
            update_conflicts=True,
            unique_fields=["url"],
            update_fields=["fingerprint", "submitted_at"],
        )
        IndexNowSubmission.objects.filter(url__in=gone).delete()
