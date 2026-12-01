"""Parser tests against real saved pages (SOUP-14); see ``dumps``."""

from collections.abc import Callable
from datetime import date

import pytest

from constants.catalog import (
    ArmamentMount,
    EquipmentFit,
    MaterialUse,
    MobileSuitOrganizationRole,
    MobileSuitRelationType,
    UnitType,
    WorkType,
)
from ingest._tests.dumps import saved_page_text
from ingest.errors import InfoboxError
from ingest.parsers.fandom_infobox import (
    Appearance,
    Archetype,
    CharacterInfobox,
    Claim,
    Episodes,
    FactionInfobox,
    Lineage,
    MobileWeaponInfobox,
    Part,
    SeriesInfobox,
    era_name,
    parent_era,
    parse_character,
    parse_date,
    parse_faction,
    parse_mobile_weapon,
    parse_number,
    parse_series,
    split_model_number,
    total_thrust,
)
from ingest.parsers.wikitext import Quantity

NU = "\N{GREEK SMALL LETTER NU}"
ZETA = "\N{GREEK CAPITAL LETTER ZETA}"
TURN_A = "\N{FOR ALL}"


def parsed[T](parse: Callable[..., T | None], title: str) -> T:
    """Parse a saved page's infobox, which must be there."""
    infobox = parse(title=title, text=saved_page_text(title))
    assert infobox is not None
    return infobox


def unit(title: str) -> MobileWeaponInfobox:
    return parsed(parse_mobile_weapon, title)


def character(title: str) -> CharacterInfobox:
    return parsed(parse_character, title)


def faction(title: str) -> FactionInfobox:
    return parsed(parse_faction, title)


def series(title: str) -> SeriesInfobox:
    return parsed(parse_series, title)


class TestRX782Gundam:
    """``https://gundam.fandom.com/wiki/RX-78-2_Gundam``, rev 707889."""

    def test_reads_its_identity(self) -> None:
        gundam = unit("RX-78-2 Gundam")

        assert gundam.model_number == "RX-78-2"
        assert gundam.name == "Gundam"
        assert gundam.name_ja == "ガンダム"
        assert gundam.unit_type is UnitType.SUIT
        assert gundam.era == "Universal Century"
        assert gundam.debut == "Gundam Rising"

    def test_reads_the_base_sheet_in_si_units(self) -> None:
        """The dev seed read the same values from the page by hand."""
        base = unit("RX-78-2 Gundam").sheets[0]

        assert base.configuration is None
        assert base.values == pytest.approx(
            {
                "empty_weight_kg": 43400.0,
                "generator_output_kw": 1380.0,
                "gross_weight_kg": 60000.0,
                "head_height_m": 18.0,
                "max_acceleration_g": 0.93,
                "max_speed_kmh": 165.0,
                "sensor_range_m": 5700.0,
                "total_thrust_kg": 55480.0,
                "turn_time_s": 1.5,
            }
        )
        assert base.raw_infobox["turntime"] == "1.5, 1.1~after magnet coating upgrade"
        assert "image" not in base.raw_infobox
        assert "tabs" not in base.raw_infobox

    def test_names_a_further_value_after_its_note(self) -> None:
        [_, upgraded] = unit("RX-78-2 Gundam").sheets

        assert upgraded.configuration == "after magnet coating upgrade"
        assert upgraded.values == pytest.approx({"turn_time_s": 1.1})
        assert upgraded.raw_infobox == {"turntime": "1.1~after magnet coating upgrade"}

    def test_reads_its_versions_and_lineage(self) -> None:
        gundam = unit("RX-78-2 Gundam")

        assert gundam.tabs[:2] == ("RX-78-2 Gundam", "RX-78-02 Gundam")
        assert "RX-78F00 Gundam" in gundam.tabs
        assert gundam.archetypes == (
            Archetype(lineage=Lineage.DEVELOPED, name="RX-78-1 Prototype Gundam"),
        )

    def test_reads_its_appearances_with_episodes(self) -> None:
        appearances = unit("RX-78-2 Gundam").appearances

        assert (
            Appearance(episodes=Episodes(first=1, last=43), title="Mobile Suit Gundam")
            in appearances
        )
        assert (
            Appearance(
                episodes=Episodes(first=None, last=None), title="Mobile Suit Gundam I"
            )
            in appearances
        )
        assert (
            Appearance(
                episodes=Episodes(first=6, last=None), title="Gundam Build Fighters Try"
            )
            in appearances
        )

    def test_reads_its_parts(self) -> None:
        parts = unit("RX-78-2 Gundam").parts

        assert parts.armaments[0] == (
            ArmamentMount.FIXED,
            Part(name="60mm Vulcan Gun", quantity=Quantity(low=2, high=2)),
        )
        assert (
            ArmamentMount.HANDHELD,
            Part(
                name="Beam Saber",
                note="2 x Beam Javelin",
                quantity=Quantity(low=2, high=2),
            ),
        ) in parts.armaments
        assert (
            ArmamentMount.OPTIONAL_HANDHELD,
            Part(name="Beam Magnum"),
        ) in parts.armaments
        assert (
            EquipmentFit.STANDARD,
            Part(name="Core Block System"),
        ) in parts.equipment
        assert (
            EquipmentFit.STANDARD,
            Part(name="Magnet Coating", note="field upgrade"),
        ) in parts.equipment
        assert parts.materials == (
            (MaterialUse.ARMOR, Part(name="Luna Titanium Alloy")),
        )
        assert parts.powerplants == (Part(name="Minovsky Ultracompact Fusion Reactor"),)


