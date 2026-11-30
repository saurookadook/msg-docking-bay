"""Sort a Gundam Wiki dump's pages into what the loader writes; pure.

One pass over the dump keeps every article's title and every
redirect, so names in infoboxes resolve to pages, and parses each
page that has an infobox. The page text is dropped once parsed.
"""

import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Final

from ingest.errors import InfoboxError
from ingest.parsers.fandom_infobox import (
    MobileWeaponInfobox,
    SeriesInfobox,
    parse_mobile_weapon,
    parse_series,
)
from ingest.parsers.wikitext import normalize_name
from ingest.services.fandom_dump import MAIN_NAMESPACE, DumpPage

REDIRECT_HOPS: Final = 3
"""How many redirects a name may pass through to reach its article.
MediaWiki itself follows one; the dump has a few chains of two."""


@dataclass(frozen=True)
class PageRef:
    """An article: the page a name resolves to."""

    page_id: int
    title: str


@dataclass(frozen=True)
class PageMeta:
    """A loaded page's identity, without its text."""

    page_id: int
    revision_id: int
    title: str


@dataclass(frozen=True)
class UnitPage:
    """A unit page in scope, with its parsed infobox."""

    infobox: MobileWeaponInfobox
    page: PageMeta


@dataclass(frozen=True)
class WorkPage:
    """A work page, with its parsed infobox."""

    infobox: SeriesInfobox
    page: PageMeta


@dataclass(frozen=True)
class InvalidPage:
    """A page whose infobox lacks a required field (SOUP-12)."""

    error: InfoboxError
    page: PageMeta


@dataclass
class ScannedDump:
    """Every page the load needs, sorted, with titles to resolve by."""

    articles: dict[str, PageRef] = field(default_factory=dict[str, PageRef])
    """Main-namespace articles, by ``title_key``."""
    invalid: list[InvalidPage] = field(default_factory=list[InvalidPage])
    newest_revision_at: datetime | None = None
    """The newest revision in the whole dump: the run's watermark."""
    pages_seen: int = 0
    redirects: dict[str, tuple[str, str]] = field(
        default_factory=dict[str, tuple[str, str]]
    )
    """Main-namespace redirects, by ``title_key``: title and target."""
    units: list[UnitPage] = field(default_factory=list[UnitPage])
    works: list[WorkPage] = field(default_factory=list[WorkPage])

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
            target = redirect[1]
            if "#" in target:
                return None
            key = title_key(target)
        return None

    def redirects_to(self, page_ids: Iterable[int]) -> dict[str, int]:
        """Return each redirect title that reaches one of the pages."""
        wanted = set(page_ids)
        found: dict[str, int] = {}
        for title, _ in self.redirects.values():
            article = self.resolve(title)
            if article is not None and article.page_id in wanted:
                found[title] = article.page_id
        return found


def scan(pages: Iterable[DumpPage]) -> ScannedDump:
    """Sort the dump's pages, parsing each infobox once."""
    scanned = ScannedDump()
    for page in pages:
        scanned.pages_seen += 1
        if (
            scanned.newest_revision_at is None
            or page.revision_at > scanned.newest_revision_at
        ):
            scanned.newest_revision_at = page.revision_at
        if page.namespace != MAIN_NAMESPACE:
            continue
        key = title_key(page.title)
        if page.redirect_to is not None:
            scanned.redirects[key] = (page.title, page.redirect_to)
            continue
        scanned.articles[key] = PageRef(page_id=page.page_id, title=page.title)
        # A cheap test first: parsing every article's wikitext would
        # triple the scan's time, and only infobox pages are loaded.
        if "Infobox" not in page.text:
            continue
        _sort(scanned, page)
    return scanned


def title_key(title: str) -> str:
    """Return the form MediaWiki matches a title in.

    Underscores are spaces, the first letter is a capital, and NFKC
    folds full-width forms, which the wiki uses in some names so a
    comma does not split a list: a full-width comma is a comma.
    """
    text = normalize_name(unicodedata.normalize("NFKC", title))
    return text[:1].upper() + text[1:]


def _sort(scanned: ScannedDump, page: DumpPage) -> None:
    meta = PageMeta(
        page_id=page.page_id, revision_id=page.revision_id, title=page.title
    )
    try:
        unit = parse_mobile_weapon(title=page.title, text=page.text)
    except InfoboxError as exc:
        scanned.invalid.append(InvalidPage(error=exc, page=meta))
        return
    if unit is not None:
        if unit.unit_type is not None:
            scanned.units.append(UnitPage(infobox=unit, page=meta))
        return
    work = parse_series(title=page.title, text=page.text)
    if work is not None:
        scanned.works.append(WorkPage(infobox=work, page=meta))
