"""``{% button %}``: the one link button of the public web (saas#238, PUBLIC-F11).

A button that leads to another page, in one line of its page::

    {% load buttons %}
    {% sign_up_url as sign_up %}
    {% button href=sign_up label=_("Start free") end_icon="lucide:arrow-right" %}
    {% button href="public:contact" query="subject=security" label=_("Contact us") fill="outline" size="large" %}
    {% button href="public:app_download" arg="linux" label=_("Download") block=True extra_class="mt-auto" %}

It paints an ``<a href>``, so it leads on before the page's script has run, without it, and with a middle click. What
does not navigate (a form's submit, Accept, Decline) stays an ``ion-button``. The look is ``components/button.css``.

``href`` is what ``django.shortcuts.redirect`` takes: the name of a URL, a path or a whole address (``arg`` is the
URL's argument, ``query`` what goes after the ``?``). ``external=True`` opens it in a new tab
(the stores and the support tools of other companies), and the page stays open behind it. A name that does not exist raises, it never paints a dead link.

Keyword-only on purpose: a misnamed argument is a ``TemplateSyntaxError`` when the template loads, never a button that
quietly looks wrong. ``start_icon`` and ``end_icon`` must be read by ``scripts/gen-public-icons.mjs``, which bakes the
``<x>_icon="…"`` arguments of this tag.
"""

from __future__ import annotations

from dataclasses import MISSING, dataclass, fields
from typing import Any

from django import template
from django.shortcuts import resolve_url
from django.template.library import InclusionNode, parse_bits

from accounts.adapters import SPA_SIGN_UP

register = template.Library()

TEMPLATE = "public/components/button.html"


@dataclass(frozen=True, kw_only=True)
class _Button:
    """What a page asks of a button, by name: where it leads, what it says and how it looks."""

    href: Any
    label: Any
    arg: Any = None
    query: str = ""
    fill: str = "solid"
    size: str = ""
    color: str = ""
    block: bool = False
    start_icon: str = ""
    end_icon: str = ""
    icon_size: Any = None
    label_class: str = ""
    extra_class: str = ""
    id: str = ""
    testid: str = ""
    external: bool = False

    def context(self) -> dict[str, Any]:
        url = resolve_url(self.href, *([self.arg] if self.arg else []))
        looks = [self.fill if self.fill != "solid" else "", self.size, self.color, "block" if self.block else ""]
        classes = [f"ep-button--{look}" for look in looks if look]
        if self.extra_class:
            classes.append(self.extra_class)
        return {
            "url": f"{url}?{self.query}" if self.query else url,
            "label": self.label,
            "modifiers": "".join(f" {name}" for name in classes),
            "start_icon": self.start_icon,
            "end_icon": self.end_icon,
            "icon_size": self.icon_size,
            "label_class": self.label_class,
            "id": self.id,
            "testid": self.testid,
            "external": self.external,
        }


def _context(**options: Any) -> dict[str, Any]:
    return _Button(**options).context()


@register.simple_tag
def sign_up_url() -> str:
    """Where every «Start free» leads: the entrance, open on «Create account». Who has an account goes to ``/launch``,
    which opens on «Sign in»."""
    return SPA_SIGN_UP


@register.tag
def button(parser, token) -> InclusionNode:
    """The tag, compiled as ``Library.inclusion_tag`` compiles a function of keyword-only arguments named as the
    fields of ``_Button``: a missing, unknown or repeated name, or a positional one, fails when the template loads."""
    names = [option.name for option in fields(_Button)]
    defaults = {option.name: option.default for option in fields(_Button) if option.default is not MISSING}
    args, kwargs = parse_bits(parser, token.split_contents()[1:], [], None, None, None, names, defaults, "button")
    return InclusionNode(_context, False, args, kwargs, TEMPLATE)