class TestOtherUnits:
    def test_reads_each_archetype_suffix(self) -> None:
        """``~V`` is a variant; no suffix is "developed into"."""
        assert unit("MS-09R Rick Dom").archetypes == (
            Archetype(lineage=Lineage.VARIANT, name="MS-09 Dom"),
            Archetype(
                lineage=Lineage.DEVELOPED, name="MS-06RD-4 Zaku High Mobility Test Type"
            ),
        )

    def test_reads_a_page_label_part_and_rounds_tonnes(self) -> None:
        double_zeta = unit(f"MSZ-010 {ZETA}{ZETA} Gundam")

        assert double_zeta.name == f"{ZETA}{ZETA} Gundam"
        assert double_zeta.sheets[0].values["empty_weight_kg"] == pytest.approx(32700.0)
        assert double_zeta.parts.materials == (
            (
                MaterialUse.ARMOR,
                Part(
                    name="Gundarium \N{GREEK SMALL LETTER GAMMA} Alloy",
                    page="Gundarium Alloy",
                ),
            ),
        )
        assert [sheet.configuration for sheet in double_zeta.sheets] == [
            None,
            "G-Fortress",
        ]

    def test_drops_a_page_label_page_that_repeats_the_name(self) -> None:
        nu = unit(f"RX-93 {NU} Gundam")

        assert nu.name == f"{NU} Gundam"
        assert nu.parts.materials == (
            (MaterialUse.ARMOR, Part(name="Gundarium Alloy")),
        )

    def test_reads_a_japanese_name_after_its_model_numbers(self) -> None:
        turn_a = unit(f"System-{TURN_A}99 {TURN_A} Gundam")

        assert (turn_a.model_number, turn_a.name) == (
            f"System-{TURN_A}99",
            f"{TURN_A} Gundam",
        )
        assert turn_a.name_ja == f"{TURN_A}ガンダム"

    @pytest.mark.parametrize(
        ("title", "name_ja"),
        [("MS-09 Dom", "ドム"), ("MS-09R Rick Dom", "リック・ドム")],
    )
    def test_drops_a_model_number_written_flush_against_the_name(
        self, title: str, name_ja: str
    ) -> None:
        assert unit(title).name_ja == name_ja

    def test_keeps_a_letter_that_is_part_of_the_name(self) -> None:
        infobox = parse_mobile_weapon(
            title="GF13-017NJ Shining Gundam",
            text="{{Infobox/Mobile Weapon|type=Suit|kanji=GF13-017NJ Gガンダム}}",
        )

        assert infobox is not None
        assert infobox.name_ja == "Gガンダム"

    def test_keeps_a_full_width_comma_in_a_name(self) -> None:
        """The wiki writes it full width so the entry is not split."""
        statue = unit("RX-78F00 Gundam")

        assert statue.debut == "It Moves? Gundam\N{FULLWIDTH COMMA} Follow Your Dreams!"
        assert statue.era is None

    def test_leaves_a_ship_out_of_scope(self) -> None:
        assert unit("SCV-70 White Base").unit_type is None

    def test_skips_entries_that_are_only_a_note_or_tag(self) -> None:
        infobox = parse_mobile_weapon(
            title="X",
            text="{{Infobox/Mobile Weapon|type=Suit|archetype=~V, MS-09 Dom~V"
            "|series=[MSG], Mobile Suit Gundam~24~43}}",
        )

        assert infobox is not None
        assert infobox.archetypes == (
            Archetype(lineage=Lineage.VARIANT, name="MS-09 Dom"),
        )
        assert infobox.appearances == (
            Appearance(
                episodes=Episodes(first=24, last=43), title="Mobile Suit Gundam"
            ),
        )

    def test_reads_no_episode_from_a_superscript(self) -> None:
        infobox = parse_mobile_weapon(
            title="X",
            text="{{Infobox/Mobile Weapon|type=Suit|series=Mobile Suit Gundam~\u00b2~3}}",
        )

        assert infobox is not None
        # The "\u00b2" is no episode, and a last episode with no first
        # is dropped, as the appearances table requires.
        assert infobox.appearances == (
            Appearance(episodes=Episodes(), title="Mobile Suit Gundam"),
        )

    def test_has_no_infobox_on_a_part_page(self) -> None:
        assert (
            parse_mobile_weapon(title="Beam Saber", text=saved_page_text("Beam Saber"))
            is None
        )

    def test_rejects_an_infobox_without_a_type(self) -> None:
        with pytest.raises(InfoboxError, match="'Sunborn' has no type") as exc_info:
            parse_mobile_weapon(
                title="Sunborn", text="{{Infobox/Mobile Weapon\n|era=AD\n}}"
            )

        assert exc_info.value.missing == ("type",)
        assert exc_info.value.title == "Sunborn"


