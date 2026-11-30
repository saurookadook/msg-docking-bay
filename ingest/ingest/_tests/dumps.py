"""Build Gundam Wiki dump files for tests, from saved real pages.

``_fixtures/fandom/pages.xml.gz`` holds 39 pages copied from the
Gundam Wiki's ``gundam_pages_current.xml.7z`` of 2026-11-15 (Fandom's
dump; SHA-256 ``89a91167…``), each at the revision that dump holds.
Their text is cut to the leading infobox, so no article prose is kept;
Kunio Okawara's page, which has none, keeps only its ``{{nihongo}}``
name template.
The text is © Gundam Wiki contributors, CC BY-SA 3.0; each page's
history is at ``https://gundam.fandom.com/wiki/<title>?action=history``.
"""

import gzip
import os
import xml.etree.ElementTree as ET
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING, Final

import py7zr

import ingest

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime

PAGES_XML: Final = (
    Path(ingest.__file__).parent / "_fixtures" / "fandom" / "pages.xml.gz"
)

ENTRY_NAME: Final = "gundam_pages_current.xml"
"""What Fandom names the one file inside its dump archive."""


@cache
def saved_pages_xml() -> str:
    """Return the saved pages as one MediaWiki export document.

    Read once per test session: tests take it through the ``saved_xml``
    fixture, and the page-building helpers here call it directly.
    """
    with gzip.open(PAGES_XML, "rt", encoding="utf-8") as stream:
        return stream.read()


@cache
def saved_page_text(title: str) -> str:
    """Return one saved page's wikitext, by its exact title.

    Raises:
        KeyError: No saved page has that title; the fixture's titles
            are listed in its file, ``_fixtures/fandom/pages.xml.gz``.
    """
    namespace = "{http://www.mediawiki.org/xml/export-0.11/}"
    for page in ET.fromstring(saved_pages_xml()).iter(f"{namespace}page"):
        if page.findtext(f"{namespace}title") == title:
            return page.findtext(f"{namespace}revision/{namespace}text") or ""
    raise KeyError(f"No saved page '{title}'")


def pack_dump(folder: Path, xml: str, *, modified_at: datetime) -> Path:
    """Write ``xml`` into a 7z dump in ``folder``, as Fandom ships one.

    ``modified_at`` becomes the archive entry's time, which the reader
    takes as the dump's ``retrieved_at``.
    """
    entry = folder / ENTRY_NAME
    entry.write_text(xml, encoding="utf-8")
    modified_at_s = modified_at.timestamp()
    os.utime(entry, (modified_at_s, modified_at_s))
    archive = folder / "gundam_pages_current.xml.7z"
    with py7zr.SevenZipFile(archive, "w") as dump:
        dump.write(entry, arcname=ENTRY_NAME)
    entry.unlink()
    return archive


def export(*pages: str) -> str:
    """Wrap ``<page>`` elements in a MediaWiki export document."""
    return (
        '<mediawiki xmlns="http://www.mediawiki.org/xml/export-0.11/"'
        ' version="0.11">' + "".join(pages) + "</mediawiki>"
    )


def page_xml(
    *,
    page_id: int,
    title: str,
    revisions: Sequence[tuple[int, str, str]],
    namespace: int = 0,
    redirect_to: str | None = None,
) -> str:
    """Build one ``<page>``; a revision is ``(id, timestamp, text)``."""
    redirect = "" if redirect_to is None else f'<redirect title="{redirect_to}" />'
    body = "".join(
        f"<revision><id>{revision_id}</id><timestamp>{timestamp}</timestamp>"
        f'<text xml:space="preserve">{text}</text></revision>'
        for revision_id, timestamp, text in revisions
    )
    return (
        f"<page><title>{title}</title><ns>{namespace}</ns><id>{page_id}</id>"
        f"{redirect}{body}</page>"
    )
