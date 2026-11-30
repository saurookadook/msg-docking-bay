"""Entities for ``ingest_review_items`` (PYD-2, PYD-3)."""

from constants.catalog import IngestReviewReason, SourceKind
from models.base.entity import BaseEntityModel
from models.mixins.entity import IdEntityMixin, TimestampsEntityMixin


class IngestReviewItemEntity(BaseEntityModel, IdEntityMixin, TimestampsEntityMixin):
    """A review item, as stored."""

    fandom_page_id: int | None = None
    field: str
    page_title: str | None = None
    reason: IngestReviewReason
    source_kind: SourceKind
    value: str