class TestSeries:
    def test_reads_a_tv_series(self) -> None:
        assert series("Mobile Suit Gundam") == SeriesInfobox(
            end_date=date(1980, 1, 26),
            era="Universal Century",
            short_name="MSG",
            start_date=date(1979, 4, 7),
            title="Mobile Suit Gundam",
            title_ja="機動戦士ガンダム",
            work_type=WorkType.TV_SERIES,
        )

    @pytest.mark.parametrize(
        ("title", "work_type"),
        [
            ("Mobile Suit Gundam I", WorkType.FILM),
            ("Mobile Suit Gundam: The Origin", WorkType.OVA),
        ],
    )
    def test_maps_the_media(self, title: str, work_type: WorkType) -> None:
        assert series(title).work_type is work_type

    def test_falls_back_to_the_title_and_other(self) -> None:
        assert parse_series(
            title="Untitled", text="{{Infobox/Gundam/Series\n|media=Stage Play\n}}"
        ) == (
            SeriesInfobox(
                end_date=None,
                era=None,
                short_name=None,
                start_date=None,
                title="Untitled",
                title_ja=None,
                work_type=WorkType.OTHER,
            )
        )

    def test_drops_an_end_date_before_the_start(self) -> None:
        infobox = parse_series(
            title="Dr. Acguy",
            text="{{Infobox/Gundam/Series\n|japanese start=2019-06-26"
            "\n|japanese end=2019-03-26\n}}",
        )

        assert infobox is not None
        assert (infobox.start_date, infobox.end_date) == (date(2019, 6, 26), None)

    def test_has_no_infobox_on_a_unit_page(self) -> None:
        assert (
            parse_series(title="RX-78-2 Gundam", text=saved_page_text("RX-78-2 Gundam"))
            is None
        )


