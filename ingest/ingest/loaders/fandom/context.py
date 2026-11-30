"""What every step of a load shares: its session, counts and IDs."""

import logging
import uuid
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, Final, NotRequired, Protocol, TypedDict

from constants.catalog import IngestReviewReason, SourceKind
from ingest.runs import RunStats, summarize_error
from ingest.slugs import SlugPlan, slugify
from models.base.facade import SlugKey
from models.ingest_review_item.facade import IngestReviewItemFacade

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator
    from datetime import datetime

    from sqlalchemy.orm import Session

    from ingest.loaders.fandom_pages import PageMeta, ScannedDump
    from ingest.parsers.fandom_infobox import Appearance

logger = logging.getLogger(__name__)

KIND: Final = SourceKind.FANDOM_PAGE


class PageKind(StrEnum):
    """What a loaded page is, by the infobox it opens with."""

    UNIT = "unit"
    WORK = "work"
    ORGANIZATION = "organization"
    CHARACTER = "character"


GONE_LABELS: Final[Mapping[PageKind, str]] = {
    PageKind.UNIT: "suits",
    PageKind.WORK: "works",
    PageKind.ORGANIZATION: "organizations",
    PageKind.CHARACTER: "characters",
}
"""What each kind's rows are called in the gone counts, in order."""


class ReviewItem(TypedDict):
    """One review item, before its page's key columns are added."""

    field: str
    reason: IngestReviewReason
    value: str
    page_title: NotRequired[str | None]
    """Set only when the item names its own title: a failed part,
    listed site-wide; otherwise the page's title is used."""


@dataclass
class LoadReport:
    """What a load found, beyond the run's counts."""

    gone: Counter[PageKind] = field(default_factory=Counter[PageKind])
    """Each kind's rows with a page ID no page of the kind in this
    dump has: kept, and counted."""
    review_items: Counter[IngestReviewReason] = field(
        default_factory=Counter[IngestReviewReason]
    )
    """The review items written, by reason."""

    def gone_counts(self) -> dict[str, int]:
        """Return the gone counts by label, in ``GONE_LABELS`` order."""
        return {label: self.gone[kind] for kind, label in GONE_LABELS.items()}


@dataclass(frozen=True)
class KindSlugs:
    """One page kind's slugs: the plan, the stored rows, old slugs."""

    plan: SlugPlan
    keys: Sequence[SlugKey]
    """The kind's stored rows, read before the load wrote any."""
    redirects: Mapping[int, Sequence[str]]
    """Each page's old slugs (decision 7)."""

    def row_ids(self) -> dict[int, uuid.UUID]:
        """Return each stored row's ID, by its page ID."""
        return {key.fandom_page_id: key.id for key in self.keys if key.fandom_page_id}


class Paged(Protocol):
    """A page of any kind the scan sorted."""

    @property
    def page(self) -> PageMeta:
        """The page's identity."""
        ...


