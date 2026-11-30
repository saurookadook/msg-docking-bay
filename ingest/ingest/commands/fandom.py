"""``ingest fandom seed <dump.7z>``: load a Gundam Wiki dump.

The dump is a local file Fandom publishes; nothing here requests
``gundam.fandom.com`` (ADR 0002).
"""

from pathlib import Path
from typing import TYPE_CHECKING

from rich.console import Console
from rich.table import Table

from constants.catalog import SourceKind
from ingest.commands.command import Command
from ingest.jobs import run_source_job
from ingest.loaders.fandom import LoadReport, load_dump
from ingest.loaders.fandom_pages import scan
from ingest.runs import RunStats, SessionFactory, bound_connection
from ingest.services.fandom_dump import open_dump

if TYPE_CHECKING:
    import argparse

    from sqlalchemy.orm import Session


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the ``seed`` subcommand and its dump path."""
    actions = parser.add_subparsers(dest="action", required=True, metavar="action")
    seed = actions.add_parser(
        "seed",
        help="Load suits, works and parts from a dump.",
        description="Load suits, works and parts from a dump.",
    )
    seed.add_argument("dump", type=Path, help="the dump's .xml.7z file")


def run_fandom(args: argparse.Namespace, sessions: SessionFactory) -> int:
    """Seed the catalog from the dump, then print what the run did.

    The run goes on ``sessions``' connection when it has one, as a
    test's factory does; otherwise it opens its own.

    Raises:
        FandomDumpError: The dump cannot be read.
        SchemaNotAtHeadError: The database is not at the backend's head.
        RunInProgressError: Another Gundam Wiki run is in progress.
    """
    dump_path: Path = args.dump
    with open_dump(dump_path) as dump:
        scanned = scan(dump.pages())
        retrieved_at = dump.retrieved_at
    reports: list[LoadReport] = []

    def job(session: Session, stats: RunStats) -> None:
        reports.append(
            load_dump(session, stats, scanned=scanned, retrieved_at=retrieved_at)
        )

    stats = run_source_job(
        SourceKind.FANDOM_PAGE, job, connection=bound_connection(sessions)
    )
    _print(stats, reports[0])
    return 0


COMMAND = Command(
    add_arguments=add_arguments,
    help="Load the catalog from a Gundam Wiki dump.",
    run=run_fandom,
)


def _print(stats: RunStats, report: LoadReport) -> None:
    counts = Table("Count", "Value", title="Gundam Wiki seed")
    counts.add_row("Pages seen", str(stats.pages_seen))
    counts.add_row("Rows written", str(stats.rows_written))
    counts.add_row("Errors", str(stats.error_count))
    counts.add_row("Kept, gone from the dump", _gone_counts(report))
    watermark = stats.watermark_at.isoformat() if stats.watermark_at else "—"
    counts.add_row("Watermark", watermark)
    reasons = Table("Review reason", "Items", title="Review list")
    for reason, items in sorted(report.review_items.items()):
        reasons.add_row(reason.value, str(items))
    console = Console()
    console.print(counts)
    console.print(reasons)


def _gone_counts(report: LoadReport) -> str:
    return (
        f"{report.gone_suits} suits, {report.gone_works} works, "
        f"{report.gone_organizations} organizations, "
        f"{report.gone_characters} characters"
    )
