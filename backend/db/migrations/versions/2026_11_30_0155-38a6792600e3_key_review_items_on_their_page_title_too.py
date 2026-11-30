"""Key review items on their page title too.

A site-wide item can be about a part rather than a page, named in
``page_title``. Two parts that fail with the same error would share
every other key column, so the second was dropped as a repeat. A page's
own items have one title throughout, so adding it changes nothing
for them.

Revision ID: 38a6792600e3
Revises: 0a4ed5ff770b
Create Date: 2026-11-30 01:55:13.313578+00:00
"""

from collections.abc import Sequence
from typing import Final

from alembic import op

revision: str = "38a6792600e3"
down_revision: str | Sequence[str] | None = "0a4ed5ff770b"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE: Final = "ingest_review_items"
KEY: Final = "ingest_review_items_item_key"


def upgrade() -> None:
    """Upgrade schema."""
    # NOTE: autogenerate does not compare a unique constraint's
    # NULLS NOT DISTINCT or its columns here, so the swap is by hand.
    op.drop_constraint(op.f(KEY), TABLE, type_="unique")
    op.create_unique_constraint(
        op.f(KEY),
        TABLE,
        ["source_kind", "fandom_page_id", "page_title", "field", "value", "reason"],
        postgresql_nulls_not_distinct=True,
    )


def downgrade() -> None:
    """Downgrade schema.

    Fails while two site-wide items differ only in their page title:
    the narrower key refuses one of them.
    """
    op.drop_constraint(op.f(KEY), TABLE, type_="unique")
    op.create_unique_constraint(
        op.f(KEY),
        TABLE,
        ["source_kind", "fandom_page_id", "field", "value", "reason"],
        postgresql_nulls_not_distinct=True,
    )
