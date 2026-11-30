"""Create ingest_review_items table.

Revision ID: 2345d10dbc0e
Revises: 9ecd04358898
Create Date: 2026-11-29 21:54:42.283954+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from db.migrations.alembic_utilities import (
    create_pg_enum,
    drop_pg_enum,
    existing_pg_enum,
)

revision: str = "2345d10dbc0e"
down_revision: str | Sequence[str] | None = "9ecd04358898"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

INGEST_REVIEW_REASON_VALUES = [
    "unresolved_name",
    "unmapped_title",
    "duplicate_short_name",
    "note_too_long",
    "component_archetype",
    "ambiguous_redirect",
    "missing_required",
    "page_failed",
]
SOURCE_KIND_VALUES = [
    "fandom_page",
    "wikidata_item",
    "wikipedia_en_page",
    "wikipedia_ja_page",
]


def upgrade() -> None:
    """Upgrade schema."""
    # Created explicitly so downgrade() can drop it (ALEM-11).
    ingest_review_reason = create_pg_enum(
        "ingest_review_reason", INGEST_REVIEW_REASON_VALUES
    )
    # NOTE: ``source_kind`` belongs to the sources migration
    # (f284c22290a9), which creates and drops it; this one only
    # references it, so downgrade() leaves it in place.
    source_kind = existing_pg_enum("source_kind", SOURCE_KIND_VALUES)
    op.create_table(
        "ingest_review_items",
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column(
            "created_at",
            postgresql.TIMESTAMP(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        # Not a foreign key: the page may have no catalog row at all.
        sa.Column("fandom_page_id", sa.Integer(), nullable=True),
        sa.Column("field", sa.TEXT(), nullable=False),
        # Null for a site-wide item, which has no page; its not-empty
        # check below applies only to a title that is present.
        sa.Column("page_title", sa.TEXT(), nullable=True),
        sa.Column("reason", ingest_review_reason, nullable=False),
        sa.Column("source_kind", source_kind, nullable=False),
        sa.Column("value", sa.TEXT(), nullable=False),
        sa.CheckConstraint(
            "char_length(field) > 0",
            name=op.f("ck_ingest_review_items_field_not_empty"),
        ),
        sa.CheckConstraint(
            "char_length(page_title) > 0",
            name=op.f("ck_ingest_review_items_page_title_not_empty"),
        ),
        sa.CheckConstraint(
            "fandom_page_id > 0",
            name=op.f("ck_ingest_review_items_fandom_page_id_positive"),
        ),
        sa.CheckConstraint(
            "char_length(value) > 0",
            name=op.f("ck_ingest_review_items_value_not_empty"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("ingest_review_items_pkey")),
        # Leads with (source_kind, fandom_page_id), so it also serves
        # the loader's per-page replace. Named by hand: the derived
        # name is over PostgreSQL's 63-character limit (SQLA-3).
        sa.UniqueConstraint(
            "source_kind",
            "fandom_page_id",
            "field",
            "value",
            "reason",
            name=op.f("ingest_review_items_item_key"),
            postgresql_nulls_not_distinct=True,
        ),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("ingest_review_items")
    drop_pg_enum("ingest_review_reason", INGEST_REVIEW_REASON_VALUES)