class TestLinkFields:
    def test_reads_pilots_with_their_tags(self) -> None:
        pilots = unit("RX-78-2 Gundam").pilots

        assert pilots[:4] == (
            Claim(name="Amuro Ray", tags=("MSG",)),
            Claim(name="Sayla Mass", tags=("MSG",)),
            Claim(name="Ryu Jose", tags=("MSG II SoS",)),
            Claim(name="Shiro Kyoda"),
        )

    def test_reads_organizations_in_their_roles(self) -> None:
        organizations = unit("RX-78-2 Gundam").organizations

        assert organizations[:3] == (
            (MobileSuitOrganizationRole.MANUFACTURER, Claim(name="Earth Federation")),
            (MobileSuitOrganizationRole.MANUFACTURER, Claim(name="Project V")),
            (
                MobileSuitOrganizationRole.OPERATOR,
                Claim(name="Earth Federation Space Force", tags=("MSG",)),
            ),
        )

    def test_reads_a_page_label_organization_by_its_page(self) -> None:
        assert unit("MS-06F Zaku II").organizations[0] == (
            MobileSuitOrganizationRole.MANUFACTURER,
            Claim(name="Zeonic"),
        )

    def test_reads_designers_without_their_tags(self) -> None:
        infobox = parse_mobile_weapon(
            title="RX-78 Gundam",
            text="{{Infobox/Mobile Weapon\n|type=Suit\n"
            "|mechdesigner=Kunio Okawara [MSG], Hajime Katoki [IGLOO],"
            " Kunio Okawara\n}}",
        )

        assert infobox is not None
        assert infobox.designers == ("Kunio Okawara", "Hajime Katoki")

    def test_merges_a_page_named_twice(self) -> None:
        infobox = parse_mobile_weapon(
            title="RX-78 Gundam",
            text="{{Infobox/Mobile Weapon\n|type=Suit\n"
            "|pilot=Amuro Ray [MSG], Amuro Ray, Amuro Ray [MSG II SoS], [MSG]\n"
            "|developer=Anaheim Electronics\n}}",
        )

        assert infobox is not None
        assert infobox.pilots == (Claim(name="Amuro Ray", tags=("MSG", "MSG II SoS")),)
        assert infobox.organizations == (
            (MobileSuitOrganizationRole.DEVELOPER, Claim(name="Anaheim Electronics")),
        )

    def test_reads_a_character_named_as_a_manufacturer(self) -> None:
        """The loader, not the parser, decides it is the wrong kind."""
        infobox = unit("GAT-X105B/FP Build Strike Gundam Full Package")

        assert infobox.organizations == (
            (MobileSuitOrganizationRole.MANUFACTURER, Claim(name="Sei Iori")),
        )
        assert infobox.pilots == (Claim(name="Sei Iori"), Claim(name="Reiji"))


class TestCharacters:
    def test_reads_a_character(self) -> None:
        amuro = character("Amuro Ray")

        assert (amuro.name, amuro.name_ja) == ("Amuro Ray", "アムロ・レイ")
        assert amuro.appearances[0] == Appearance(
            episodes=Episodes(first=1, last=43), title="Mobile Suit Gundam"
        )

    def test_names_a_version_page_after_its_english_name(self) -> None:
        assert character("Amuro Ray (Origin)").name == "Amuro Ray"

    def test_falls_back_to_the_whole_title(self) -> None:
        assert parse_character(
            title="Char Aznable (GQ)", text="{{Infobox/Gundam/Character\n}}"
        ) == CharacterInfobox(appearances=(), name="Char Aznable (GQ)", name_ja=None)

    def test_reads_an_unnamed_character(self) -> None:
        """The saved series title spells its apostrophe as an acute
        accent (U+00B4), so the expected title keeps it."""
        silver_fox = character("Silver Fox")

        assert silver_fox.name == "Silver Fox"
        assert [appearance.title for appearance in silver_fox.appearances] == [
            (
                "Mobile Suit Zeta Gundam: Day After Tomorrow - From Kai Shiden"
                "\N{ACUTE ACCENT}s Report"
            )
        ]

    def test_has_no_character_infobox_on_a_faction_page(self) -> None:
        assert parse_character(title="Zeonic", text=saved_page_text("Zeonic")) is None


class TestFactions:
    def test_reads_a_faction_with_its_parent(self) -> None:
        forces = faction("Earth Federation Forces")

        assert (forces.name, forces.parent) == (
            "Earth Federation Forces",
            "Earth Federation",
        )
        assert forces.appearances[0].title == "Mobile Suit Gundam"

    def test_reads_a_faction_with_no_parent(self) -> None:
        """Zeonic's only ``series`` is the manga *Developers: Mobile
        Suit Gundam Before One Year War*, title colon and all."""
        assert faction("Zeonic") == FactionInfobox(
            appearances=(
                Appearance(
                    episodes=Episodes(),
                    title="Developers: Mobile Suit Gundam Before One Year War",
                ),
            ),
            name="Zeonic",
            parent=None,
        )

    def test_falls_back_to_the_title(self) -> None:
        assert parse_faction(
            title="Titans", text="{{Infobox/Gundam/Faction\n|era=Universal Century\n}}"
        ) == FactionInfobox(appearances=(), name="Titans", parent=None)

    def test_has_no_faction_infobox_on_a_character_page(self) -> None:
        assert (
            parse_faction(title="Amuro Ray", text=saved_page_text("Amuro Ray")) is None
        )


class TestParseNumber:
    @pytest.mark.parametrize(
        ("value", "number"),
        [
            ("18.0", 18.0),
            ("3,200", 3200.0),
            ("12", 12.0),
            ("0", None),
            ("Unknown", None),
            ("4.03-4.84", None),
            ("", None),
            ("18 m", None),
        ],
    )
    def test_parse_number(self, value: str, number: float | None) -> None:
        assert parse_number(value) == number


