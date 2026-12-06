"""``index_docs`` keeps the documentation the panel's assistant searches: every excerpt of the four sources
(``assistant.knowledge``) in ``assistant.DocChunk``, read by Postgres's full-text search in its language.

Idempotent by the hash of each excerpt: a second run writes nothing, a changed section is the only one written again
and an excerpt that no longer exists goes. It calls no provider, so it needs none configured: each source ends with
one line of what it wrote and deleted. ``--dry-run`` counts and writes nothing. A run holds the advisory lock of its
name: a second one returns at once.
"""

import logging
from io import StringIO

import pytest
from django.contrib.postgres.search import SearchQuery
from django.core.management import call_command
from django.db import connection
from live.models import OutboxEvent

from assistant import knowledge
from assistant.models import AssistantUsage, DocChunk
from assistant.tests.conftest import answering, fake_provider, provider  # noqa: F401 - the gateway's fixtures
from assistant.tests.excerpts import excerpt
from base.tests.conftest import other_session  # noqa: F401 - a second session, as another saas-cron task
from hubs.tests.conftest import plans  # noqa: F401 - the catalogue of plans

pytestmark = pytest.mark.django_db

LOCK_KEY = "hashtext('erplora.saas.index_docs')"

GUIDE = """# Getting started

Sign in with the email of your account.

## The first time

Open erplora.com and choose Sign in.

## Signing in again

Type your PIN.
"""


@pytest.fixture
def docs(settings, tmp_path, plans):
    """A project with one guide in English and nothing else to read but the plans of the database."""
    settings.BASE_DIR = tmp_path
    write(tmp_path, "docs/en/help/01-getting-started.md", GUIDE)
    return tmp_path


