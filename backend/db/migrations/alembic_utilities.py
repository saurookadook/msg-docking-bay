"""Helpers that wrap ``op`` calls for migrations (ALEM-9, ALEM-11).

Migrations import these, never application code, so the helpers take
literal values and build their own types.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


def create_pg_enum(name: str, values: Sequence[str]) -> sa.Enum:
    """Create a PostgreSQL enum type and return it for column use.

    The returned type has ``create_type=False``, so a ``create_table``
    that uses it does not try to create the type a second time.
    """
    enum_type: sa.Enum = postgresql.ENUM(*values, name=name, create_type=False)
    enum_type.create(op.get_bind(), checkfirst=False)
    return enum_type


def drop_pg_enum(name: str, values: Sequence[str]) -> None:
    """Drop a PostgreSQL enum type, after the tables that use it."""
    enum_type: sa.Enum = postgresql.ENUM(*values, name=name, create_type=False)
    enum_type.drop(op.get_bind(), checkfirst=False)


def existing_pg_enum(name: str, values: Sequence[str]) -> sa.Enum:
    """Return an enum type an earlier migration created, for column use.

    For a second table that shares a type: the migration neither
    creates nor drops it, since the type's owning migration does both.
    """
    enum_type: sa.Enum = postgresql.ENUM(*values, name=name, create_type=False)
    return enum_type


def add_pg_enum_values(name: str, values: Sequence[str]) -> None:
    """Add values to an existing enum type, each committed (ALEM-11).

    PostgreSQL cannot use a new value until the transaction that added
    it commits, so each ``ADD VALUE`` runs in an autocommit block.
    ``IF NOT EXISTS`` makes a rerun safe.
    """
    with op.get_context().autocommit_block():
        for value in values:
            op.execute(
                sa.text(
                    f"ALTER TYPE {_identifier(name)} "
                    f"ADD VALUE IF NOT EXISTS {_literal(value)}"
                )
            )


def replace_pg_enum(
    name: str, values: Sequence[str], *, columns: Sequence[tuple[str, str]]
) -> None:
    """Rebuild an enum type with only ``values`` (ALEM-11).

    PostgreSQL cannot drop an enum value, so the type is renamed, made
    again, and each ``(table, column)`` cast to it through text. A
    column's default is typed with the old enum, so it is dropped first
    and set again once the column has the new type. Every row, and
    every default, must already hold one of ``values``; the cast fails
    otherwise.
    """
    defaults = {column: _column_default(*column) for column in columns}
    old_name = f"{name}_old"
    op.execute(
        sa.text(f"ALTER TYPE {_identifier(name)} RENAME TO {_identifier(old_name)}")
    )
    create_pg_enum(name, values)
    for table, column in columns:
        alter_column = (
            f"ALTER TABLE {_identifier(table)} ALTER COLUMN {_identifier(column)}"
        )
        default = defaults[table, column]
        if default is not None:
            op.execute(sa.text(f"{alter_column} DROP DEFAULT"))
        op.execute(
            sa.text(
                f"{alter_column} TYPE {_identifier(name)} "
                f"USING {_identifier(column)}::text::{_identifier(name)}"
            )
        )
        if default is not None:
            # NOTE: read before the rename, the default names the type
            # by its own name, which is now the new type's.
            op.execute(sa.text(f"{alter_column} SET DEFAULT {default}"))
    op.execute(sa.text(f"DROP TYPE {_identifier(old_name)}"))


def _column_default(table: str, column: str) -> str | None:
    """Return a column's default expression; ``None`` for none."""
    default: str | None = (
        op.get_bind()
        .execute(
            sa.text(
                "SELECT pg_get_expr(d.adbin, d.adrelid) FROM pg_attrdef d"
                " JOIN pg_attribute a"
                " ON a.attrelid = d.adrelid AND a.attnum = d.adnum"
                " WHERE d.adrelid = to_regclass(:table) AND a.attname = :column"
            ),
            {"table": table, "column": column},
        )
        .scalar_one_or_none()
    )
    return default


def _identifier(name: str) -> str:
    """Quote a type, table or column name for DDL.

    NOTE: DDL takes no bound parameters, so the one exception to
    SQLA-24: names are quoted by the dialect, and come from the
    migration's own literals, never from input.
    """
    return op.get_bind().dialect.identifier_preparer.quote(name)


def _literal(value: str) -> str:
    """Quote an enum label: DDL takes no bound parameters."""
    return "'" + value.replace("'", "''") + "'"
