"""The public web says what ERPlora does, never what it is built with.

«We don't need to say which technology we use»: ``/en/features/`` loses its «Built with modern
technology.» section (the stack cards: Ionic, Vue, Django, PostgreSQL) and its «Cloud-native» cell,
``/en/about/`` its «Built with Django 6.1 and modern web components…», ``/en/download/`` its «Managed
PostgreSQL» and the cookie policy the «(Django)» of its two technical cookies. This sweeps the copy
of the public templates (template comments and scripts aside: they are for developers), their
Spanish in the catalog and the help guides, so the next «Built on Django» is caught wherever
somebody writes it.

The guarantees a buyer asks about are not the stack: ``/en/security/`` keeps TLS, PBKDF2 and AWS.
"""

import re
from pathlib import Path

import pytest
from django.conf import settings

from public.tests.test_backup_promise import catalog_entries

ROOT = Path(settings.BASE_DIR)
PUBLIC_TEMPLATES = ROOT / "public" / "templates"
HELP_GUIDES = sorted((ROOT / "docs").glob("*/help/*.md"))

#: The names of the stack, as the copy used them. Whole words only: «vuelve» or «invites» are not.
STACK = re.compile(
    r"\b(?:django|ionic|vue|postgres(?:ql)?|vite|python|tauri|cloud[- ]?native|web components)\b",
    re.IGNORECASE,
)
#: What a developer reads and a visitor never does.
TEMPLATE_COMMENT = re.compile(
    r"\{%\s*comment\s*%\}.*?\{%\s*endcomment\s*%\}|\{#.*?#\}", re.S
)
SCRIPT = re.compile(r"<script\b.*?</script>", re.S | re.IGNORECASE)
HTML_COMMENT = re.compile(r"<!--.*?-->", re.S)


def names_the_stack(text: str) -> list[str]:
    """The names of the stack in a piece of copy (a template, a rendered page, a message)."""
    return STACK.findall(text)


def copy_of(source: str) -> str:
    """What a template or a rendered page shows a visitor or a crawler: no template comment, no
    script, no HTML comment."""
    return HTML_COMMENT.sub("", SCRIPT.sub("", TEMPLATE_COMMENT.sub("", source)))


def template_offenders() -> dict[str, list[str]]:
    found = {}
    for path in sorted(PUBLIC_TEMPLATES.rglob("*.html")):
        name = str(path.relative_to(PUBLIC_TEMPLATES))
        if hits := names_the_stack(copy_of(path.read_text(encoding="utf-8"))):
            found[name] = hits
    return found


def test_no_public_template_names_the_stack():
    assert template_offenders() == {}, (
        "say what ERPlora does, not what it is built with"
    )


def test_no_message_of_the_public_catalog_names_the_stack():
    offenders = [
        (msgid, msgstr)
        for msgid, msgstr in catalog_entries()
        if msgid and names_the_stack(f"{msgid} {msgstr}")
    ]

    assert offenders == []


@pytest.mark.parametrize(
    "guide", HELP_GUIDES, ids=lambda path: f"{path.parts[-3]}/{path.name}"
)
def test_no_help_guide_names_the_stack(guide):
    assert names_the_stack(guide.read_text(encoding="utf-8")) == []


@pytest.mark.parametrize(
    "sentence",
    [
        "Built on Django 6.1, with live updates on every device.",
        "✓ Ionic (Web Components)",
        "✓ Vue 3 (Reactivity & Interactivity)",
        "✓ PostgreSQL 18",
        "Built with Django 6.1 and modern web components.",
        "Cookie consent (django-cookie-consent)",
        "A cloud-native architecture on AWS",
        "Managed PostgreSQL, with continuous backups",
        "(Django): keeps you logged in.",
        "Diseño cloud-native",
    ],
)
def test_the_sweep_catches_the_sentences_that_were_actually_written(sentence):
    """Positive control: a sweep nobody has seen fail is a sweep nobody can trust."""
    assert names_the_stack(f"<span>{sentence}</span>")


@pytest.mark.parametrize(
    "sentence",
    [
        "Vuelve a iniciar sesión",
        "Invites your team",
        "Your hub, in the cloud",
        "{# Django #}",
    ],
)
def test_the_sweep_leaves_alone_what_is_not_the_stack(sentence):
    """Negative control: Spanish «vuelve», «invites» and a template comment are not the stack."""
    assert names_the_stack(copy_of(sentence)) == []
