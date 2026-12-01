"""Fixtures that load a dump through the Gundam Wiki loader."""

import itertools
from typing import TYPE_CHECKING

import pytest

from ingest._tests.dumps import pack_dump, saved_pages_xml
from ingest._tests.loaders.support import MADE_AT, Load
from ingest.loaders.fandom import LoadReport, load_dump
from ingest.loaders.fandom_pages import scan
from ingest.runs import RunStats
from ingest.services.fandom_dump import open_dump

if TYPE_CHECKING:
    from pathlib import Path

    from ingest.runs import SessionFactory


@pytest.fixture
def load(tmp_path: Path, run_sessions: SessionFactory) -> Load:
    """Return a loader of export XML, packed and read as a real dump."""
    folders = itertools.count()

    def run(xml: str) -> tuple[RunStats, LoadReport]:
        folder = tmp_path / str(next(folders))
        folder.mkdir()
        with open_dump(pack_dump(folder, xml, modified_at=MADE_AT)) as dump:
            scanned = scan(dump.pages())
            retrieved_at = dump.retrieved_at
        stats = RunStats()
        with run_sessions() as session:
            report = load_dump(
                session, stats, scanned=scanned, retrieved_at=retrieved_at
            )
        return stats, report

    return run


@pytest.fixture
def loaded(load: Load) -> tuple[RunStats, LoadReport]:
    return load(saved_pages_xml())
