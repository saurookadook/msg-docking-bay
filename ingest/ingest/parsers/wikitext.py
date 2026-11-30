"""Turn infobox wikitext into plain values and list entries; pure.

The Gundam Wiki's infoboxes write lists in one small grammar: entries
separated by newlines or commas, each ``[N[-M] x] name [TAG][/[TAG]]
[~note]``, with the ``x`` often a multiplication sign. This module
reads that grammar and nothing site-specific beyond it, so the field
maps live in ``fandom_infobox``.
"""

import re
import unicodedata
from typing import TYPE_CHECKING, Final

import mwparserfromhell
from mwparserfromhell.nodes import (
    Comment,
    ExternalLink,
    HTMLEntity,
    Tag,
    Template,
    Text,
    Wikilink,
)

from ingest.value_object import ValueObject

if TYPE_CHECKING:
    from mwparserfromhell.nodes import Node
    from mwparserfromhell.wikicode import Wikicode

_INVISIBLE: Final = re.compile(r"[\u200b-\u200f\u2060\ufeff]")
"""Zero-width marks and joiners, such as the U+200E that five pages
put after ``Infobox/Mobile Weapon``."""

_REF_MARKER: Final = re.compile(r"\[ref:[^\]]*\]")
"""The wiki's inline source marker, ``[ref:gundamofficial.com …]``:
square brackets like a series tag, but never one."""

_ENTRY_SEPARATOR: Final = re.compile(r"\n|,(?!\d{3}(?!\d))")
"""A newline, or a comma that is no thousands separator (``3,200``)."""

_QUANTITY: Final = re.compile(
    r"^(\d+)\s*(?:-\s*(\d+))?\s*[\N{MULTIPLICATION SIGN}xX]\s+(?=\S)"
)
"""A count: ``2 x Beam Saber`` or ``1-2 x Hyper Bazooka``, with a
multiplication sign or a letter x."""

_TAGS: Final = re.compile(r"\s*((?:\[[^\[\]]+\]\s*/?\s*)+)$")
"""Trailing series tags: ``[MSG]``, ``[MSG]/[MSG I]``."""

_TAG: Final = re.compile(r"\[([^\[\]]+)\]")

_LITERAL_COMMA: Final = "\ue000"
"""Stands in for an entity comma (``&#44;``) until entries are split.

The wiki writes ``Space&#44; To the End of a Flash`` precisely so the
comma does not separate entries; decoding it before the split would.
"""


class Quantity(ValueObject, frozen=True):
    """A listed count: ``2 x`` is two to two, ``0-2 x`` up to two.

    ``low`` is at least zero, and ``high`` at least one and at least
    ``low``; ``_entry`` gives no quantity for anything else.
    """

    low: int
    high: int


class Entry(ValueObject, frozen=True):
    """One entry of a list field, as the infobox writes it."""

    name: str
    """The entry without its count, tags or note; for ``Page;Label``,
    the label."""
    note: str | None = None
    """The text after the first ``~``. What it means is the field's to
    say: free text on a part, ``first~last`` episodes on ``series``,
    a ``V`` or ``C`` lineage suffix on ``archetype``; each field's
    reader in ``fandom_infobox`` parses it."""
    page: str | None = None
    """The page a ``Page;Label`` entry links; ``None`` for a plain one,
    whose name is its own link."""
    quantity: Quantity | None = None
    """The ``N x`` or ``N-M x`` count; ``None`` when none is written,
    or when it counts nothing (``0 x``, ``3-1 x``)."""
    tags: tuple[str, ...] = ()
    """Series short names, or now and then a full series title."""

    @property
    def target(self) -> str:
        """The page the entry points at: its link, or else its name."""
        return self.page or self.name


def normalize_name(name: str) -> str:
    """Strip invisible marks and outer space, and use spaces for ``_``.

    Template, field and page names are compared after this, since
    MediaWiki treats ``_`` and space alike in titles.
    """
    return " ".join(_INVISIBLE.sub("", name).replace("_", " ").split())


