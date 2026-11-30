"""Named CHECK constraints shared by several tables (RDB-14)."""

from typing import Final

from sqlalchemy import CheckConstraint, Integer, and_, column, func, literal, or_

SLUG_PATTERN: Final[str] = "^[a-z0-9]+(-[a-z0-9]+)*$"
"""Lowercase words joined by single hyphens: ``ms-06f-zaku-ii``."""


def not_empty(column: str) -> CheckConstraint:
    """Reject an empty string in a ``NOT NULL`` text column."""
    return CheckConstraint(f"char_length({column}) > 0", name=f"{column}_not_empty")


def slug_format(column: str = "slug") -> CheckConstraint:
    """Require a URL slug of lowercase words joined by hyphens."""
    return CheckConstraint(f"{column} ~ '{SLUG_PATTERN}'", name=f"{column}_format")


def not_own_parent(column: str) -> CheckConstraint:
    """Stop a self-referencing row from naming itself (RDB-7)."""
    return CheckConstraint(f"{column} <> id", name="not_own_parent")


def positive(column: str) -> CheckConstraint:
    """Require a number above zero; a NULL passes (RDB-14)."""
    return CheckConstraint(f"{column} > 0", name=f"{column}_positive")


def positive_unless_range(*, low: str, high: str) -> CheckConstraint:
    """Require a low end above zero, or zero as the start of a range.

    ``0-2 x Vulcan Gun`` is "up to two": a low end of zero is real
    when a high end above it follows, but a bare zero counts nothing.
    ``COALESCE`` makes a zero with no high end fail: a comparison with
    NULL is NULL, and a CHECK lets NULL through. A NULL low end
    passes, as ``positive`` does.

    Built from Core constructs rather than a formatted string
    (SQLA-24), so SQLAlchemy quotes the column names.
    """
    low_end, high_end = column(low, Integer), column(high, Integer)
    zero = literal(0, Integer, literal_execute=True)
    return CheckConstraint(
        or_(
            low_end > zero,
            and_(low_end == zero, func.coalesce(high_end, zero) > zero),
        ),
        name=f"{low}_positive_unless_range",
    )


def ordered_range(
    low: str, high: str, *, name: str
) -> tuple[CheckConstraint, CheckConstraint]:
    """Keep an optional range in order, and its high end with a low.

    ``name`` is the range as a plural, such as ``"quantities"``. The
    high end alone is rejected: an exact value sets only the low end.
    """
    return (
        CheckConstraint(f"{high} >= {low}", name=f"{name}_in_order"),
        CheckConstraint(
            f"{high} IS NULL OR {low} IS NOT NULL", name=f"{high}_needs_{low}"
        ),
    )
