"""Read pages from a Gundam Wiki XML dump on local disk (SOUP-1).

The Fandom Terms of Use forbid automated access without written
permission, so this module never makes a request: it reads a dump that
a person downloaded (ADR 0002, ``ingestion-spike.md``). A dump is one
7z archive holding one MediaWiki export file.
"""

import logging
import tempfile
import xml.etree.ElementTree as ET
from collections.abc import Generator, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Final
from urllib.parse import quote

import py7zr
from py7zr.exceptions import Bad7zFile

from ingest.errors import IngestError

logger = logging.getLogger(__name__)

HOST: Final = "gundam.fandom.com"

MAIN_NAMESPACE: Final = 0
"""Articles; templates (10) and categories (14) are other namespaces."""

_EXPORT_NS: Final = "{http://www.mediawiki.org/xml/export-0.11/}"
"""The export schema both the 2022 and the 2026 dumps use."""


class FandomDumpError(IngestError):
    """Raised when a dump file cannot be opened or read."""


@dataclass(frozen=True)
class DumpPage:
    """One page as the dump holds it, at its newest revision."""

    namespace: int
    page_id: int
    redirect_to: str | None
    """The target title of a redirect page; ``None`` for an article."""
    revision_at: datetime
    revision_id: int
    text: str
    title: str


@dataclass(frozen=True)
class Dump:
    """An extracted dump: when it was made, and its pages."""

    retrieved_at: datetime
    """The archive entry's modification time: when Fandom made the
    copy, which every source row from it records (``retrieved_at``).
    """
    xml_path: Path

    def pages(self) -> Iterator[DumpPage]:
        """Stream every page, one at a time, in dump order.

        Raises:
            FandomDumpError: The XML is malformed or not an export.
        """
        try:
            yield from _iter_pages(self.xml_path)
        except ET.ParseError as exc:
            raise FandomDumpError(f"The dump XML is malformed: {exc}") from exc


@contextmanager
def open_dump(path: Path) -> Generator[Dump]:
    """Extract a dump to a temporary folder, and remove it afterwards.

    Extracting first rather than streaming out of the archive keeps
    memory flat: the 2026 dump is 22 MB packed and 169 MB unpacked.

    Raises:
        FandomDumpError: The file is missing, not a 7z archive, does
            not hold exactly one file, or records no time for it.
    """
    if not path.is_file():
        raise FandomDumpError(f"No dump file at '{path}'")
    with tempfile.TemporaryDirectory(prefix="fandom-dump-") as folder:
        try:
            with py7zr.SevenZipFile(path) as archive:
                entries = [entry for entry in archive.list() if not entry.is_directory]
                if len(entries) != 1:
                    raise FandomDumpError(
                        f"Expected one file in '{path.name}', found {len(entries)}"
                    )
                archive.extractall(path=folder)
        except Bad7zFile as exc:
            raise FandomDumpError(f"'{path.name}' is not a 7z archive") from exc
        entry = entries[0]
        # py7zr names the entry's last-write time ``creationtime``.
        if entry.creationtime is None:
            raise FandomDumpError(
                f"'{path.name}' records no time for its file, so the dump's"
                " date is unknown"
            )
        logger.info(
            "Extracted '%s' from '%s' (%s bytes)",
            entry.filename,
            path.name,
            entry.uncompressed,
        )
        yield Dump(
            retrieved_at=entry.creationtime.astimezone(UTC),
            xml_path=Path(folder) / entry.filename,
        )


def page_url(title: str) -> str:
    """Return an article's canonical URL, as MediaWiki links it."""
    return f"https://{HOST}/wiki/" + quote(title.replace(" ", "_"), safe=":/,!()'")


def _iter_pages(xml_path: Path) -> Iterator[DumpPage]:
    with xml_path.open("rb") as stream:
        for _, element in ET.iterparse(stream, events=("end",)):
            if element.tag != f"{_EXPORT_NS}page":
                continue
            yield _read_page(element)
            # Each page is done with; dropping it keeps memory flat.
            element.clear()


def _read_page(page: ET.Element) -> DumpPage:
    """Read one ``<page>``, keeping only its newest ``<revision>``.

    A ``pages_full`` dump holds every revision; a ``pages_current``
    one holds one. Taking the newest by timestamp reads both.
    """
    revisions = page.findall(f"{_EXPORT_NS}revision")
    if not revisions:
        raise FandomDumpError(f"Page '{_text(page, 'title')}' has no revision")
    newest = max(revisions, key=lambda revision: _text(revision, "timestamp"))
    redirect = page.find(f"{_EXPORT_NS}redirect")
    return DumpPage(
        namespace=int(_text(page, "ns")),
        page_id=int(_text(page, "id")),
        redirect_to=None if redirect is None else redirect.get("title"),
        revision_at=datetime.fromisoformat(_text(newest, "timestamp")),
        revision_id=int(_text(newest, "id")),
        # A revision whose text was deleted has an empty <text/>.
        text=newest.findtext(f"{_EXPORT_NS}text") or "",
        title=_text(page, "title"),
    )


def _text(element: ET.Element, child: str) -> str:
    value = element.findtext(f"{_EXPORT_NS}{child}")
    if value is None:
        raise FandomDumpError(
            f"A <{element.tag.removeprefix(_EXPORT_NS)}> has no <{child}>"
        )
    return value
