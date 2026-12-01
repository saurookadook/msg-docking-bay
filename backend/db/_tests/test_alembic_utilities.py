import sqlalchemy as sa
from alembic import op
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import text
from sqlalchemy.orm import Session

from db.migrations.alembic_utilities import (
    create_pg_enum,
    drop_pg_enum,
    existing_pg_enum,
    replace_pg_enum,
)

VALUES = ["fixed", "handheld"]


def enum_labels(test_db_session: Session, name: str) -> list[str]:
    rows = test_db_session.execute(
        text(
            "SELECT e.enumlabel FROM pg_enum e"
            " JOIN pg_type t ON t.oid = e.enumtypid"
            " WHERE t.typname = :name ORDER BY e.enumsortorder"
        ),
        {"name": name},
    )
    return [label for (label,) in rows]


class TestPgEnumHelpers:
    def test_creates_the_type_with_its_values_in_order(
        self, test_db_session: Session
    ) -> None:
        context = MigrationContext.configure(test_db_session.connection())

        with Operations.context(context):
            enum_type = create_pg_enum("test_mount", VALUES)

        assert enum_labels(test_db_session, "test_mount") == VALUES
        assert enum_type.name == "test_mount"

    def test_drops_the_type(self, test_db_session: Session) -> None:
        context = MigrationContext.configure(test_db_session.connection())

        with Operations.context(context):
            create_pg_enum("test_mount", VALUES)
            drop_pg_enum("test_mount", VALUES)

        assert enum_labels(test_db_session, "test_mount") == []

    def test_shares_an_existing_type_without_creating_it_again(
        self, test_db_session: Session
    ) -> None:
        """A second ``create_table`` must not re-create the type."""
        context = MigrationContext.configure(test_db_session.connection())

        with Operations.context(context):
            create_pg_enum("test_mount", VALUES)
            op.create_table(
                "test_mounts",
                sa.Column("mount", existing_pg_enum("test_mount", VALUES)),
            )
            op.drop_table("test_mounts")

        assert enum_labels(test_db_session, "test_mount") == VALUES

    def test_replaces_a_type_with_fewer_values_keeping_its_rows(
        self, test_db_session: Session
    ) -> None:
        """The old type is renamed ``<name>_old`` before it is dropped,
        so no labels under that name shows it is gone."""
        context = MigrationContext.configure(test_db_session.connection())

        with Operations.context(context):
            create_pg_enum("test_mount", [*VALUES, "remote"])
            op.create_table(
                "test_mounts",
                sa.Column("mount", existing_pg_enum("test_mount", VALUES)),
            )
            op.execute(sa.text("INSERT INTO test_mounts VALUES ('handheld')"))
            replace_pg_enum("test_mount", VALUES, columns=[("test_mounts", "mount")])
            kept = test_db_session.scalars(
                text("SELECT mount::text FROM test_mounts")
            ).all()
            op.drop_table("test_mounts")

        assert enum_labels(test_db_session, "test_mount") == VALUES
        assert enum_labels(test_db_session, "test_mount_old") == []
        assert kept == ["handheld"]

    def test_keeps_a_columns_default_when_replacing_its_type(
        self, test_db_session: Session
    ) -> None:
        """The default is typed with the old enum, which is dropped."""
        context = MigrationContext.configure(test_db_session.connection())

        with Operations.context(context):
            create_pg_enum("test_mount", [*VALUES, "remote"])
            op.create_table(
                "test_mounts",
                sa.Column(
                    "mount",
                    existing_pg_enum("test_mount", VALUES),
                    server_default="fixed",
                ),
                sa.Column("note", sa.Text()),
            )
            replace_pg_enum("test_mount", VALUES, columns=[("test_mounts", "mount")])
            op.execute(sa.text("INSERT INTO test_mounts (note) VALUES ('x')"))
            kept = test_db_session.scalars(
                text("SELECT mount::text FROM test_mounts")
            ).all()
            op.drop_table("test_mounts")

        assert enum_labels(test_db_session, "test_mount_old") == []
        assert kept == ["fixed"]
