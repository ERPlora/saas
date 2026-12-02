"""What a person wrote in a reply: its text without the conversation their mail program quotes nor their signature.

quotequail finds the quote (Gmail's, Outlook's, Apple Mail's and Zimbra's, in Spanish and in English, over or under the
answer) and inscriptis turns the HTML into text. The signature goes only where something marks it: the element its mail
program puts it in, the standard ``-- `` line, and the line a phone adds. A closing («Gracias,») marks nothing: people go
on writing under it.

When in doubt, what came stays. ``Reply.everything`` has the whole mail when nothing is left once it is cleaned.
"""

import re
from dataclasses import dataclass
from urllib.parse import unquote

import quotequail
from inscriptis import Inscriptis
from inscriptis.css_profiles import STRICT_CSS_PROFILE
from inscriptis.model.config import ParserConfig
from lxml import html as lxml_html

#: Where each mail program puts the signature: Gmail, Outlook (web, phone) and Thunderbird. Apple Mail and Zimbra mark
#: it with the ``-- `` line or not at all.
SIGNATURES = (
    '//*[contains(concat(" ", normalize-space(@class), " "), " gmail_signature ")]'
    ' | //*[contains(concat(" ", normalize-space(@class), " "), " gmail_signature_prefix ")]'
    ' | //*[contains(concat(" ", normalize-space(@class), " "), " moz-signature ")]'
    ' | //*[@id="Signature"] | //*[@id="ms-outlook-mobile-signature"]'
)
#: What comes after the line that opens a signature (RFC 3676: ``-- ``), that line included.
AFTER_THE_DASHES = '//text()[normalize-space(.)="--"] | //text()[normalize-space(.)="--"]/following::node()'
DASHES = re.compile(r"^-- ?$", re.MULTILINE)
#: The line a phone adds at the end of every mail, and nothing else on it.
PHONE_LINE = re.compile(
    r"\n*^(?:Enviado desde (?:mi \S+(?: \S+){0,3}|Outlook\b.{0,30})|Sent from (?:my \S+(?: \S+){0,3}|Outlook\b.{0,30})"
    r"|(?:Obtener|Obtén|Get) Outlook (?:para|for) [^\s<(]+)\.?(?:\s?[<(]https?://\S+[>)])?\s*\Z",
    re.MULTILINE | re.IGNORECASE,
)
BLANK_LINES = re.compile(r"\n{3,}")


@dataclass(frozen=True)
class Reply:
    """``text`` is what the person wrote; ``images``, the Content-ID of each picture they put inside it. ``everything`` is
    the mail with its quote and its signature, only when there is no ``text``."""

    text: str
    images: frozenset[str] = frozenset()
    everything: str = ""


def reply_of_html(html: str) -> Reply:
    regions = [_region(part) for part in _own_parts(html, quotequail.unwrap_html, "html")]
    text = _joined([_without_phone_line(text) for text, _ in regions])
    return Reply(
        text=text,
        images=frozenset().union(*(images for _, images in regions)),
        everything="" if text else _tidy(_text_of(_tree(html))),
    )


def reply_of_text(text: str) -> Reply:
    text = text.replace("\r\n", "\n")
    own = _joined(
        [
            _without_phone_line(_tidy(DASHES.split(part, maxsplit=1)[0]))
            for part in _own_parts(text, quotequail.unwrap, "text")
        ]
    )
    return Reply(text=own, everything="" if own else _tidy(text))


def one_page(pages: list[str]) -> str:
    """The content of several HTML pages, one after another: quotequail finds no quote past the end of the first."""
    return "".join(lxml_html.tostring(element, encoding="unicode") for page in pages for element in _tree(page).body)


def _own_parts(content: str, unwrap, kind: str) -> list[str]:
    """What the person wrote over and under the quote, or everything when nothing is told for sure from a quote."""
    found = unwrap(content) if content.strip() else None
    if found is None or not _is_the_conversation(found):
        return [content]
    return [found[key] for key in (f"{kind}_top", f"{kind}_bottom") if key in found]


def _is_the_conversation(found: dict[str, str]) -> bool:
    """Whether the quote is the mail that is answered: its line says when or who («El 2 dic, … escribió:»), or its
    headers have the subject. A block a person quotes themselves has neither."""
    if found["type"] == "reply":
        return any(character.isdigit() or character == "@" for character in found.get("date", "") + found.get("from", ""))
    return found["type"] == "forward" and "subject" in found


def _region(html: str) -> tuple[str, frozenset[str]]:
    tree = _tree(html)
    for element in tree.xpath(SIGNATURES):
        element.drop_tree()
    _remove_all(tree.xpath(AFTER_THE_DASHES))
    for link in tree.iter("a"):
        _say_where_it_goes(link)
    sources = tree.xpath('//img/@src[starts-with(., "cid:")]')
    return _tidy(_text_of(tree)), frozenset(unquote(source.removeprefix("cid:")) for source in sources)


def _tree(html: str) -> lxml_html.HtmlElement:
    return lxml_html.document_fromstring(f"<div>{html}</div>")


def _remove_all(nodes: list) -> None:
    """Take texts and elements out of their tree: the texts first, as an element's removal moves the one behind it."""
    for node in nodes:
        if isinstance(node, str):
            owner = node.getparent()
            if node.is_tail:
                owner.tail = None
            else:
                owner.text = None
    for node in nodes:
        if not isinstance(node, str):
            node.drop_tree()


def _say_where_it_goes(link: lxml_html.HtmlElement) -> None:
    """The chat shows plain text: a link whose words are not its address gets it behind them."""
    address = (link.get("href") or "").strip()
    if address.startswith(("http://", "https://")) and address.rstrip("/") not in link.text_content():
        link.tail = f" ({address}){link.tail or ''}"


def _text_of(tree: lxml_html.HtmlElement) -> str:
    return Inscriptis(tree, ParserConfig(css=STRICT_CSS_PROFILE.copy())).get_text()


def _tidy(text: str) -> str:
    lines = (line.rstrip() for line in text.replace("\xa0", " ").replace("﻿", "").split("\n"))
    return BLANK_LINES.sub("\n\n", "\n".join(lines)).strip()


def _without_phone_line(text: str) -> str:
    return PHONE_LINE.sub("", text).strip()


def _joined(texts: list[str]) -> str:
    return "\n\n".join(text for text in texts if text)
