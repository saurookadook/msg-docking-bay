"""Derive catalog slugs from page titles, and plan them; pure (PY-33).

Slugs are the public key (catalog-read-api.md D2), so they follow the
page title and never a guess:

- A title folds to ASCII: full-width forms and accents through Unicode
  normalization, Greek letters to their English names (nu, zeta),
  and a short symbol map (``∀`` → ``turn-a``). A title that still holds
  another character gets no slug; the loader lists it for review.
- An existing row keeps its slug. A new or renamed row whose slug is
  taken, even as another row's old one, gets ``-<fandom_page_id>``;
  among new rows, the lowest page ID keeps the bare slug, so the
  outcome never depends on load order.
- A renamed row's old slug becomes a redirect.
"""

import re
import unicodedata
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Final

from pydantic import Field

from ingest.value_object import ValueObject

if TYPE_CHECKING:
    from models.base.facade import SlugKey

SYMBOLS: Final[Mapping[str, str]] = {
    "\N{FOR ALL}": "turn-a",
    "\N{INFINITY}": "infinite",
}
"""Symbols folding would drop, by the names the wiki's articles use:
*∀ Gundam* is the Turn A Gundam, and *∞ Justice* the Infinite Justice.
Each stands as a word of its own (``system-turn-a-99``)."""

_NOT_SLUG: Final = re.compile(r"[^a-z0-9]+")


def slugify(title: str) -> str | None:
    """Return the slug for a title, or ``None`` if one would be a guess.

    The Nu Gundam's title folds to ``rx-93-nu-gundam``, the Double
    Zeta's (two capital zetas) to ``msz-010-zetazeta-gundam``, and the
    Ground Type's, with its full-width brackets, to ``rx-79-g-gundam``.
    Punctuation of any script separates words, as ASCII punctuation
    does. ``None`` for a title with a character the
    folding cannot spell, such as a kanji or a star.
    """
    words: list[str] = []
    text = unicodedata.normalize("NFKC", title)
    for char in unicodedata.normalize("NFKD", text):
        if unicodedata.combining(char):
            continue
        spelled = _spell(char)
        if spelled is None:
            return None
        words.append(spelled)
    slug = _NOT_SLUG.sub("-", "".join(words).lower()).strip("-")
    return slug or None


class SlugPlan(ValueObject, frozen=True):
    """The slugs a load writes, and what it found it could not slug."""

    redirects: Mapping[str, int] = Field(default_factory=dict[str, int])
    """Old slugs of renamed rows, to the page ID of their row."""
    slugs: Mapping[int, str] = Field(default_factory=dict[int, str])
    """Every incoming page's slug, by page ID: kept, new or renamed."""
    unmapped: tuple[int, ...] = ()
    """Pages with no slug to give: the title cannot be spelled, or even
    the suffixed slug is taken. They get no row this load."""


def plan_slugs(titles: Mapping[int, str], existing: Sequence[SlugKey]) -> SlugPlan:
    """Plan the slugs for one table's incoming pages.

    Args:
        titles: each incoming page's title, by page ID.
        existing: every row the table holds now, including rows whose
            pages are not in this load and rows with no page at all;
            their slugs stay taken. A ``Sequence``: it is read twice.
    """
    redirects: dict[str, int] = {}
    slugs: dict[int, str] = {}
    unmapped: list[int] = []
    held_by = {key.fandom_page_id: key.slug for key in existing if key.fandom_page_id}
    taken = {key.slug for key in existing}
    moving: list[tuple[int, str]] = []
    for page_id, title in sorted(titles.items()):
        base = slugify(title)
        if base is None:
            unmapped.append(page_id)
            continue
        slug = held_by.get(page_id)
        if slug in (base, _suffixed(base, page_id)):
            slugs[page_id] = slug
            continue
        moving.append((page_id, base))
    # Every slug a row holds now stays taken for the whole plan, a
    # renamed row's old one included: the rows are written one page at
    # a time, so a slug freed in the plan may not be free yet when the
    # row that takes it is written.
    for page_id, base in moving:
        slug = base if base not in taken else _suffixed(base, page_id)
        if slug in taken:
            unmapped.append(page_id)
            continue
        taken.add(slug)
        slugs[page_id] = slug
        if (old := held_by.get(page_id)) is not None:
            redirects[old] = page_id
    return SlugPlan(redirects=redirects, slugs=slugs, unmapped=tuple(unmapped))


class RedirectPlan(ValueObject, frozen=True):
    """Old slugs from the wiki's redirect pages, and doubtful ones."""

    ambiguous: tuple[str, ...] = ()
    """Redirect titles whose slug is a current slug, or is claimed by
    redirects to two different pages."""
    redirects: Mapping[str, int] = Field(default_factory=dict[str, int])
    """Old slugs to the page ID of their row."""


def plan_redirect_slugs(
    *, redirects: Mapping[str, int], slug_owners: Mapping[str, int | None]
) -> RedirectPlan:
    """Turn the wiki's redirect pages into old slugs (D2).

    ``RX-78-2`` redirects to ``RX-78-2 Gundam``, so ``rx-78-2`` is an
    old slug of that suit. A current slug always wins, so a redirect
    that would shadow one is left out, as is one two pages claim.

    Args:
        redirects: each redirect title, by the page ID it points to.
        slug_owners: each current slug in the table, to its row's
            page ID (``None`` for a row with no page).
    """
    ambiguous: list[str] = []
    found: dict[str, int] = {}
    claims: dict[str, set[int]] = {}
    titles: dict[str, list[str]] = {}
    for title, page_id in sorted(redirects.items()):
        slug = slugify(title)
        if slug is None or slug_owners.get(slug, -1) == page_id:
            continue
        claims.setdefault(slug, set()).add(page_id)
        titles.setdefault(slug, []).append(title)
    for slug, page_ids in sorted(claims.items()):
        if slug in slug_owners or len(page_ids) > 1:
            ambiguous.extend(titles[slug])
            continue
        found[slug] = next(iter(page_ids))
    return RedirectPlan(ambiguous=tuple(ambiguous), redirects=found)


def _spell(char: str) -> str | None:
    if char.isascii():
        return char
    if char in SYMBOLS:
        return f" {SYMBOLS[char]} "
    name = unicodedata.name(char, "")
    if name.startswith("GREEK ") and " LETTER " in name:
        # GREEK SMALL LETTER NU is "nu"; FINAL SIGMA is "sigma".
        return name.rsplit(" ", 1)[1].lower()
    if unicodedata.category(char).startswith(("P", "Z")):
        return " "
    return None


def _suffixed(base: str, page_id: int) -> str:
    return f"{base}-{page_id}"
