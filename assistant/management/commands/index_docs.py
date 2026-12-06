"""Keep the documentation the panel's assistant searches.

Every excerpt of the four sources of ``assistant.knowledge`` (the public help, the user documentation of the Hub's
apps, the customer's part of the panel's WORKBOOKs and the plans on sale) is kept in ``assistant.DocChunk``, one
source at a time and in one transaction each (``assistant.docs.index``): the new ones are written and the ones that
no longer exist go, each with the words Postgres searches it by, so no provider is called and none needs to be
configured. Idempotent by the hash of each excerpt: a run without changes writes nothing. Each source ends with one
line of what it wrote and deleted, in the log and on the screen. Daily on ``saas-cron`` and once by hand after the
first deploy (``saas/README.md``).

    python manage.py index_docs
    python manage.py index_docs --dry-run   # what would be written and deleted; writes nothing

Under the advisory lock of its name: a second run returns at once.
"""

import logging

from django.core.management.base import BaseCommand

from assistant import knowledge, queries, services
from assistant.schemas import DocChunkIn, DocsIndexIn, DocsSourceIn
from hubs.services.exclusive_runs import run_exclusively

logger = logging.getLogger("assistant.index_docs")


def unique(chunks: list[knowledge.Chunk]) -> list[knowledge.Chunk]:
    """The excerpts of a source, each once and in order (the same section twice in a file is one excerpt)."""
    return list(dict.fromkeys(chunks))


class Command(BaseCommand):
    help = "Index ERPlora's documentation for the panel's assistant, writing only what changed (idempotent)."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Count what would be written and deleted.")

    def handle(self, *args, dry_run, **options):
        with run_exclusively("index_docs") as mine:
            if not mine:
                self.stdout.write("index_docs: already running, nothing done.")
                return
            ctx = services.platform_actor.platform_context()
            for source in knowledge.SOURCES:
                self._index(ctx, source, dry_run=dry_run)

    def _index(self, ctx, source: str, *, dry_run: bool) -> None:
        chunks = unique(knowledge.collect(source))
        known = set(queries.docs.docs_list(ctx, DocsSourceIn(source=source)).hashes)
        wanted = {chunk.content_hash for chunk in chunks}
        new = [chunk for chunk in chunks if chunk.content_hash not in known]
        if dry_run:
            self.stdout.write(
                f"(dry run) assistant.index_docs source={source} chunks={len(chunks)} written={len(new)} "
                f"deleted={len(known - wanted)}"
            )
            return
        out = services.documentation.docs_index(
            ctx,
            DocsIndexIn(
                source=source,
                keep=sorted(wanted),
                chunks=[DocChunkIn(path=chunk.path, lang=chunk.lang, heading=chunk.heading, text=chunk.text) for chunk in new],
            ),
        )
        line = f"assistant.index_docs source={source} chunks={out.chunks} written={out.written} deleted={out.deleted}"
        logger.info(line)
        self.stdout.write(line)
