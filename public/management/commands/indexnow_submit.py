"""Tell IndexNow which public sitemap URLs are new, changed or gone since the last batch it accepted.

Safe to run repeatedly: a run with nothing changed calls nobody.

Only with PUBLIC_INDEXING_ENABLED: otherwise nothing is announced to a search engine,
and asking for it is an error, not a quiet no-op.

It runs daily in a scheduled ECS task whose alarm (aws ``task_failed``) only sees the exit code, so a
submission IndexNow rejects or never answers is a failed exit too (PUBLIC-F14); no key is not."""

from __future__ import annotations

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from public import indexnow


class Command(BaseCommand):
    help = (
        "Submit to IndexNow (Bing, Yandex) the public sitemap URLs that are new, changed or gone since the last "
        "accepted submission. No-op without INDEXNOW_KEY."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--host",
            default=None,
            help="Public host to submit for (default: PUBLIC_HOST).",
        )

    def handle(self, *args, **options):
        if not settings.PUBLIC_INDEXING_ENABLED:
            raise CommandError(
                "PUBLIC_INDEXING_ENABLED is disabled: nothing submitted"
            )
        host = options["host"] or settings.PUBLIC_HOST
        try:
            count = indexnow.submit_sitemap_urls(host=host)
        except indexnow.SubmissionFailed as error:
            raise CommandError(
                f"IndexNow: nothing submitted for {host}: {error}"
            ) from None
        if count is None:
            # Not an error exit: no key is a legitimate state (development), and the reason is in
            # the log. But it must never look like success.
            self.stdout.write(
                self.style.WARNING(
                    f"IndexNow: nothing submitted for {host}, see the log"
                )
            )
        elif count:
            self.stdout.write(
                self.style.SUCCESS(f"IndexNow: {count} URLs submitted for {host}")
            )
        else:
            self.stdout.write(
                f"IndexNow: no page changed on {host} since the last submission, nothing submitted"
            )
