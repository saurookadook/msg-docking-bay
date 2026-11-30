"""The ``ingest_review_items`` table: values a loader set aside."""

from sqlalchemy import UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from constants.catalog import IngestReviewReason, SourceKind
from constants.db_types import INGEST_REVIEW_REASON_DB_TYPE, SOURCE_KIND_DB_TYPE
from db.base_db import BaseDB
from models.mixins.checks import not_empty, positive
from models.mixins.db import TimestampsDB


class IngestReviewItemDB(BaseDB, TimestampsDB):
    """A value the loader would have had to guess, so it wrote nothing.

    Bookkeeping rather than catalog data: each load replaces a page's
    items with the ones it found this time, so the list always
    describes the latest load. No route serves it.
    """

    fandom_page_id: Mapped[int | None]
    """The page the value came from; null for a site-wide item, such
    as a short name two pages claim.

    Not a foreign key: the page may have no catalog row at all, which
    is often why it is here.
    """
    field: Mapped[str]
    """The infobox field, or ``title`` for the page title itself."""
    page_title: Mapped[str | None]
    """The page's title, or for a site-wide item the thing it is about
    (a part that could not be written); null when there is none.

    In the item's key: two site-wide items with the same field, value
    and reason can be about two different parts.
    """
    reason: Mapped[IngestReviewReason] = mapped_column(INGEST_REVIEW_REASON_DB_TYPE)
    source_kind: Mapped[SourceKind] = mapped_column(SOURCE_KIND_DB_TYPE)
    value: Mapped[str]
    """The one offending value, as written; never the whole infobox."""

    __table_args__ = (
        not_empty("field"),
        not_empty("page_title"),
        positive("fandom_page_id"),
        not_empty("value"),
        # Leads with (source_kind, fandom_page_id), so it also serves
        # the per-page replace. NULLS NOT DISTINCT: without it, every
        # site-wide item would be distinct from its own repeat. Named
        # here: the derived name is over 63 characters (SQLA-3).
        UniqueConstraint(
            "source_kind",
            "fandom_page_id",
            "page_title",
            "field",
            "value",
            "reason",
            name="ingest_review_items_item_key",
            postgresql_nulls_not_distinct=True,
        ),
    )
