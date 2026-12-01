"""Add review reasons for people links.

The people seed (PR 4b) lists a link whose page is the wrong kind for
its field, and a work-specific link that falls back to "work unknown"
because one side has no appearance in that work.

Revision ID: 9061962e7d4d
Revises: d45ceaff38dd
Create Date: 2026-11-30 17:12:35.282881+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from db.migrations.alembic_utilities import add_pg_enum_values, replace_pg_enum

revision: str = "9061962e7d4d"
down_revision: str | Sequence[str] | None = "d45ceaff38dd"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

KEPT_VALUES = [
    "unresolved_name",
    "unmapped_title",
    "duplicate_short_name",
    "note_too_long",
    "component_archetype",
    "ambiguous_redirect",
    "missing_required",
    "page_failed",
]
ADDED_VALUES = ["unexpected_kind", "missing_appearance"]


def upgrade() -> None:
    """Upgrade schema."""
    add_pg_enum_values("ingest_review_reason", ADDED_VALUES)


def downgrade() -> None:
    """Downgrade schema."""
    # NOTE: review items are bookkeeping a load rewrites, not catalog
    # data, so the ones holding a removed reason are deleted: the
    # type cannot be narrowed while a row still holds one.
    op.execute(
        sa.text(
            "DELETE FROM ingest_review_items WHERE reason::text = ANY(:reasons)"
        ).bindparams(reasons=ADDED_VALUES)
    )
    replace_pg_enum(
        "ingest_review_reason",
        KEPT_VALUES,
        columns=[("ingest_review_items", "reason")],
    )
