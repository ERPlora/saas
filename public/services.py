"""Writes of the public web: what IndexNow was last told about each address."""

from django.db import transaction
from django.utils import timezone

from public.models import IndexNowSubmission


def record_indexnow_submission(fingerprints: dict[str, str], gone: list[str], *, recipe: int) -> None:
    """Once IndexNow accepted a batch: remember the fingerprint of each page sent, and the recipe that computed it, and
    forget each address sent because it left the sitemaps. Never before the acceptance, so a failed submission is sent
    again the next day."""
    now = timezone.now()
    with transaction.atomic():
        IndexNowSubmission.objects.bulk_create(
            [
                IndexNowSubmission(url=url, fingerprint=fingerprint, recipe=recipe, submitted_at=now)
                for url, fingerprint in fingerprints.items()
            ],
            update_conflicts=True,
            unique_fields=["url"],
            update_fields=["fingerprint", "recipe", "submitted_at"],
        )
        IndexNowSubmission.objects.filter(url__in=gone).delete()


def record_indexnow_fingerprints(fingerprints: dict[str, str], *, recipe: int) -> None:
    """Replace the fingerprints an older recipe computed with today's, without counting the pages as sent: the old
    ones cannot tell whether a page changed, and sending them all would resend the whole web."""
    rows = list(IndexNowSubmission.objects.filter(url__in=fingerprints))
    for row in rows:
        row.fingerprint, row.recipe = fingerprints[row.url], recipe
    IndexNowSubmission.objects.bulk_update(rows, ["fingerprint", "recipe"])
