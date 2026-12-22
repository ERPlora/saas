"""The documentation of the panel's assistant.

- ``assistant.docs.search``: the excerpts of ERPlora's documentation that answer a how-to question, by Postgres's
  full-text search, a tool of the panel's assistant for every account; ``assistant.docs.list``, the hashes
  ``index_docs`` already has.
"""

import re

from django.contrib.postgres.search import SearchQuery, SearchRank
from django.db.models import F, Q
from live.context import OperationContext
from live.operations import AI, INTERNAL, operation

from base.surface import sells_nothing
from assistant.models import SEARCH_CONFIGS, DocChunk
from assistant.queries.gates import platform_only
from assistant.schemas import DocsListOut, DocsSearchIn, DocsSearchOut, DocsSourceIn


@operation(
    "assistant.docs.list",
    kind="query",
    permission="assistant.manage",
    input=DocsSourceIn,
    output=DocsListOut,
    ai=INTERNAL,  # platform
)
def docs_list(ctx: OperationContext, data: DocsSourceIn) -> dict:
    """The hash of every excerpt ``source`` has in the index: what ``index_docs`` does not write again (the platform
    only)."""
    platform_only(ctx)
    return {"hashes": list(DocChunk.objects.filter(source=data.source).values_list("content_hash", flat=True))}


#: With fewer excerpts than this answering in the person's language, the English ones join.
ENOUGH = 3
#: How a rank is scaled: by the length of the excerpt (1), so a long one does not win by repeating a word, and into
#: 0 to 1 (32).
RANK_NORMALIZATION = 1 | 32
#: A word of the question: what is read of it, never a search syntax (quotes, «-», «or», parentheses).
WORD = re.compile(r"\w+")


#: The manuals that are about what ERPlora sells (paying, the store, the prices on the web): where nothing is sold they
#: are not read, nor the plans. What they say of invoices has its tools and its screen there.
SELLING_WORKBOOKS = tuple(
    f"{app}/{name}" for app in ("billing", "apps", "public") for name in ("WORKBOOK.md", "WORKBOOK.en.md")
)


def docs_language(language: str) -> str:
    """The language of the documentation a person reads: Spanish for any Spanish (``es``, ``es-ES``), English for any
    other."""
    return "es" if language.strip().split("-")[0].split("_")[0].lower() == "es" else "en"


def question(query: str, language: str) -> SearchQuery | None:
    """Any of the words of ``query``, as the dictionary of ``language`` reads them; None without a word."""
    words = WORD.findall(query)
    if not words:
        return None
    return SearchQuery(" or ".join(words), search_type="websearch", config=SEARCH_CONFIGS[language])


def matching(query: str, language: str, limit: int, *, sells: bool = True) -> list[DocChunk]:
    """The ``limit`` excerpts of ``language`` that share a word with ``query``, those sharing more words (or sharing
    them in their headings) first. Where nothing is sold (``sells``), none of what only sells."""
    words = question(query, language)
    if words is None:
        return []
    excerpts = DocChunk.objects.filter(lang=language, search=words)
    if not sells:
        excerpts = excerpts.exclude(
            Q(source=DocChunk.Source.PLANS) | Q(source=DocChunk.Source.WORKBOOK, path__in=SELLING_WORKBOOKS)
        )
    return list(
        excerpts.annotate(rank=SearchRank(F("search"), words, normalization=RANK_NORMALIZATION))
        .order_by("-rank", "path", "heading")[:limit]
    )


def answering(ctx: OperationContext, data: DocsSearchIn) -> list[dict]:
    """The excerpts of ERPlora's documentation that share words with ``query``, in the person's language, with the
    English ones after them when fewer than ``ENOUGH`` of those answer; at most ``limit``, each with where it is kept.
    It calls no provider."""
    language = docs_language(ctx.language)
    sells = not sells_nothing(getattr(ctx, "request", None))
    found = matching(data.query, language, data.limit, sells=sells)
    if language != "en" and len(found) < ENOUGH:
        found = [*found, *matching(data.query, "en", data.limit, sells=sells)][: data.limit]
    return [
        {
            "source": row.source,
            "path": row.path,
            "heading": row.heading,
            "text": row.text,
            "score": round(row.rank, 4),
            "lang": row.lang,
        }
        for row in found
    ]


@operation(
    "assistant.docs.search",
    kind="query",
    permission="assistant.ask",
    input=DocsSearchIn,
    output=DocsSearchOut,
    ai=AI(
        description=(
            "Searches ERPlora's help, the documentation of its apps and the plans for how-to questions: returns up to "
            "8 cited excerpts. Not for live data of the account nor what ERPlora has (sectors, types of business, apps). "
            "It finds the excerpts that share words with the query: search with the key words of the question, in the "
            "person's language; with nothing found, search again with other words that say the same."
        ),
        asks={
            "en": (
                "how do I set up the kitchen printer?",
                "what's the difference between Free and Starter?",
                "is VeriFactu included?",
                "how do I invite someone to my business?",
                "how do I connect WhatsApp to my business?",
            ),
            "es": (
                "¿cómo configuro la impresora de cocina?",
                "¿qué diferencia hay entre el plan Gratis y el Starter?",
                "¿qué es VeriFactu?",
                "¿cómo invito a un empleado?",
            ),
        },
    ),
)
def docs_search(ctx: OperationContext, data: DocsSearchIn) -> dict:
    """The excerpts of ERPlora's documentation that answer ``query`` (``answering``), without the file each is kept
    from."""
    return {"results": answering(ctx, data)}
