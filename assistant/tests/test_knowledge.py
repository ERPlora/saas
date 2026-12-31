"""What the panel's assistant knows of ERPlora (``assistant.knowledge``): the documentation cut into
the excerpts its search returns.

``chunk_markdown`` cuts a document at its ``##`` and ``###`` headings (a FAQ's questions are ``###``), names each
excerpt by its path of headings («Title > Section > Question») and windows a long section into excerpts of
``MAX_WORDS`` words that overlap by ``OVERLAP_WORDS``, so a sentence cut at the edge of one is whole in the next. The
four sources: the public help (``docs/<lang>/help/*.md``, never a guide still waiting for its translation), the user
documentation of the Hub's apps (``apps.doc.list``), the customer's part of the WORKBOOKs of the panel's apps (never
what is written for the maintainers) and one document of the plans on sale per language, from the database, so the
assistant never quotes a price from memory.
"""

import os
import re
from decimal import Decimal
from pathlib import Path

import pytest
from django.utils import translation

from apps.models import Module
from apps.tests.factories import make_app, make_catalogue, make_doc
from assistant import knowledge
from assistant.knowledge import Chunk, Section, chunk_markdown
from hubs.queries import plan_catalog
from hubs.schemas.plan_catalog import AgentLevelOut
from public import agent_copy

GUIDE = """# Getting started

Sign in with the email of your account.

## The first time

Open erplora.com and choose Sign in.

## Signing in again

Type your PIN.
"""

FAQ = """# FAQ

## Access

### Why do I see a password instead of the PIN pad?

Because this device has never signed in.

### Is there a set-up wizard?

No: every app is set up on its own screen.
"""


def words(count: int, start: int = 0) -> str:
    return " ".join(f"w{index}" for index in range(start, start + count))


class TestChunkMarkdown:
    def test_each_section_is_an_excerpt_named_by_the_title_and_its_heading(self):
        assert chunk_markdown(GUIDE) == [
            Section("Getting started", "Sign in with the email of your account."),
            Section("Getting started > The first time", "Open erplora.com and choose Sign in."),
            Section("Getting started > Signing in again", "Type your PIN."),
        ]

    def test_a_question_under_a_section_is_named_by_both(self):
        assert chunk_markdown(FAQ) == [
            Section("FAQ > Access > Why do I see a password instead of the PIN pad?", "Because this device has never signed in."),
            Section("FAQ > Access > Is there a set-up wizard?", "No: every app is set up on its own screen."),
        ]

    def test_a_section_after_a_question_is_not_named_by_it(self):
        text = "# FAQ\n\n## Access\n\n### Why?\n\nBecause.\n\n## Data\n\nIn the cloud.\n"

        assert chunk_markdown(text)[-1] == Section("FAQ > Data", "In the cloud.")

    def test_a_given_title_names_a_document_without_its_own(self):
        assert chunk_markdown("## Prices\n\nNet, VAT excluded.\n", title="Plans") == [
            Section("Plans > Prices", "Net, VAT excluded.")
        ]

    def test_a_long_section_is_windowed_with_an_overlap(self):
        pieces = chunk_markdown(f"## Long\n\n{words(500)}\n")

        assert [piece.text for piece in pieces] == [words(220), words(220, 170), words(160, 340)]
        assert {piece.heading for piece in pieces} == {"Long"}

    def test_a_section_of_exactly_the_window_is_one_excerpt(self):
        assert [piece.text for piece in chunk_markdown(f"## Fits\n\n{words(220)}\n")] == [words(220)]

    def test_comments_and_headings_inside_code_are_not_cut(self):
        text = "# Doc\n\n## Real\n\nBefore.\n<!-- origen: old-saas -->\n```\n## not a heading\n```\nAfter.\n"

        [piece] = chunk_markdown(text)

        assert piece.heading == "Doc > Real"
        assert "origen" not in piece.text
        assert "## not a heading" in piece.text and piece.text.endswith("After.")

    def test_a_comment_over_several_lines_goes_whole(self):
        [piece] = chunk_markdown("## Section\n\nKept.\n<!--\nhidden\n-->\nAlso kept.\n")

        assert piece.text == "Kept. Also kept."

    def test_an_empty_document_has_no_excerpt(self):
        assert chunk_markdown("# Only a title\n\n<!-- nothing -->\n") == []


