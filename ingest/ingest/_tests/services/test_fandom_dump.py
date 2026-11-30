from datetime import UTC, datetime
from types import SimpleNamespace
from typing import TYPE_CHECKING

import py7zr
import pytest

from ingest._tests.dumps import ENTRY_NAME, export, pack_dump, page_xml
from ingest.errors import FandomDumpError
from ingest.services.fandom_dump import (
    MAIN_NAMESPACE,
    DumpPage,
    open_dump,
    page_url,
)

if TYPE_CHECKING:
    from pathlib import Path

    from pytest_mock import MockerFixture

MADE_AT = datetime(2026, 11, 15, 23, 31, 33, tzinfo=UTC)


def read_all(path: Path) -> list[DumpPage]:
    with open_dump(path) as dump:
        return list(dump.pages())


class TestOpenDump:
    def test_reads_every_saved_page(self, tmp_path: Path, saved_xml: str) -> None:
        dump_path = pack_dump(tmp_path, saved_xml, modified_at=MADE_AT)

        pages = read_all(dump_path)

        assert len(pages) == 39
        gundam = next(page for page in pages if page.title == "RX-78-2 Gundam")
        assert gundam == DumpPage(
            namespace=MAIN_NAMESPACE,
            page_id=2586,
            redirect_to=None,
            revision_at=datetime(2026, 11, 11, 1, 56, 43, tzinfo=UTC),
            revision_id=707889,
            text=gundam.text,
            title="RX-78-2 Gundam",
        )
        assert gundam.text.startswith("{{Infobox/Mobile Weapon\n|tabs=")

    def test_reads_redirects_and_other_namespaces(
        self, tmp_path: Path, saved_xml: str
    ) -> None:
        dump_path = pack_dump(tmp_path, saved_xml, modified_at=MADE_AT)

        pages = {page.title: page for page in read_all(dump_path)}

        assert pages["RX-78-2"].redirect_to == "RX-78-2 Gundam"
        assert pages["Template:Series/Shortname"].namespace == 10

    def test_takes_the_entry_time_as_retrieved_at(self, tmp_path: Path) -> None:
        dump_path = pack_dump(tmp_path, export(), modified_at=MADE_AT)

        with open_dump(dump_path) as dump:
            assert dump.retrieved_at == MADE_AT

    def test_removes_the_extracted_file_afterwards(self, tmp_path: Path) -> None:
        dump_path = pack_dump(tmp_path, export(), modified_at=MADE_AT)

        with open_dump(dump_path) as dump:
            xml_path = dump.xml_path
            assert xml_path.is_file()

        assert not xml_path.exists()

    def test_keeps_only_the_newest_revision_of_a_full_history_page(
        self, tmp_path: Path
    ) -> None:
        """``pages_full`` dumps hold every revision, oldest first."""
        xml = export(
            page_xml(
                page_id=2586,
                title="RX-78-2 Gundam",
                revisions=[
                    (100, "2010-01-01T00:00:00Z", "old"),
                    (707889, "2026-11-11T01:56:43Z", "new"),
                    (500, "2015-01-01T00:00:00Z", "middle"),
                ],
            )
        )
        dump_path = pack_dump(tmp_path, xml, modified_at=MADE_AT)

        [page] = read_all(dump_path)

        assert (page.revision_id, page.text) == (707889, "new")

    def test_reads_deleted_text_as_empty(self, tmp_path: Path) -> None:
        xml = export(
            page_xml(
                page_id=1, title="Gone", revisions=[(1, "2020-01-01T00:00:00Z", "")]
            )
        )
        dump_path = pack_dump(tmp_path, xml, modified_at=MADE_AT)

        [page] = read_all(dump_path)

        assert page.text == ""

    def test_rejects_a_missing_file(self, tmp_path: Path) -> None:
        with (
            pytest.raises(FandomDumpError, match="No dump file"),
            open_dump(tmp_path / "missing.7z"),
        ):
            pass

    def test_rejects_a_file_that_is_not_7z(self, tmp_path: Path) -> None:
        not_a_dump = tmp_path / "dump.7z"
        not_a_dump.write_bytes(b"<mediawiki/>")

        with (
            pytest.raises(FandomDumpError, match="is not a 7z archive"),
            open_dump(not_a_dump),
        ):
            pass

    def test_rejects_an_archive_of_several_files(self, tmp_path: Path) -> None:
        for name in ("a.xml", "b.xml"):
            (tmp_path / name).write_text("<mediawiki/>", encoding="utf-8")
        archive = tmp_path / "two.7z"
        with py7zr.SevenZipFile(archive, "w") as dump:
            dump.write(tmp_path / "a.xml", arcname="a.xml")
            dump.write(tmp_path / "b.xml", arcname="b.xml")

        with (
            pytest.raises(FandomDumpError, match=r"Expected one file.*found 2"),
            open_dump(archive),
        ):
            pass

    def test_rejects_an_entry_with_no_time(
        self, tmp_path: Path, mocker: MockerFixture
    ) -> None:
        dump_path = pack_dump(tmp_path, export(), modified_at=MADE_AT)
        timeless = SimpleNamespace(
            creationtime=None, filename=ENTRY_NAME, is_directory=False, uncompressed=0
        )
        mocker.patch.object(
            py7zr.SevenZipFile, "list", autospec=True, return_value=[timeless]
        )

        with (
            pytest.raises(FandomDumpError, match="records no time"),
            open_dump(dump_path),
        ):
            pass

    @pytest.mark.parametrize(
        "name", ["../escape.xml", "/etc/escape.xml", "a/../../escape.xml", ""]
    )
    def test_rejects_an_unsafe_entry_name(
        self, tmp_path: Path, mocker: MockerFixture, name: str
    ) -> None:
        dump_path = pack_dump(tmp_path, export(), modified_at=MADE_AT)
        unsafe = SimpleNamespace(
            creationtime=MADE_AT, filename=name, is_directory=False, uncompressed=0
        )
        mocker.patch.object(
            py7zr.SevenZipFile, "list", autospec=True, return_value=[unsafe]
        )
        extract = mocker.patch.object(py7zr.SevenZipFile, "extractall", autospec=True)

        with (
            pytest.raises(FandomDumpError, match="names its file unsafely"),
            open_dump(dump_path),
        ):
            pass
        extract.assert_not_called()

    @pytest.mark.parametrize(
        ("timestamp", "revision_at"),
        [
            ("2026-11-15T21:12:48Z", datetime(2026, 11, 15, 21, 12, 48, tzinfo=UTC)),
            # No offset: MediaWiki's times are UTC.
            ("2026-11-15T21:12:48", datetime(2026, 11, 15, 21, 12, 48, tzinfo=UTC)),
            (
                "2026-11-15T23:12:48+02:00",
                datetime(2026, 11, 15, 21, 12, 48, tzinfo=UTC),
            ),
        ],
    )
    def test_reads_a_revision_time_in_utc(
        self, tmp_path: Path, timestamp: str, revision_at: datetime
    ) -> None:
        xml = export(page_xml(page_id=1, title="X", revisions=[(1, timestamp, "")]))

        (page,) = read_all(pack_dump(tmp_path, xml, modified_at=MADE_AT))

        assert page.revision_at == revision_at
        assert page.revision_at.tzinfo is UTC

    def test_rejects_a_bad_revision_time(self, tmp_path: Path) -> None:
        xml = export(page_xml(page_id=1, title="X", revisions=[(1, "soon", "")]))
        dump_path = pack_dump(tmp_path, xml, modified_at=MADE_AT)

        with pytest.raises(FandomDumpError, match="bad timestamp: 'soon'"):
            read_all(dump_path)

    def test_rejects_a_redirect_with_no_title(self, tmp_path: Path) -> None:
        xml = export(
            page_xml(
                page_id=1,
                title="Nowhere",
                redirect_to="",
                revisions=[(1, "2020-01-01T00:00:00Z", "")],
            )
        )
        dump_path = pack_dump(tmp_path, xml, modified_at=MADE_AT)

        with pytest.raises(FandomDumpError, match="'Nowhere' redirects to no title"):
            read_all(dump_path)

    def test_rejects_malformed_xml(self, tmp_path: Path) -> None:
        dump_path = pack_dump(tmp_path, "<mediawiki><page>", modified_at=MADE_AT)

        with pytest.raises(FandomDumpError, match="malformed"):
            read_all(dump_path)

    @pytest.mark.parametrize("missing", ["title", "ns", "id"])
    def test_rejects_a_page_missing_a_field(self, tmp_path: Path, missing: str) -> None:
        xml = (
            export(
                page_xml(
                    page_id=1, title="X", revisions=[(1, "2020-01-01T00:00:00Z", "")]
                )
            )
            .replace(f"<{missing}>", f"<not{missing}>", 1)
            .replace(f"</{missing}>", f"</not{missing}>", 1)
        )
        dump_path = pack_dump(tmp_path, xml, modified_at=MADE_AT)

        with pytest.raises(FandomDumpError, match=f"has no <{missing}>"):
            read_all(dump_path)

    def test_rejects_a_page_with_no_revision(self, tmp_path: Path) -> None:
        xml = export(page_xml(page_id=1, title="Empty", revisions=[]))
        dump_path = pack_dump(tmp_path, xml, modified_at=MADE_AT)

        with pytest.raises(FandomDumpError, match="'Empty' has no revision"):
            read_all(dump_path)


class TestPageUrl:
    @pytest.mark.parametrize(
        ("title", "url"),
        [
            ("RX-78-2 Gundam", "https://gundam.fandom.com/wiki/RX-78-2_Gundam"),
            (
                "Mobile Suit Gundam: The Origin",
                "https://gundam.fandom.com/wiki/Mobile_Suit_Gundam:_The_Origin",
            ),
            (
                "RX-93 \N{GREEK SMALL LETTER NU} Gundam",
                "https://gundam.fandom.com/wiki/RX-93_%CE%BD_Gundam",
            ),
        ],
    )
    def test_links_the_article(self, title: str, url: str) -> None:
        assert page_url(title) == url
