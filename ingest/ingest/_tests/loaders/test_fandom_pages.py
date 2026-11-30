from datetime import UTC, datetime

import pytest

from ingest.loaders.fandom_pages import PageRef, scan, title_key
from ingest.services.fandom_dump import DumpPage

EARLY = datetime(2026, 1, 1, tzinfo=UTC)
LATE = datetime(2026, 11, 15, 21, 12, 48, tzinfo=UTC)

SUIT = "{{Infobox/Mobile Weapon\n|type=Suit\n}}"


def page(
    page_id: int,
    title: str,
    text: str = "",
    *,
    namespace: int = 0,
    redirect_to: str | None = None,
    revision_at: datetime = EARLY,
) -> DumpPage:
    return DumpPage(
        namespace=namespace,
        page_id=page_id,
        redirect_to=redirect_to,
        revision_at=revision_at,
        revision_id=page_id * 10,
        text=text,
        title=title,
    )


class TestScan:
    def test_sorts_units_works_and_invalid_pages(self) -> None:
        scanned = scan(
            [
                page(1, "RX-78-2 Gundam", SUIT),
                page(2, "SCV-70 White Base", "{{Infobox/Mobile Weapon|type=Ship}}"),
                page(3, "Mobile Suit Gundam", "{{Infobox/Gundam/Series|media=OVA}}"),
                page(4, "Sunborn", "{{Infobox/Mobile Weapon|era=AD}}"),
                page(5, "Amuro Ray", "{{Infobox/Character}}"),
                page(6, "Beam Saber", "A weapon."),
            ]
        )

        assert [unit.page.title for unit in scanned.units] == ["RX-78-2 Gundam"]
        assert [work.page.title for work in scanned.works] == ["Mobile Suit Gundam"]
        assert [invalid.page.title for invalid in scanned.invalid] == ["Sunborn"]
        assert scanned.invalid[0].missing == ("type",)
        assert len(scanned.articles) == 6

    def test_keeps_every_mobile_weapon_page_id(self) -> None:
        """Out of scope and invalid ones too: a name reaching one is
        a unit's, so the people loaders never take it for a person."""
        scanned = scan(
            [
                page(1, "RX-78-2 Gundam", SUIT),
                page(2, "SCV-70 White Base", "{{Infobox/Mobile Weapon|type=Ship}}"),
                page(4, "Sunborn", "{{Infobox/Mobile Weapon|era=AD}}"),
                page(5, "Amuro Ray", "{{Infobox/Gundam/Character}}"),
            ]
        )

        assert scanned.unit_page_ids == {1, 2, 4}

    def test_counts_every_page(self) -> None:
        scanned = scan(
            [page(1, "Template:Series", namespace=10), page(2, "RX-78-2 Gundam", SUIT)]
        )

        assert scanned.pages_seen == 2

    def test_keeps_the_newest_revision_of_any_page(self) -> None:
        """A template page's revision counts too: the watermark is the
        dump's, not only the loaded pages'."""
        scanned = scan(
            [
                page(1, "Template:Series", namespace=10, revision_at=LATE),
                page(2, "RX-78-2 Gundam", SUIT),
            ]
        )

        assert scanned.newest_revision_at == LATE
        assert list(scanned.articles) == ["RX-78-2 Gundam"]

    def test_keeps_a_units_revision(self) -> None:
        [unit] = scan([page(2586, "RX-78-2 Gundam", SUIT)]).units

        assert (unit.page.page_id, unit.page.revision_id) == (2586, 25860)


class TestResolve:
    @pytest.fixture
    def pages(self) -> list[DumpPage]:
        return [
            page(2586, "RX-78-2 Gundam"),
            page(4123, "RX-78-2", redirect_to="RX-78-2 Gundam"),
            page(4124, "Gundam (RX-78-2)", redirect_to="RX-78-2"),
            page(23082, "Minovsky Reactor", redirect_to="Gundam Wiki:Technology"),
            page(5000, "Core Block", redirect_to="RX-78-2 Gundam#Equipment"),
            page(6000, "Loop", redirect_to="Loop"),
        ]

    @pytest.mark.parametrize(
        "name",
        [
            "RX-78-2 Gundam",
            "RX-78-2_Gundam",
            "rX-78-2 Gundam",
            "RX-78-2",
            "Gundam (RX-78-2)",
        ],
    )
    def test_follows_names_and_redirects_to_the_article(
        self, pages: list[DumpPage], name: str
    ) -> None:
        assert scan(pages).resolve(name) == PageRef(
            page_id=2586, title="RX-78-2 Gundam"
        )

    @pytest.mark.parametrize(
        "name", ["Minovsky Reactor", "Core Block", "Loop", "Zaku", ""]
    )
    def test_finds_no_page_for_a_section_another_namespace_or_nothing(
        self, pages: list[DumpPage], name: str
    ) -> None:
        assert scan(pages).resolve(name) is None

    def test_lists_the_redirects_to_some_pages(self, pages: list[DumpPage]) -> None:
        assert scan(pages).redirects_to([2586]) == {
            "RX-78-2": 2586,
            "Gundam (RX-78-2)": 2586,
        }


class TestTitleKey:
    @pytest.mark.parametrize(
        ("title", "key"),
        [
            ("rX-78-2_Gundam", "RX-78-2 Gundam"),
            (
                "It Moves? Gundam\N{FULLWIDTH COMMA}Follow Your Dreams!",
                "It Moves? Gundam,Follow Your Dreams!",
            ),
            ("", ""),
        ],
    )
    def test_matches_as_mediawiki_does(self, title: str, key: str) -> None:
        assert title_key(title) == key