def find_template(text: str, *, name: str) -> Wikicode | None:
    """Return the first top-level template called ``name``, parsed.

    The template itself is returned as the only node of a ``Wikicode``,
    so callers read its parameters through ``template_fields``.

    Markup the parser cannot match later on a page (five of the 2026
    dump's infobox pages, the Turn A Gundam's among them) can make it
    read the whole page as text, template and all. A page that opens
    with a template therefore gets a second try: its balanced
    ``{{...}}`` span, parsed alone.
    """
    found = _top_level_template(text, name=name)
    if found is None and (opening := _leading_template(text)) is not None:
        found = _top_level_template(opening, name=name)
    return found


def template_fields(code: Wikicode) -> dict[str, Wikicode]:
    """Return a parsed template's parameters by normalized name.

    A repeated parameter keeps its last value, as MediaWiki renders it.
    """
    template = code.nodes[0]
    assert isinstance(template, Template)
    return {normalize_name(str(param.name)): param.value for param in template.params}


def plain_text(code: Wikicode) -> str:
    """Return a value's text with the markup taken out.

    Comments, ``<ref>`` notes and nested templates go; a link becomes
    its label (or its target, when it has none); ``<br>`` becomes a
    newline, which separates list entries. An entity comma stays
    escaped: read the text through ``entries`` or ``literal``.
    """
    text = "".join(_node_text(node) for node in code.nodes)
    text = _REF_MARKER.sub("", _INVISIBLE.sub("", text)).replace("\xa0", " ")
    return "\n".join(line.strip() for line in text.strip().splitlines())


def literal(text: str) -> str:
    """Return ``plain_text`` output as one value, entity commas too."""
    return text.replace(_LITERAL_COMMA, ",")


def entries(text: str) -> list[Entry]:
    """Split a list value into entries, skipping empty ones.

    A trailing comma (``22.6~MS,``) leaves an empty entry, dropped here.
    """
    return [_entry(part) for part in _ENTRY_SEPARATOR.split(text) if part.strip()]


def _top_level_template(text: str, *, name: str) -> Wikicode | None:
    for node in mwparserfromhell.parse(text).nodes:
        if isinstance(node, Template) and normalize_name(str(node.name)) == name:
            return mwparserfromhell.parse(str(node))
    return None


def _leading_template(text: str) -> str | None:
    """Return the template a page opens with, by matching braces."""
    start = len(text) - len(text.lstrip())
    if not text.startswith("{{", start):
        return None
    depth = 0
    index = start
    while index < len(text) - 1:
        pair = text[index : index + 2]
        if pair in ("{{", "}}"):
            depth += 1 if pair == "{{" else -1
            index += 2
            if depth == 0:
                return text[start:index]
            continue
        index += 1
    return None


def _entry(raw: str) -> Entry:
    head, tilde, note = raw.strip().partition("~")
    quantity = None
    if match := _QUANTITY.match(head):
        low = int(match.group(1))
        high = int(match.group(2) or match.group(1))
        head = head[match.end() :]
        # NOTE: zero starts a range ("0-2 x": up to two), but a count of
        # zero, or a range that runs backwards, counts nothing.
        if high > 0 and high >= low:
            quantity = Quantity(low=low, high=high)
    tags: tuple[str, ...] = ()
    if match := _TAGS.search(head):
        tags = tuple(literal(tag.strip()) for tag in _TAG.findall(match.group(1)))
        head = head[: match.start()]
    page, semicolon, label = head.partition(";")
    return Entry(
        name=_squeeze(label if semicolon and label.strip() else page),
        note=(literal(note.strip()) or None) if tilde else None,
        page=(_squeeze(page) or None) if semicolon else None,
        quantity=quantity,
        tags=tags,
    )


def _squeeze(text: str) -> str:
    return literal(" ".join(text.split()))


def _node_text(node: Node) -> str:
    match node:
        case Text():
            return node.value
        case Comment() | Template():
            return ""
        case Wikilink():
            return plain_text(node.text if node.text is not None else node.title)
        case ExternalLink():
            return plain_text(node.title) if node.title is not None else str(node.url)
        case HTMLEntity():
            text = unicodedata.normalize("NFC", node.normalize())
            return _LITERAL_COMMA if text == "," else text
        case Tag() if str(node.tag).lower() == "br":
            return "\n"
        case Tag() if str(node.tag).lower() == "ref":
            return ""
        case Tag():
            return plain_text(node.contents)
        case _:
            return str(node)