def write(root, relative: str, text: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def run(*args) -> str:
    out = StringIO()
    call_command("index_docs", *args, stdout=out)
    return out.getvalue()


def help_rows() -> list[DocChunk]:
    return list(DocChunk.objects.filter(source="help").order_by("heading"))


def plan_excerpts() -> int:
    return len(knowledge.collect("plans"))


class TestTheFirstRun:
    def test_every_excerpt_is_kept(self, docs):
        run()

        rows = help_rows()
        assert [(row.path, row.lang, row.heading, row.text) for row in rows] == [
            ("docs/en/help/01-getting-started.md", "en", "Getting started", "Sign in with the email of your account."),
            ("docs/en/help/01-getting-started.md", "en", "Getting started > Signing in again", "Type your PIN."),
            ("docs/en/help/01-getting-started.md", "en", "Getting started > The first time", "Open erplora.com and choose Sign in."),
        ]
        assert {row.content_hash for row in rows} == {chunk.content_hash for chunk in knowledge.collect("help")}
        assert DocChunk.objects.filter(source="plans").count() == plan_excerpts() > 0

    def test_each_excerpt_is_searchable_by_the_words_of_its_text_and_its_headings(self, docs):
        run()

        def found(words: str) -> list[str]:
            query = SearchQuery(words, config="english")
            return sorted(DocChunk.objects.filter(source="help", search=query).values_list("text", flat=True))

        assert found("PIN") == ["Type your PIN."]
        assert found("signing") == ["Open erplora.com and choose Sign in.", "Sign in with the email of your account.", "Type your PIN."]

    def test_it_needs_no_provider_and_calls_none(self, docs, answering, fake_provider):
        run()

        assert DocChunk.objects.filter(source="help").count() == 3
        assert fake_provider.requests == []

    def test_each_source_ends_with_what_it_wrote(self, docs, caplog):
        with caplog.at_level(logging.INFO, logger="assistant"):
            output = run()

        line = "assistant.index_docs source=help chunks=3 written=3 deleted=0"
        assert f"{line}\n" in output
        assert line in caplog.text
        for source in ("app_doc", "workbook", "plans"):
            assert f"assistant.index_docs source={source} " in output

    def test_it_spends_nothing_of_an_account(self, docs):
        run()

        assert not AssistantUsage.objects.exists()

    def test_the_outbox_says_what_each_source_kept(self, docs):
        run()

        [event] = OutboxEvent.objects.filter(name="assistant.docs.indexed", payload__source="help")
        assert event.payload == {"source": "help", "chunks": 3, "written": 3, "deleted": 0}


class TestTheNextRuns:
    def test_a_second_run_writes_nothing(self, docs):
        run()
        before = {row.content_hash: row.indexed_at for row in help_rows()}

        output = run()

        assert "assistant.index_docs source=help chunks=3 written=0 deleted=0\n" in output
        assert {row.content_hash: row.indexed_at for row in help_rows()} == before

    def test_a_changed_section_is_the_only_one_written_again_and_its_old_excerpt_goes(self, docs):
        run()
        kept = {row.heading: row.pk for row in help_rows()}
        write(docs, "docs/en/help/01-getting-started.md", GUIDE.replace("Type your PIN.", "Type your four-digit PIN."))

        output = run()

        assert "source=help chunks=3 written=1 deleted=1\n" in output
        rows = {row.heading: row for row in help_rows()}
        assert rows["Getting started > Signing in again"].text == "Type your four-digit PIN."
        assert rows["Getting started > Signing in again"].pk != kept["Getting started > Signing in again"]
        assert rows["Getting started > The first time"].pk == kept["Getting started > The first time"]
        assert DocChunk.objects.filter(source="help", search=SearchQuery("four-digit", config="english")).count() == 1

    def test_the_excerpts_of_a_removed_guide_go(self, docs):
        write(docs, "docs/es/help/05-faq.md", "# Preguntas\n\n## Acceso\n\nCon tu PIN.\n")
        run()
        (docs / "docs/es/help/05-faq.md").unlink()

        output = run()

        assert "source=help chunks=3 written=0 deleted=1\n" in output
        assert {row.lang for row in help_rows()} == {"en"}

    def test_the_same_excerpt_twice_in_a_source_is_kept_once(self, docs):
        write(docs, "docs/en/help/02-twice.md", "## Same\n\nWords.\n\n## Same\n\nWords.\n")

        run()

        assert DocChunk.objects.filter(source="help", path="docs/en/help/02-twice.md").count() == 1


class TestWhatStopsIt:
    def test_a_dry_run_counts_and_writes_nothing(self, docs):
        output = run("--dry-run")

        assert "(dry run) assistant.index_docs source=help chunks=3 written=3 deleted=0" in output
        assert not DocChunk.objects.exists()

    def test_a_second_run_returns_at_once_while_one_holds_the_lock(self, docs, other_session):
        other_session.execute(f"SELECT pg_advisory_lock({LOCK_KEY})")
        try:
            output = run()
        finally:
            other_session.execute(f"SELECT pg_advisory_unlock({LOCK_KEY})")

        assert "already running" in output
        assert not DocChunk.objects.exists()


def index_definitions() -> list[str]:
    with connection.cursor() as cursor:
        cursor.execute("SELECT indexdef FROM pg_indexes WHERE tablename = 'assistant_docchunk'")
        return [definition for (definition,) in cursor.fetchall()]


def columns() -> set[str]:
    with connection.cursor() as cursor:
        return {column.name for column in connection.introspection.get_table_description(cursor, "assistant_docchunk")}


class TestTheMigration:
    def test_going_back_drops_the_table_and_keeps_the_extension_and_forward_brings_it_back(self, docs):
        """In Aurora the extension is the master user's (the Hub's bootstrap creates it): ``saas_migrator`` cannot drop
        it, so going back leaves it where it is."""
        run()
        with connection.cursor() as cursor:
            cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")

        call_command("migrate", "assistant", "0003", verbosity=0)
        with connection.cursor() as cursor:
            cursor.execute("SELECT count(*) FROM pg_extension WHERE extname = 'vector'")
            extension_after_back = cursor.fetchone()[0]
        tables_after_back = set(connection.introspection.table_names())
        call_command("migrate", "assistant", verbosity=0)

        assert extension_after_back == 1
        assert "assistant_docchunk" not in tables_after_back
        assert "assistant_docchunk" in connection.introspection.table_names()
        assert not DocChunk.objects.exists()

    def test_going_back_to_the_fingerprints_empties_the_index_and_forward_reads_the_words_again(self, docs):
        """The fingerprints cannot be computed back: going back leaves an empty index for the next ``index_docs``."""
        excerpt("en", "Type your PIN.", heading="Signing in")
        with connection.cursor() as cursor:
            cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")

        call_command("migrate", "assistant", "0013_tool_choice", verbosity=0)
        back = (columns(), DocChunk.objects.count())
        call_command("migrate", "assistant", verbosity=0)

        assert "embedding" in back[0] and "search" not in back[0]
        assert back[1] == 0
        assert "search" in columns() and "embedding" not in columns()

    def test_an_excerpt_indexed_with_fingerprints_is_found_by_its_words_once_migrated(self, docs):
        call_command("migrate", "assistant", "0013_tool_choice", verbosity=0)
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO assistant_docchunk (id, source, path, lang, heading, text, content_hash, embedding,"
                " indexed_at) VALUES (gen_random_uuid(), 'help', 'docs/es/help/05-faq.md', 'es', 'Caja',"
                " 'Abre la caja con el efectivo inicial.', 'before', %s::vector, now())",
                ["[" + ",".join(["0"] * 1536) + "]"],
            )
        call_command("migrate", "assistant", verbosity=0)

        found = DocChunk.objects.filter(search=SearchQuery("efectivo", config="spanish"))

        assert [row.content_hash for row in found] == ["before"]

    def test_the_words_have_an_index_and_no_fingerprint_is_left(self):
        definitions = index_definitions()

        assert [each for each in definitions if " USING gin (search)" in each]
        assert not [each for each in definitions if "embedding" in each]


class TestTheWrite:
    """``assistant.docs.index`` and ``assistant.docs.list``: the platform's, and it computes each hash itself."""

    def test_an_excerpt_the_source_does_not_keep_is_refused(self, db):
        from live.errors import OperationError

        from assistant import services
        from assistant.schemas import DocChunkIn, DocsIndexIn

        chunk = DocChunkIn(path="docs/en/help/01.md", lang="en", heading="Guide", text="Text.")

        with pytest.raises(OperationError) as refused:
            services.documentation.docs_index(services.platform_actor.platform_context(), DocsIndexIn(source="help", keep=["0" * 64], chunks=[chunk]))

        assert (refused.value.status, refused.value.code) == (422, "assistant.docs_not_kept")
        assert not DocChunk.objects.exists()

    @pytest.mark.parametrize("operation", ["assistant.docs.index", "assistant.docs.list"])
    def test_only_the_platform_runs_them(self, operation, make_user):
        from live.errors import PermissionDenied
        from live.operations import get

        from hubs.tests.conftest import ctx_for

        op = get(operation)
        ctx = ctx_for(make_user("staff@erplora.com", is_staff=True))
        ctx = type(ctx)(scope=ctx.scope, actor=ctx.actor, permissions=frozenset({"assistant.manage"}), language="en")

        with pytest.raises(PermissionDenied):
            op(ctx, op.input(source="help", keep=[]) if operation == "assistant.docs.index" else op.input(source="help"))
