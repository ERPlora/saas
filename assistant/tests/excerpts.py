"""Excerpts of ERPlora's documentation written straight into the index, as ``index_docs`` leaves them."""

from django.utils import timezone

from assistant.models import DocChunk, content_hash, search_words


def excerpt(lang: str, text: str, *, source: str = "help", path: str | None = None, heading: str = "FAQ") -> DocChunk:
    path = path or f"docs/{lang}/help/05-faq.md"
    row = DocChunk.objects.create(
        source=source,
        path=path,
        lang=lang,
        heading=heading,
        text=text,
        content_hash=content_hash(source, path, lang, heading, text),
        indexed_at=timezone.now(),
    )
    DocChunk.objects.filter(pk=row.pk).update(search=search_words())
    return row
