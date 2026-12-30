"""What the public web keeps in the SaaS's database."""

import uuid

from django.db import models


class IndexNowSubmission(models.Model):
    """An address of the public web as IndexNow last accepted it, with the fingerprint of its page then
    (``public.fingerprints``). The daily run sends only the new addresses, the ones whose fingerprint changed and the
    ones gone from the sitemaps. Kept in the database and not in the cache, which may be emptied: without these rows
    every address is sent again, once. A fingerprint computed by an older recipe than ``public.fingerprints.RECIPE``
    cannot be compared with today's: the next run replaces it without sending the page."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid7, editable=False)
    url = models.URLField(max_length=500, unique=True)
    fingerprint = models.CharField(max_length=64)
    recipe = models.PositiveSmallIntegerField(db_default=1)
    submitted_at = models.DateTimeField()

    def __str__(self) -> str:
        return self.url
