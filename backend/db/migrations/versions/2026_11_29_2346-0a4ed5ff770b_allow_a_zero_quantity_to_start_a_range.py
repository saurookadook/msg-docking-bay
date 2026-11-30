"""Allow a zero quantity to start a range.

The Gundam Wiki writes ``0-2 x Vulcan Gun`` for "up to two", so a
listing's ``quantity_min`` may be zero when a ``quantity_max`` above
it follows. A bare zero still counts nothing and is still refused.

Revision ID: 0a4ed5ff770b
Revises: 2345d10dbc0e
Create Date: 2026-11-29 23:46:55.065796+00:00
"""

from collections.abc import Sequence
from typing import Final

from alembic import op

revision: str = "0a4ed5ff770b"
down_revision: str | Sequence[str] | None = "2345d10dbc0e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLES: Final = ("spec_sheet_armaments", "spec_sheet_powerplants")
UNLESS_RANGE: Final = (
    "quantity_min > 0 OR (quantity_min = 0 AND COALESCE(quantity_max, 0) > 0)"
)
"""The new rule, as ``positive_unless_range`` builds it: a low end
above zero, or zero with a high end above it. ``COALESCE`` makes a
zero with no high end fail, since a CHECK lets NULL through."""


def upgrade() -> None:
    """Upgrade schema."""
    # NOTE: autogenerate does not see check constraints, so each one is
    # swapped by hand (ALEM-6).
    for table in TABLES:
        op.drop_constraint(
            op.f(f"ck_{table}_quantity_min_positive"), table, type_="check"
        )
        op.create_check_constraint(
            op.f(f"ck_{table}_quantity_min_positive_unless_range"), table, UNLESS_RANGE
        )


def downgrade() -> None:
    """Downgrade schema.

    Fails while a listing still starts a range at zero: the older check
    refuses those rows, and dropping their counts would lose data.
    """
    # The exact reverse of upgrade() (ALEM-8): last table first.
    for table in reversed(TABLES):
        op.drop_constraint(
            op.f(f"ck_{table}_quantity_min_positive_unless_range"),
            table,
            type_="check",
        )
        op.create_check_constraint(
            op.f(f"ck_{table}_quantity_min_positive"), table, "quantity_min > 0"
        )
