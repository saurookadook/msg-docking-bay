"""Add updated_at to ingest review items.

RDB-17: every entity table has both timestamps. A review item is only
ever deleted and written again, so its updated_at stays equal to its
created_at; the column keeps the table in line with the rest.

Revision ID: d45ceaff38dd
Revises: 38a6792600e3
Create Date: 2026-11-30 02:13:48.186125+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "d45ceaff38dd"
down_revision: str | Sequence[str] | None = "38a6792600e3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "ingest_review_items",
        sa.Column(
            "updated_at",
            postgresql.TIMESTAMP(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("ingest_review_items", "updated_at")