class TestChunk:
    def test_the_hash_changes_with_any_of_what_it_says_and_where(self):
        base = Chunk("help", "docs/en/help/01.md", "en", "Guide", "Text.")
        others = [
            Chunk("help", "docs/en/help/01.md", "en", "Guide", "Other text."),
            Chunk("help", "docs/en/help/01.md", "en", "Other guide", "Text."),
            Chunk("help", "docs/en/help/01.md", "es", "Guide", "Text."),
            Chunk("help", "docs/en/help/02.md", "en", "Guide", "Text."),
            Chunk("workbook", "docs/en/help/01.md", "en", "Guide", "Text."),
        ]

        assert len(base.content_hash) == 64
        assert base.content_hash == Chunk("help", "docs/en/help/01.md", "en", "Guide", "Text.").content_hash
        assert base.content_hash not in {other.content_hash for other in others}



# --- The sources -----------------------------------------------------------------------------------------------


def write(root, relative: str, text: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class TestTheHelp:
    def test_every_guide_of_each_language_with_its_path(self, tmp_path):
        write(tmp_path, "docs/en/help/01-getting-started.md", GUIDE)
        write(tmp_path, "docs/es/help/05-faq.md", "# Preguntas frecuentes\n\n## Acceso\n\n### ¿Por qué?\n\nPorque sí.\n")

        chunks = knowledge.help_chunks(tmp_path)

        assert {(chunk.path, chunk.lang) for chunk in chunks} == {
            ("docs/en/help/01-getting-started.md", "en"),
            ("docs/es/help/05-faq.md", "es"),
        }
        assert {chunk.source for chunk in chunks} == {"help"}
        assert Chunk("help", "docs/es/help/05-faq.md", "es", "Preguntas frecuentes > Acceso > ¿Por qué?", "Porque sí.") in chunks
        assert len([chunk for chunk in chunks if chunk.lang == "en"]) == 3

    def test_a_guide_waiting_for_its_translation_is_skipped(self, tmp_path):
        write(tmp_path, "docs/en/help/04-settings.md", GUIDE)
        write(tmp_path, "docs/es/help/04-settings.md", "<!-- pending translation from en -->\n")

        assert {chunk.lang for chunk in knowledge.help_chunks(tmp_path)} == {"en"}

    def test_the_help_this_project_ships_is_indexed_in_both_languages(self, settings):
        from pathlib import Path

        chunks = knowledge.help_chunks(Path(settings.BASE_DIR))

        assert {chunk.lang for chunk in chunks} == {"en", "es"}
        assert {chunk.path for chunk in chunks} >= {"docs/en/help/05-faq.md", "docs/es/help/05-faq.md"}


@pytest.mark.django_db
class TestTheAppsDocumentation:
    def test_each_listed_app_in_each_language_named_by_the_app(self):
        appointments = make_app("appointments", name_en="Appointments", name_es="Citas")
        make_doc(appointments, "es", "## Pedir cita\n\nElige el día.\n")
        make_doc(appointments, "en", "## Book\n\nChoose the day.\n")
        make_doc(make_app("retired", listed=False), "es", "## Old\n\nGone.\n")
        make_doc(make_app("blank"), "en", "")

        chunks = knowledge.collect("app_doc")

        assert sorted(chunks, key=lambda chunk: chunk.lang) == [
            Chunk("app_doc", "app_doc:appointments", "en", "Appointments > Book", "Choose the day."),
            Chunk("app_doc", "app_doc:appointments", "es", "Citas > Pedir cita", "Elige el día."),
        ]

    def test_the_hub_platform_s_documentation_is_read_though_the_store_does_not_list_it(self):
        """What the Hub brings with no app switched on is documented by its platform module, which is not for sale."""
        make_doc(make_app("base", listed=False, name_es="Hub"), "es", markdown=HOME_DASHBOARD_FLOW)

        chunks = knowledge.collect("app_doc")

        assert [(chunk.path, chunk.heading) for chunk in chunks] == [
            ("app_doc:base", "Hub > Flujos > Personalizar el tablero de paneles")
        ]
        assert chunks[0].text.startswith("Pasos: 1. Pulsa ⋮")
        assert "arrastra para reordenar" in chunks[0].text

    def test_a_task_is_named_as_the_public_documentation_names_it_never_by_its_code(self):
        """The assistant cites an excerpt by what it says: with the code in it, it cited «flujo TABLE-F03»."""
        make_doc(make_app("table", name_en="Tables", name_es="Mesas"), "es", markdown=TABLES_DOC)

        assert [(chunk.heading, chunk.text) for chunk in knowledge.collect("app_doc")] == [
            ("Mesas > Para qué sirve", "El plano de la sala («Dibujar el plano»)."),
            ("Mesas > Flujos > Dibujar el plano", "Pasos: 1. Pulsa «Editar plano». Si falla: la mesa vuelve a su sitio."),
        ]


HOME_DASHBOARD_FLOW = """## Flujos

### BASE-F07 Personalizar el tablero de paneles
Estado: hecho
Pasos:
1. Pulsa ⋮ («Personalizar panel») sobre el tablero.
2. En «Activos · arrastra para reordenar» ordena o quita; en «Disponibles» añade.
"""


TABLES_DOC = """## Para qué sirve

El plano de la sala (TABLE-F03).

## Flujos

| Flujo | Nombre | Estado |
|---|---|---|
| TABLE-F03 | Dibujar el plano | hecho |

### TABLE-F03 Dibujar el plano
Estado: hecho
Actor: la encargada
Pasos:
1. Pulsa «Editar plano».
Si falla: la mesa vuelve a su sitio.
Implicados: SALE-F01

### TABLE-F09 Unir mesas
Estado: no hecho — falta la pantalla
Pasos:
1. Arrastra una mesa sobre otra.
"""


HUBS_WORKBOOK = """# Workbook — Negocios (hubs)
Prefijo: HUBS
Estado de la app: en uso

> Manual de uso.

## Para qué sirve

Crear y abrir negocios.
<!-- origen: nuevo -->

## Flujos

### HUBS-F01 Crear un negocio
Estado: hecho
Pasos:
1. Pulsa «Crear negocio».

## Para quien lo mantiene

- `hubs/services.py` crea el negocio.
"""

HUBS_WORKBOOK_EN = """<!-- generated from WORKBOOK.md sha256:0000 -->

## What it is for

Create and open businesses.

## Flows

### HUBS-F01 Create a business
Status: done
Steps:
1. Press «Create business».
"""


class TestTheWorkbooks:
    def test_only_the_customers_part_of_each_language(self, tmp_path):
        write(tmp_path, "hubs/WORKBOOK.md", HUBS_WORKBOOK)
        write(tmp_path, "hubs/WORKBOOK.en.md", HUBS_WORKBOOK_EN)

        chunks = knowledge.workbook_chunks(tmp_path)
        spanish = [chunk for chunk in chunks if chunk.lang == "es"]
        english = [chunk for chunk in chunks if chunk.lang == "en"]

        assert [(chunk.heading, chunk.text) for chunk in spanish] == [
            ("Negocios > Para qué sirve", "Crear y abrir negocios."),
            ("Negocios > Flujos > Crear un negocio", "Pasos: 1. Pulsa «Crear negocio»."),
        ]
        assert [(chunk.heading, chunk.text) for chunk in english] == [
            ("Businesses > What it is for", "Create and open businesses."),
            ("Businesses > Flows > Create a business", "Steps: 1. Press «Create business»."),
        ]
        assert {chunk.path for chunk in spanish} == {"hubs/WORKBOOK.md"}
        assert {chunk.path for chunk in english} == {"hubs/WORKBOOK.en.md"}
        assert {chunk.source for chunk in chunks} == {"workbook"}
        everything = " ".join(chunk.text for chunk in chunks)
        assert "services.py" not in everything and "Prefijo" not in everything and "sha256" not in everything

    def test_the_workbooks_of_the_panel_apps_and_not_the_staffs(self, tmp_path):
        for app in (*knowledge.WORKBOOK_APPS, "assistant", "fiscal"):
            write(tmp_path, f"{app}/WORKBOOK.md", HUBS_WORKBOOK)

        indexed = {chunk.path.split("/")[0] for chunk in knowledge.workbook_chunks(tmp_path)}

        assert indexed == {"accounts", "hubs", "billing", "apps", "public", "support"}

    def test_a_workbook_without_the_maintainers_heading_is_refused(self, tmp_path):
        write(tmp_path, "hubs/WORKBOOK.md", "# Workbook\n\n## Para qué sirve\n\nTodo.\n")

        with pytest.raises(knowledge.WorkbookWithoutCut, match="hubs/WORKBOOK.md"):
            knowledge.workbook_chunks(tmp_path)

    def test_the_workbooks_this_project_ships_are_indexed_in_both_languages(self, settings):
        chunks = knowledge.workbook_chunks(Path(settings.BASE_DIR))

        assert {(chunk.path, chunk.lang) for chunk in chunks} >= {
            (f"{app}/WORKBOOK{suffix}", lang)
            for app in knowledge.WORKBOOK_APPS
            for suffix, lang in ((".md", "es"), (".en.md", "en"))
        }
        assert not [chunk for chunk in chunks if "Para quien lo mantiene" in chunk.heading]

    def test_no_documentation_this_project_ships_says_the_code_of_a_task(self, settings):
        root = Path(settings.BASE_DIR)
        code = re.compile(r"\b[A-Z][A-Z0-9_]*-F\d+\b")

        chunks = [*knowledge.help_chunks(root), *knowledge.workbook_chunks(root)]

        assert [found for chunk in chunks for found in code.findall(f"{chunk.heading} {chunk.text}")] == []

    @pytest.mark.parametrize(
        ("lang", "ways"),
        [
            ("en", ("How do I report a problem?", "How do I talk to support?", "Report a problem to support", "Write to support from erplora.com")),
            ("es", ("¿Cómo informo de un problema?", "¿Cómo hablo con soporte?", "Reportar un problema a soporte", "Escribir a soporte desde erplora.com")),
        ],
    )
    def test_the_two_ways_to_write_to_support_are_both_indexed(self, settings, lang, ways):
        """A failure is reported and answered by email; a conversation is the chat. The assistant answers with either."""
        root = Path(settings.BASE_DIR)
        headings = [
            chunk.heading for chunk in (*knowledge.help_chunks(root), *knowledge.workbook_chunks(root)) if chunk.lang == lang
        ]

        for way in ways:
            assert [heading for heading in headings if way in heading], way


#: A Spanish WORKBOOK with all its header leaves out: the process above its first ``##``, the comments on a line of
#: their own, the blank line one of them would double and the maintainers' part. The two blank lines it wrote itself
#: stay.
COMMENTED_WORKBOOK = """# Workbook — Negocios
Prefijo: HUBS
Estado de la app: completa (2026-11-01)

> Manual de uso.

## Para qué sirve
<!-- origen: old:a -->
Crear negocios.

<!-- origen: old:b -->

### HUBS-F01 Crear un negocio
<!-- origen: old:c -->
Estado: hecho


Pasos:
1. Pulsa «Crear negocio».

## Para quien lo mantiene

- `hubs/services.py` crea el negocio.
"""
#: What the Hub's own ``base.catalog`` prints for it (``en_header(source_hash(user_part(…)))``).
COMMENTED_WORKBOOK_HEADER = (
    "<!-- generated from WORKBOOK.md sha256:a0e1874be64c5a435d434a10c04365c9766ff69e0ba0ad3f607d87fe11b46149 -->"
)
#: What that one does not hold: the blank line after a comment that follows text doubles nothing and stays, and a
#: comment with spaces before it is on a line of its own all the same.
SPACED_COMMENTS_WORKBOOK = """## Para qué sirve
Crear negocios.
<!-- origen: old:a -->

Más texto.

  <!-- origen: old:b -->

### HUBS-F01 Crear un negocio

## Para quien lo mantiene
"""
#: The Hub's own result for it too, same origin as above.
SPACED_COMMENTS_WORKBOOK_HEADER = (
    "<!-- generated from WORKBOOK.md sha256:6c64a7293bba370270ab81a9472e52c2f177a8acede517cb6a438d0caf278337 -->"
)
#: Folders that hold other repositories' files: the dependencies and the submodules.
NOT_OURS = frozenset({"node_modules", "packages"})


def english_workbooks(root: Path) -> list[Path]:
    """Every ``WORKBOOK.en.md`` of the repository at ``root``."""
    found = []
    for folder, subfolders, files in os.walk(root):
        subfolders[:] = [name for name in subfolders if name not in NOT_OURS and not name.startswith(".")]
        if "WORKBOOK.en.md" in files:
            found.append(Path(folder) / "WORKBOOK.en.md")
    return found


def wrong_headers(root: Path) -> dict[str, str]:
    """The English WORKBOOKs under ``root`` whose first line is not the header of their Spanish one, with that header."""
    wrong = {}
    for english in english_workbooks(root):
        spanish = english.with_name("WORKBOOK.md")
        header = knowledge.en_header(spanish.read_text(encoding="utf-8"), str(spanish.relative_to(root)))
        if english.read_text(encoding="utf-8").split("\n", 1)[0] != header:
            wrong[str(english.relative_to(root))] = header
    return wrong


class TestTheEnglishHeader:
    def test_it_is_the_one_the_hub_computes_for_the_same_workbook(self):
        assert knowledge.en_header(COMMENTED_WORKBOOK, "hubs/WORKBOOK.md") == COMMENTED_WORKBOOK_HEADER

    def test_it_is_the_hubs_too_with_a_comment_after_text_and_one_with_spaces_before_it(self):
        assert knowledge.en_header(SPACED_COMMENTS_WORKBOOK, "hubs/WORKBOOK.md") == SPACED_COMMENTS_WORKBOOK_HEADER

    def test_only_the_customers_part_counts(self):
        before = knowledge.en_header(COMMENTED_WORKBOOK, "hubs/WORKBOOK.md")

        process = COMMENTED_WORKBOOK.replace("completa (2026-11-01)", "en uso")
        origin = COMMENTED_WORKBOOK.replace("old:c", "old:d")
        maintainers = COMMENTED_WORKBOOK.replace("crea el negocio", "da de alta el negocio")
        step = COMMENTED_WORKBOOK.replace("Pulsa «Crear negocio»", "Pulsa «Crear»")

        assert knowledge.en_header(process, "hubs/WORKBOOK.md") == before
        assert knowledge.en_header(origin, "hubs/WORKBOOK.md") == before
        assert knowledge.en_header(maintainers, "hubs/WORKBOOK.md") == before
        assert knowledge.en_header(step, "hubs/WORKBOOK.md") != before

    def test_a_workbook_without_the_maintainers_heading_has_none(self):
        with pytest.raises(knowledge.WorkbookWithoutCut, match="hubs/WORKBOOK.md"):
            knowledge.en_header("# Workbook\n\n## Para qué sirve\n\nTodo.\n", "hubs/WORKBOOK.md")

    def test_a_changed_character_a_second_line_or_a_lost_spanish_workbook_are_seen(self, tmp_path):
        write(tmp_path, "hubs/WORKBOOK.md", COMMENTED_WORKBOOK)
        write(tmp_path, "hubs/WORKBOOK.en.md", f"{COMMENTED_WORKBOOK_HEADER}\n\n## What it is for\n")
        write(tmp_path, "node_modules/other/WORKBOOK.en.md", "not ours\n")
        write(tmp_path, "packages/live/WORKBOOK.en.md", "not ours\n")
        assert wrong_headers(tmp_path) == {}

        changed = COMMENTED_WORKBOOK_HEADER.replace("sha256:a", "sha256:b")
        write(tmp_path, "hubs/WORKBOOK.en.md", f"{changed}\n\n## What it is for\n")
        assert wrong_headers(tmp_path) == {"hubs/WORKBOOK.en.md": COMMENTED_WORKBOOK_HEADER}

        write(tmp_path, "hubs/WORKBOOK.en.md", f"\n{COMMENTED_WORKBOOK_HEADER}\n\n## What it is for\n")
        assert wrong_headers(tmp_path) == {"hubs/WORKBOOK.en.md": COMMENTED_WORKBOOK_HEADER}

        (tmp_path / "hubs/WORKBOOK.md").unlink()
        with pytest.raises(FileNotFoundError):
            wrong_headers(tmp_path)

    def test_every_english_workbook_of_this_project_says_which_spanish_text_it_translates(self, settings):
        """A stale first line: translate what changed above the cut and paste the header this shows."""
        root = Path(settings.BASE_DIR)

        assert {path.parent.name for path in english_workbooks(root)} >= set(knowledge.WORKBOOK_APPS)
        assert wrong_headers(root) == {}


@pytest.mark.django_db
class TestThePlans:
    def test_one_document_per_language_with_every_plan_on_sale_and_its_price(self, plans):
        from hubs.models import Plan

        chunks = knowledge.collect("plans")

        assert {chunk.lang for chunk in chunks} == {"en", "es"}
        assert {chunk.path for chunk in chunks} == {"plans"} and {chunk.source for chunk in chunks} == {"plans"}
        for lang, price in (("en", "{:.2f}"), ("es", "{:.2f}")):
            text = " ".join(f"{chunk.heading} {chunk.text}" for chunk in chunks if chunk.lang == lang)
            for plan in Plan.objects.public():
                assert plan.translated("name", lang) in text
                assert price.format(plan.price_monthly).replace(".", "," if lang == "es" else ".") in text

    def test_each_plan_says_what_it_includes(self, plans):
        from hubs.models import Plan

        Plan.objects.filter(slug="starter").update(
            price_monthly=Decimal("19.90"), max_devices=3, max_apps=12, assistant_messages_per_month=300
        )

        [starter] = [chunk for chunk in knowledge.collect("plans") if chunk.lang == "en" and "Starter" in chunk.heading]

        assert "€19.90 a month" in starter.text
        assert "Up to 3 devices." in starter.text and "Up to 12 apps turned on at once" in starter.text
        assert "300 messages a month with the assistant." in starter.text
        assert "VAT excluded" in starter.text
        # Meta bills the business for its WhatsApp messages: no plan counts them.
        assert "WhatsApp" not in starter.text

    def test_in_spanish_too(self, plans):
        from hubs.models import Plan

        Plan.objects.filter(slug="starter").update(price_monthly=Decimal("19.90"), max_devices=3)

        [starter] = [chunk for chunk in knowledge.collect("plans") if chunk.lang == "es" and "Starter" in chunk.heading]

        assert "19,90 € al mes" in starter.text and "Hasta 3 dispositivos." in starter.text and "IVA no incluido" in starter.text

    @pytest.mark.parametrize(
        ("lang", "free", "none", "replies"),
        [
            ("en", "Free", "No agent.", "1,234 replies a month from the agent."),
            ("es", "Gratis", "Sin agente.", "1.234 respuestas al mes del agente."),
        ],
    )
    def test_each_plan_says_the_replies_of_its_agent(self, plans, lang, free, none, replies):
        from hubs.models import Plan

        Plan.objects.filter(slug="starter").update(agent_replies_per_month=1234)

        sections = {chunk.heading: chunk.text for chunk in knowledge.collect("plans") if chunk.lang == lang}
        [starter] = [text for heading, text in sections.items() if "Starter" in heading]
        [without] = [text for heading, text in sections.items() if heading.endswith(free)]

        assert replies in starter and none not in starter
        assert none in without

    @pytest.mark.parametrize("lang", ["en", "es"])
    def test_the_plans_tell_the_assistant_and_the_agent_apart_as_the_public_web_does(self, plans, lang):
        """And how to get more replies: with the capacity levels while there are any on sale."""
        Module.objects.update_or_create(
            slug="agent_5000",
            defaults={"agent_replies_per_month": 5000, "price_monthly_cents": 7999, "is_active": True},
        )

        text = " ".join(chunk.text for chunk in knowledge.collect("plans") if chunk.lang == lang)

        with translation.override(lang):
            [level] = plan_catalog.agent_levels()
            for item in agent_copy.questions([AgentLevelOut(**level)]):
                # An excerpt keeps no non-breaking space.
                assert " ".join(item["answer"].split()) in text, item["key"]

    def test_no_limit_is_said_so(self, plans):
        from hubs.models import Plan

        Plan.objects.filter(slug="starter").update(max_devices=0, max_apps=0, max_users=0)

        [starter] = [chunk for chunk in knowledge.collect("plans") if chunk.lang == "en" and "Starter" in chunk.heading]

        assert "Unlimited users." in starter.text and "Unlimited devices." in starter.text
        assert "No limit on the apps turned on." in starter.text

    @pytest.mark.parametrize(
        ("lang", "free_name", "every_app", "free_cap", "up_to"),
        [
            ("en", "Free", "No limit on the apps turned on.", "Up to 20 apps turned on at once, besides the ones they require.", "Up to"),
            ("es", "Gratis", "Sin límite de apps activas.", "Hasta 20 apps activas a la vez, además de las que necesitan.", "Hasta"),
        ],
    )
    def test_a_cap_the_catalogue_does_not_reach_is_no_limit(self, plans, lang, free_name, every_app, free_cap, up_to):
        """Starter's 40 and Standard's 80 against the 32 listed apps turn every app on, as /pricing/ says; Free's 20
        still binds."""
        make_catalogue()

        sections = {chunk.heading: chunk.text for chunk in knowledge.collect("plans") if chunk.lang == lang}
        starter, standard, free = (
            next(text for heading, text in sections.items() if name in heading) for name in ("Starter", "Standard", free_name)
        )

        assert every_app in starter and every_app in standard
        assert f"{up_to} 40 apps" not in starter and f"{up_to} 80 apps" not in standard
        assert free_cap in free


def test_collect_knows_the_four_sources():
    assert knowledge.SOURCES == ("help", "app_doc", "workbook", "plans")
    with pytest.raises(ValueError):
        knowledge.collect("code")
