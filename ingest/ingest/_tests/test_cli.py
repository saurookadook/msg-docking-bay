from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest
from sqlalchemy import func, select

from _factories.ingest_run.db import IngestRunDBFactory
from constants.catalog import IngestRunStatus, SourceKind
from db.db_session_manager import DBSessionManager
from ingest._tests.dumps import pack_dump
from ingest.cli import main
from ingest.runs import SessionFactory, bound_connection
from ingest.schema import MIGRATE_HINT, expected_heads
from models.ingest_run.db import IngestRunDB
from models.mobile_suit.db import MobileSuitDB

if TYPE_CHECKING:
    from pathlib import Path

    from sqlalchemy.orm import Session

WATERMARK = datetime(2025, 9, 1, 12, 0, tzinfo=UTC)
DUMP_MADE_AT = datetime(2026, 11, 15, 23, 31, 33, tzinfo=UTC)
NEWEST_SAVED_REVISION = datetime(2026, 11, 11, 9, 38, 35, tzinfo=UTC)


@pytest.fixture(autouse=True)
def wide_console(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep rich from truncating table cells in captured output."""
    monkeypatch.setenv("COLUMNS", "200")


class TestStatus:
    def test_lists_every_source_kind_before_any_run(
        self, run_sessions: SessionFactory, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert main(["status"], session_factory=run_sessions) == 0

        out = capsys.readouterr().out
        assert f"Schema at head: {expected_heads()[0]}" in out
        for kind in SourceKind:
            assert kind.value in out
        assert out.count("never") == len(SourceKind)

    def test_shows_the_latest_run_and_the_last_succeeded_watermark(
        self,
        test_db_session: Session,
        mock_utcnow: datetime,
        run_sessions: SessionFactory,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        IngestRunDBFactory(
            finished_at=mock_utcnow,
            status=IngestRunStatus.SUCCEEDED,
            watermark_at=WATERMARK,
        )
        IngestRunDBFactory(
            error_summary="ValueError",
            finished_at=mock_utcnow,
            status=IngestRunStatus.FAILED,
        )
        test_db_session.commit()

        assert main(["status"], session_factory=run_sessions) == 0

        [fandom_row] = [
            line
            for line in capsys.readouterr().out.splitlines()
            if SourceKind.FANDOM_PAGE.value in line
        ]
        assert "failed (ValueError)" in fandom_row
        assert WATERMARK.isoformat(timespec="seconds") in fandom_row

    def test_folds_rather_than_truncates_on_an_80_column_console(
        self,
        test_db_session: Session,
        mock_utcnow: datetime,
        run_sessions: SessionFactory,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """A pipe or a container without a TTY gets 80 columns."""
        monkeypatch.setenv("COLUMNS", "80")
        IngestRunDBFactory(
            error_summary="23514 ck_ingest_runs_pages_seen_not_negative",
            finished_at=mock_utcnow,
            status=IngestRunStatus.FAILED,
            watermark_at=WATERMARK,
        )
        test_db_session.commit()

        assert main(["status"], session_factory=run_sessions) == 0

        out = capsys.readouterr().out
        assert "…" not in out
        assert max(len(line) for line in out.splitlines()) <= 80
        for kind in SourceKind:
            assert kind.value in out

    def test_exits_1_with_the_fix_when_the_schema_is_not_at_head(
        self,
        run_sessions: SessionFactory,
        monkeypatch: pytest.MonkeyPatch,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        monkeypatch.setattr("ingest.schema.expected_heads", lambda: ["3333aaaa3333"])

        assert main(["status"], session_factory=run_sessions) == 1

        assert MIGRATE_HINT in caplog.text
        assert "Traceback" not in caplog.text


class TestFandomSeed:
    @pytest.fixture
    def seeded(
        self, tmp_path: Path, run_sessions: SessionFactory, saved_xml: str
    ) -> int:
        """Seed from the 39 saved pages; return the exit status."""
        dump = pack_dump(tmp_path, saved_xml, modified_at=DUMP_MADE_AT)
        return main(["fandom", "seed", str(dump)], session_factory=run_sessions)

    def test_records_the_run(self, test_db_session: Session, seeded: int) -> None:
        """Every saved page is seen, and none fails."""
        run = test_db_session.scalars(select(IngestRunDB)).one()
        assert seeded == 0
        assert (run.status, run.pages_seen, run.error_count) == (
            IngestRunStatus.SUCCEEDED,
            39,
            0,
        )
        assert run.watermark_at == NEWEST_SAVED_REVISION

    def test_seeds_the_catalog(self, test_db_session: Session, seeded: int) -> None:
        """12 of the 39 saved pages are units of a type in scope.

        The rest are a fighter and a ship, four works, four parts, three
        redirects, a template, seven characters, five organizations and
        a designer.
        """
        assert (
            test_db_session.scalar(select(func.count()).select_from(MobileSuitDB)) == 12
        )

    def test_prints_its_counts(
        self, capsys: pytest.CaptureFixture[str], seeded: int
    ) -> None:
        """``capsys`` comes first, so it captures the seed's output."""
        out = capsys.readouterr().out
        assert "Pages seen" in out
        assert "unresolved_name" in out
        assert "0 suits, 0 works, 0 organizations, 0 characters" in out

    def test_exits_1_for_a_missing_dump(
        self,
        tmp_path: Path,
        run_sessions: SessionFactory,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        missing = tmp_path / "gone.xml.7z"

        assert main(["fandom", "seed", str(missing)], session_factory=run_sessions) == 1

        assert f"No dump file at '{missing}'" in caplog.text
        assert "Traceback" not in caplog.text

    def test_exits_2_without_an_action(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        with pytest.raises(SystemExit) as exc_info:
            main(["fandom"])

        assert exc_info.value.code == 2
        assert "required: action" in capsys.readouterr().err

    def test_runs_on_its_own_connection_in_production(self) -> None:
        """Production's session factory is bound to the engine."""
        factory = DBSessionManager().scoped_session.session_factory

        assert bound_connection(factory) is None


class TestUsage:
    def test_exits_2_without_a_command(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        with pytest.raises(SystemExit) as exc_info:
            main([])

        assert exc_info.value.code == 2
        assert "required: command" in capsys.readouterr().err

    def test_lists_the_registered_commands_in_help(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        with pytest.raises(SystemExit) as exc_info:
            main(["--help"])

        assert exc_info.value.code == 0
        out = capsys.readouterr().out
        assert "status" in out
        assert "fandom" in out
