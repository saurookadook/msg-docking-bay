"""Add a review reason for organization parent cycles.

The people seed writes an organization's parent from its page. A chain
of parents that loops gets no parent, and is listed for review.

Revision ID: d6f98a8fb615
Revises: 9061962e7d4d
Create Date: 2026-11-30 17:25:52.805573+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from db.migrations.alembic_utilities import add_pg_enum_values, replace_pg_enum

revision: str = "d6f98a8fb615"
down_revision: str | Sequence[str] | None = "9061962e7d4d"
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
    "unexpected_kind",
    "missing_appearance",
]
ADDED_VALUES = ["parent_cycle"]


def upgrade() -> None:
    """Upgrade schema."""
    add_pg_enum_values("ingest_review_reason", ADDED_VALUES)


def downgrade() -> None:
    """Downgrade schema."""
    # NOTE: review items are bookkeeping a load rewrites, so the ones
    # holding the removed reason are deleted (as in 9061962e7d4d).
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