class TestTotalThrust:
    @pytest.mark.parametrize(
        ("value", "total"),
        [
            ("2 × 24000, 4 × 1870", 55480.0),  # noqa: RUF001 - the wiki's sign
            ("603200", 603200.0),
            ("933500, 2 x 468000, 4 x 87000", 2217500.0),
            ("2 x 14000, 2 x 13000, Total=54000", 54000.0),
            ("2 x 33400, 2 x 22200, 111200~total thrust", 111200.0),
            # The page's total is not read when it disagrees, either.
            ("2 x 1000, Total=9999", 2000.0),
            ("Total=54000", 54000.0),
            ("580000~Total", 580000.0),
            ("142600~Unmeasurable in Destroy Mode", 142600.0),
            ("4 x 25000-30000", None),
            ("2-3 x 1000", None),
            ("", None),
        ],
    )
    def test_total_thrust(self, value: str, total: float | None) -> None:
        assert total_thrust(value) == total


class TestSheetValues:
    def test_reads_a_speed_in_knots(self) -> None:
        infobox = parse_mobile_weapon(
            title="Boat", text="{{Infobox/Mobile Weapon|type=Suit|maxspeed=45~knots}}"
        )

        assert infobox is not None
        # 45 knots at 1.852 km/h a knot.
        assert infobox.sheets[0].values == pytest.approx({"max_speed_kmh": 83.34})

    def test_skips_unparseable_and_noteless_further_values(self) -> None:
        infobox = parse_mobile_weapon(
            title="X",
            text="{{Infobox/Mobile Weapon|type=Suit|weight=Unknown, 50.0, 60.0~Armed}}",
        )

        assert infobox is not None
        assert [sheet.configuration for sheet in infobox.sheets] == [None, "Armed"]
        assert infobox.sheets[0].values == {}
        assert infobox.sheets[1].values == pytest.approx({"gross_weight_kg": 60000.0})


class TestParseDate:
    @pytest.mark.parametrize(
        ("value", "parsed"),
        [("1979-04-07", date(1979, 4, 7)), ("1979", None), ("TBA", None), ("", None)],
    )
    def test_parse_date(self, value: str, parsed: date | None) -> None:
        assert parse_date(value) == parsed


class TestEras:
    @pytest.mark.parametrize(
        ("value", "era"),
        [
            ("Universal Century", "Universal Century"),
            (" Ad  Stella ", "Ad Stella"),
            ("Universal_Century_(Thunderbolt)", "Universal Century (Thunderbolt)"),
            ("Not Applicable/Specified", None),
            ("unknown", None),
            ("", None),
        ],
    )
    def test_era_name(self, value: str, era: str | None) -> None:
        assert era_name(value) == era

    @pytest.mark.parametrize(
        ("era", "parent"),
        [
            ("Universal Century (GQ)", "Universal Century"),
            ("Universal Century (Thunderbolt)", "Universal Century"),
            ("Universal Century", None),
            ("Cosmic Era", None),
            ("Anno Domini (00)", None),
        ],
    )
    def test_parent_era(self, era: str, parent: str | None) -> None:
        assert parent_era(era) == parent


class TestSplitModelNumber:
    @pytest.mark.parametrize(
        ("title", "split"),
        [
            ("MS-06F Zaku II", ("MS-06F", "Zaku II")),
            ("Gunboy-Wilbur", (None, "Gunboy-Wilbur")),
            (
                "Gundam G40 (Industrial Design Ver.)",
                (None, "Gundam G40 (Industrial Design Ver.)"),
            ),
            ("RX-78-2", (None, "RX-78-2")),
        ],
    )
    def test_split_model_number(
        self, title: str, split: tuple[str | None, str]
    ) -> None:
        assert split_model_number(title) == split


class TestLineage:
    @pytest.mark.parametrize(
        ("lineage", "relation"),
        [
            (Lineage.VARIANT, MobileSuitRelationType.VARIANT_OF),
            (Lineage.DEVELOPED, MobileSuitRelationType.DEVELOPED_FROM),
            (Lineage.COMPONENT, None),
        ],
    )
    def test_lineage_relation_type(
        self, lineage: Lineage, relation: MobileSuitRelationType | None
    ) -> None:
        assert lineage.relation_type is relation