class LoadContext:
    """The state a load builds up as its steps run.

    The steps run in decision 15's order, and each reads the IDs the
    steps before it wrote.
    """

    def __init__(
        self,
        session: Session,
        stats: RunStats,
        *,
        scanned: ScannedDump,
        retrieved_at: datetime,
    ) -> None:
        """Start a load with nothing written yet."""
        self.session: Session = session
        self.stats: RunStats = stats
        self.scanned: ScannedDump = scanned
        self.retrieved_at: datetime = retrieved_at
        self.report: LoadReport = LoadReport()
        self.site_items: list[ReviewItem] = []
        """Items no single page owns, replaced together in one step."""
        self.source_ids: dict[int, uuid.UUID] = {}
        self.continuity_ids: dict[str, uuid.UUID] = {}
        self.work_ids: dict[int, uuid.UUID] = {}
        self.suit_ids: dict[int, uuid.UUID] = {}
        self.character_ids: dict[int, uuid.UUID] = {}
        self.organization_ids: dict[int, uuid.UUID] = {}
        self.designer_ids: dict[str, uuid.UUID] = {}
        """Each written designer, by ``designer_key``."""
        self.committed_appearances: set[tuple[uuid.UUID, uuid.UUID]] = set()
        """Each committed appearance this load, as (row ID, work ID):
        a suit's, a character's or an organization's. A link in a work
        needs both of its sides here (decision 11)."""
        self.page_kinds: dict[int, PageKind] = {
            **{work.page.page_id: PageKind.WORK for work in scanned.works},
            **dict.fromkeys(scanned.unit_page_ids, PageKind.UNIT),
            **{page.page.page_id: PageKind.CHARACTER for page in scanned.characters},
            **{
                page.page.page_id: PageKind.ORGANIZATION
                for page in scanned.organizations
            },
        }
        self._reviews: IngestReviewItemFacade = IngestReviewItemFacade(
            db_session=session
        )

    def continuity_id(self, era: str | None) -> uuid.UUID | None:
        """Return the written era's ID; ``None`` for no era."""
        return self.continuity_ids.get(era_slug(era)) if era else None

    def work_id(self, title: str) -> uuid.UUID | None:
        """Return the written work a title is, or redirects to."""
        return self._row_id(title, self.work_ids)

    def suit_id(self, title: str) -> uuid.UUID | None:
        """Return the written suit a title is, or redirects to."""
        return self._row_id(title, self.suit_ids)

    def page_of_kind(
        self,
        name: str,
        kind: PageKind,
        *,
        field_name: str,
        items: list[ReviewItem],
    ) -> int | None:
        """Return the page a name reaches, when it is a ``kind`` page.

        Otherwise list the name in ``items``: ``unresolved_name`` for a
        name with no page, ``unexpected_kind`` for another kind's page.
        """
        ref = self.scanned.resolve(name)
        if ref is None:
            reason = IngestReviewReason.UNRESOLVED_NAME
        elif self.page_kinds.get(ref.page_id) is not kind:
            reason = IngestReviewReason.UNEXPECTED_KIND
        else:
            return ref.page_id
        items.append(item(reason, field_name=field_name, value=name))
        return None

    def appearance_work_ids(
        self, appearances: Iterable[Appearance], items: list[ReviewItem]
    ) -> list[uuid.UUID]:
        """Return the works a page's ``series`` names, each once.

        A series that resolves to no written work is listed in
        ``items`` (decision 5).
        """
        found: dict[uuid.UUID, None] = {}
        for appearance in appearances:
            work_id = self.work_id(appearance.title)
            if work_id is None:
                items.append(
                    item(
                        IngestReviewReason.UNRESOLVED_NAME,
                        field_name="series",
                        value=appearance.title,
                    )
                )
                continue
            found[work_id] = None
        return list(found)

    def replace_items(self, page: PageMeta | None, items: Iterable[ReviewItem]) -> None:
        """Replace a page's review items; ``None`` for site-wide ones.

        The caller commits.
        """
        written = self._reviews.replace_for_page(
            source_kind=KIND,
            fandom_page_id=page.page_id if page else None,
            items=[
                {"page_title": page.title if page else None, **item} for item in items
            ],
        )
        self.report.review_items.update(row.reason for row in written)

    def slugged[P: Paged](
        self, pages: Iterable[P], plan: SlugPlan
    ) -> Iterator[tuple[P, str]]:
        """Yield each page with its planned slug.

        A page the plan has no slug for is listed for review and left
        out (decision 5), committed before the next is yielded.
        """
        for paged in pages:
            slug = plan.slugs.get(paged.page.page_id)
            if slug is None:
                self._skip_unmapped(paged.page)
                continue
            yield paged, slug

    def fail(self, page: PageMeta, exc: Exception) -> None:
        """Roll back a page and list it for review (decision 16).

        The summary is a SQLSTATE and constraint, or a class name:
        never the message, which can quote the page's text.
        """
        self.session.rollback()
        summary = summarize_error(exc)
        logger.warning(
            "Could not load page_id=%s title='%s': %s",
            page.page_id,
            page.title,
            summary,
        )
        self.stats.error_count += 1
        self.replace_items(
            page,
            [item(IngestReviewReason.PAGE_FAILED, field_name="page", value=summary)],
        )
        self.session.commit()

    def _skip_unmapped(self, page: PageMeta) -> None:
        """List a page whose title has no slug, and write nothing."""
        self.replace_items(
            page,
            [
                item(
                    IngestReviewReason.UNMAPPED_TITLE,
                    field_name="title",
                    value=page.title,
                )
            ],
        )
        self.session.commit()

    def _row_id(self, title: str, ids: dict[int, uuid.UUID]) -> uuid.UUID | None:
        ref = self.scanned.resolve(title)
        return ids.get(ref.page_id) if ref else None


def item(reason: IngestReviewReason, *, field_name: str, value: str) -> ReviewItem:
    """Build a review item for one offending value."""
    return {"field": field_name, "reason": reason, "value": value}


def era_slug(era: str) -> str:
    """Return an era's slug; ``""`` for one that has none.

    An era with no slug was listed for review and has no row, so the
    empty slug finds nothing.
    """
    return slugify(era) or ""
