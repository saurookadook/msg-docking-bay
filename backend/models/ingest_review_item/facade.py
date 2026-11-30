"""Data access for ``ingest_review_items`` (SQLA-16)."""

from collections.abc import Mapping, Sequence
from typing import Any, Final

from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert

from constants.catalog import SourceKind
from models.base.facade import BaseFacade
from models.ingest_review_item.db import IngestReviewItemDB
from models.ingest_review_item.entity import IngestReviewItemEntity

_SET_HERE: Final = frozenset({"fandom_page_id", "id", "source_kind"})
"""Columns ``replace_for_page`` sets itself, or the database does."""


class IngestReviewItemFacade(BaseFacade):
    """Replace the review items a load found for one page."""

    def replace_for_page(
        self,
        *,
        source_kind: SourceKind,
        fandom_page_id: int | None,
        items: Sequence[Mapping[str, Any]],
    ) -> list[IngestReviewItemEntity]:
        """Swap a page's review items for the ones found this time.

        Items are bookkeeping, not catalog data, so the old ones are
        deleted rather than kept: the list describes the latest load. A
        ``fandom_page_id`` of ``None`` replaces the site-wide items.

        Args:
            source_kind: the source the page belongs to.
            fandom_page_id: the page, or ``None`` for site-wide items.
            items: each item's ``field``, ``value``, ``reason`` and
                optional ``page_title``; the key columns come from the
                other arguments. A repeated item is written once.

        Returns:
            The page's items as now stored, in insertion order.

        Raises:
            ValueError: when an item names a key that is not a column,
                or one of the key columns the other arguments set
                (SQLA-26); nothing is deleted then.
        """
        allowed = set(IngestReviewItemDB.__table__.c.keys()) - _SET_HERE
        for item in items:
            if unknown := sorted(set(item) - allowed):
                raise ValueError(
                    f"Not item columns of ingest_review_items: {', '.join(unknown)}"
                )
        self.db_session.execute(
            delete(IngestReviewItemDB).where(
                IngestReviewItemDB.source_kind == source_kind,
                IngestReviewItemDB.fandom_page_id.is_not_distinct_from(fandom_page_id),
            )
        )
        if not items:
            return []
        rows = [
            {**item, "fandom_page_id": fandom_page_id, "source_kind": source_kind}
            for item in items
        ]
        # NOTE: rows as parameters, not ``.values()``: only the
        # executemany form can return them in the order they were given.
        written = self.db_session.scalars(
            insert(IngestReviewItemDB)
            .on_conflict_do_nothing(constraint="ingest_review_items_item_key")
            .returning(IngestReviewItemDB, sort_by_parameter_order=True),
            rows,
        ).all()
        return [IngestReviewItemEntity.model_validate(row) for row in written]
