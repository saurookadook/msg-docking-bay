"""Sort a Gundam Wiki dump's pages into what the loader writes; pure.

One pass over the dump keeps every article's title and every
redirect, so names in infoboxes resolve to pages, and parses each
page that has an infobox. The page text is dropped once parsed.
"""

import unicodedata
from collections.abc import Iterable, Mapping
from typing import TYPE_CHECKING, Final

from pydantic import AwareDatetime

from ingest.errors import InfoboxError
from ingest.parsers.fandom_infobox import (
    CharacterInfobox,
    FactionInfobox,
    MobileWeaponInfobox,
    SeriesInfobox,
    parse_character,
    parse_faction,
    parse_mobile_weapon,
    parse_series,
)
from ingest.parsers.wikitext import normalize_name
from ingest.services.fandom_dump import MAIN_NAMESPACE, DumpPage
from ingest.value_object import ValueObject

if TYPE_CHECKING:
    from datetime import datetime

REDIRECT_HOPS: Final = 3
"""How many redirects a name may pass through to reach its article.
MediaWiki itself follows one; the dump has a few chains of two."""


class PageRef(ValueObject, frozen=True):
    """An article: the page a name resolves to."""

    page_id: int
    title: str


class PageMeta(PageRef, frozen=True):
    """A loaded page's identity, without its text."""

    revision_id: int


class Redirect(ValueObject, frozen=True):
    """A main-namespace redirect page."""

    target: str
    """The title it points at, which may name a section."""
    title: str


class UnitPage(ValueObject, frozen=True):
    """A unit page in scope, with its parsed infobox."""

    infobox: MobileWeaponInfobox
    page: PageMeta


class WorkPage(ValueObject, frozen=True):
    """A work page, with its parsed infobox."""

    infobox: SeriesInfobox
    page: PageMeta


class CharacterPage(ValueObject, frozen=True):
    """A character page, with its parsed infobox."""

    infobox: CharacterInfobox
    page: PageMeta


class OrganizationPage(ValueObject, frozen=True):
    """An organization (faction) page, with its parsed infobox."""

    infobox: FactionInfobox
    page: PageMeta


class InvalidPage(ValueObject, frozen=True):
    """A page whose infobox lacks a required field (SOUP-12)."""

    missing: tuple[str, ...]
    """Every required field the infobox lacks, as ``InfoboxError``
    named them."""
    page: PageMeta


class ScannedDump(ValueObject, frozen=True):
    """Every page the load needs, sorted, with titles to resolve by."""

    articles: Mapping[str, PageRef]
    """Main-namespace articles, by ``title_key``."""
    characters: tuple[CharacterPage, ...]
    invalid: tuple[InvalidPage, ...]
    newest_revision_at: AwareDatetime | None
    """The newest revision in the whole dump: the run's watermark."""
    organizations: tuple[OrganizationPage, ...]
    pages_seen: int
    redirects: Mapping[str, Redirect]
    """Main-namespace redirects, by ``title_key``."""
    unit_page_ids: frozenset[int]
    """Every Mobile Weapon page: those in scope, out of scope and
    invalid. A name that reaches one names a unit, never a person."""
    units: tuple[UnitPage, ...]
    works: tuple[WorkPage, ...]

    def resolve(self, name: str) -> PageRef | None:
        """Return the article a name is, or redirects to.

        ``None`` for a name with no article, and for a redirect to a
        section (``Page#Section``) or to another namespace: neither is
        a page of its own (decision 11).
        """
        key = title_key(name)
        for _ in range(REDIRECT_HOPS + 1):
            if (article := self.articles.get(key)) is not None:
                return article
            if (redirect := self.redirects.get(key)) is None:
                return None
            if "#" in redirect.target:
                return None
            key = title_key(redirect.target)
        return None

    def redirects_to(self, page_ids: Iterable[int]) -> dict[str, int]:
        """Return each redirect title that reaches one of the pages."""
        wanted = set(page_ids)
        found: dict[str, int] = {}
        for redirect in self.redirects.values():
            article = self.resolve(redirect.title)
            if article is not None and article.page_id in wanted:
                found[redirect.title] = article.page_id
        return found


def scan(pages: Iterable[DumpPage]) -> ScannedDump:
    """Sort the dump's pages, parsing each infobox once."""
    sorted_pages = _SortedPages()
    articles: dict[str, PageRef] = {}
    redirects: dict[str, Redirect] = {}
    newest: datetime | None = None
    seen = 0
    for page in pages:
        seen += 1
        if newest is None or page.revision_at > newest:
            newest = page.revision_at
        if page.namespace != MAIN_NAMESPACE:
            continue
        key = title_key(page.title)
        if page.redirect_to is not None:
            redirects[key] = Redirect(target=page.redirect_to, title=page.title)
            continue
        articles[key] = PageRef(page_id=page.page_id, title=page.title)
        # A cheap test first: parsing every article's wikitext would
        # triple the scan's time, and only infobox pages are loaded.
        if "Infobox" not in page.text:
            continue
        sorted_pages.add(page)
    return ScannedDump(
        articles=articles,
        characters=tuple(sorted_pages.characters),
        invalid=tuple(sorted_pages.invalid),
        newest_revision_at=newest,
        organizations=tuple(sorted_pages.organizations),
        pages_seen=seen,
        redirects=redirects,
        unit_page_ids=frozenset(sorted_pages.unit_page_ids),
        units=tuple(sorted_pages.units),
        works=tuple(sorted_pages.works),
    )


def title_key(title: str) -> str:
    """Return the form MediaWiki matches a title in.

    Underscores are spaces, the first letter is a capital, and NFKC
    folds full-width forms, which the wiki uses in some names so a
    comma does not split a list: a full-width comma is a comma.
    """
    text = normalize_name(unicodedata.normalize("NFKC", title))
    return text[:1].upper() + text[1:]


class _SortedPages:
    """The infobox pages ``scan`` has parsed so far, by kind."""

    def __init__(self) -> None:
        self.characters: list[CharacterPage] = []
        self.organizations: list[OrganizationPage] = []
        self.invalid: list[InvalidPage] = []
        self.unit_page_ids: set[int] = set()
        self.units: list[UnitPage] = []
        self.works: list[WorkPage] = []

    def add(self, page: DumpPage) -> None:
        """Parse a page's infobox and keep it with its kind."""
        meta = PageMeta(
            page_id=page.page_id, revision_id=page.revision_id, title=page.title
        )
        try:
            unit = parse_mobile_weapon(title=page.title, text=page.text)
        except InfoboxError as exc:
            self.invalid.append(InvalidPage(missing=exc.missing, page=meta))
            self.unit_page_ids.add(page.page_id)
            return
        if unit is not None:
            self.unit_page_ids.add(page.page_id)
            if unit.unit_type is not None:
                self.units.append(UnitPage(infobox=unit, page=meta))
            return
        work = parse_series(title=page.title, text=page.text)
        if work is not None:
            self.works.append(WorkPage(infobox=work, page=meta))
            return
        character = parse_character(title=page.title, text=page.text)
        if character is not None:
            self.characters.append(CharacterPage(infobox=character, page=meta))
            return
        faction = parse_faction(title=page.title, text=page.text)
        if faction is not None:
            self.organizations.append(OrganizationPage(infobox=faction, page=meta))
