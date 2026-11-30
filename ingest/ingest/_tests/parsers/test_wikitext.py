from typing import TYPE_CHECKING

import mwparserfromhell
import pytest
from mwparserfromhell.nodes import Text
from mwparserfromhell.wikicode import Wikicode

from ingest.parsers.wikitext import (
    Entry,
    Quantity,
    entries,
    find_template,
    literal,
    normalize_name,
    plain_text,
    template_fields,
)

if TYPE_CHECKING:
    from pytest_mock import MockerFixture


def text_of(wikitext: str) -> str:
    return plain_text(mwparserfromhell.parse(wikitext))


class TestPlainText:
    def test_takes_out_comments_refs_and_templates(self) -> None:
        value = 'a<!-- note --> b<ref name="x"/> c<ref>long source</ref> {{nihongo|d}}'

        assert text_of(value) == "a b c"

    def test_turns_links_into_their_labels(self) -> None:
        assert text_of(
            "[[Core Block System]], [[FF-X7 Core Fighter|Core Fighter]]"
        ) == ("Core Block System, Core Fighter")

    def test_reads_an_external_link_by_its_title(self) -> None:
        assert text_of("[https://example.com Site] [https://example.com]") == (
            "Site https://example.com"
        )

    def test_turns_br_into_a_newline(self) -> None:
        assert text_of("one<br/>two<br>three") == "one\ntwo\nthree"

    def test_keeps_the_text_of_other_tags(self) -> None:
        assert text_of("<small>tiny</small><span></span>") == "tiny"

    def test_decodes_entities_and_drops_ref_markers(self) -> None:
        assert text_of("R&amp;D&nbsp;Team[ref:data-gundam uc v1 p4]") == "R&D Team"

    def test_keeps_an_entity_comma_from_splitting_entries(self) -> None:
        value = text_of("Space&#44; To the End of a Flash, Missing Link")

        assert [entry.name for entry in entries(value)] == [
            "Space, To the End of a Flash",
            "Missing Link",
        ]
        assert literal(value) == "Space, To the End of a Flash, Missing Link"

    def test_keeps_other_markup_as_written(self) -> None:
        """A template parameter, ``{{{1}}}``, has no text of its own."""
        assert text_of("a {{{1|b}}}") == "a {{{1|b}}}"

    def test_strips_invisible_marks(self) -> None:
        assert text_of("Suit‎") == "Suit"


class TestEntries:
    def test_splits_on_newlines_and_commas_but_not_thousands(self) -> None:
        assert [entry.name for entry in entries("3,200, 4500\n5,700,000")] == [
            "3,200",
            "4500",
            "5,700,000",
        ]

    def test_skips_empty_entries(self) -> None:
        assert [entry.name for entry in entries("22.6~MS,\n\n, x")] == ["22.6", "x"]

    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("Beam Rifle", Entry(name="Beam Rifle")),
            # Counts, with a multiplication sign or a letter x.
            (
                "2 × Beam Saber~2 x Beam Javelin",  # noqa: RUF001 - the wiki's sign
                Entry(
                    name="Beam Saber",
                    note="2 x Beam Javelin",
                    quantity=Quantity(low=2, high=2),
                ),
            ),
            (
                "1-2 x Hyper Bazooka",
                Entry(name="Hyper Bazooka", quantity=Quantity(low=1, high=2)),
            ),
            # Series tags, one or a chain.
            ("Amuro Ray [MSG]", Entry(name="Amuro Ray", tags=("MSG",))),
            (
                "Sergeant [MSG]/[MSG I]",
                Entry(name="Sergeant", tags=("MSG", "MSG I")),
            ),
            (
                "Beam Magnum[Gundam Build Divers Re:RISE]",
                Entry(name="Beam Magnum", tags=("Gundam Build Divers Re:RISE",)),
            ),
            # Notes, after the first ~.
            (
                "Mobile Suit Gundam~1~43",
                Entry(name="Mobile Suit Gundam", note="1~43"),
            ),
            ("MS-09 Dom~V", Entry(name="MS-09 Dom", note="V")),
            ("Emptied~", Entry(name="Emptied")),
            # Page;Label links.
            (
                "Gundarium Alloy;Gundarium γ Alloy",  # noqa: RUF001 - a real name
                Entry(
                    name="Gundarium γ Alloy",  # noqa: RUF001 - the same real name
                    page="Gundarium Alloy",
                ),
            ),
            (
                "Char Aznable;Quattro Bajeena [MSZG]~Define",
                Entry(
                    name="Quattro Bajeena",
                    note="Define",
                    page="Char Aznable",
                    tags=("MSZG",),
                ),
            ),
            ("Randy (GBD);", Entry(name="Randy (GBD)", page="Randy (GBD)")),
            # A number with no x is part of the name.
            ("1 Xeku Eins", Entry(name="1 Xeku Eins")),
            # Zero may start a range ("up to two"); a count of zero, or
            # a range that runs backwards, counts nothing: no quantity.
            (
                "0-2 x Vulcan Gun",
                Entry(name="Vulcan Gun", quantity=Quantity(low=0, high=2)),
            ),
            ("0 x Vulcan Gun", Entry(name="Vulcan Gun")),
            ("0-0 x Vulcan Gun", Entry(name="Vulcan Gun")),
            ("3-1 x Vulcan Gun", Entry(name="Vulcan Gun")),
        ],
    )
    def test_reads_an_entry(self, raw: str, expected: Entry) -> None:
        assert entries(raw) == [expected]

    def test_targets_the_linked_page_or_the_name(self) -> None:
        linked, plain = entries("Char Aznable;Quattro Bajeena, Amuro Ray")

        assert (linked.target, plain.target) == ("Char Aznable", "Amuro Ray")


class TestTemplates:
    def test_finds_a_template_despite_invisible_marks(self) -> None:
        template = find_template(
            "{{Infobox/Mobile Weapon‎\n|type=Suit}}", name="Infobox/Mobile Weapon"
        )

        assert template is not None
        assert plain_text(template_fields(template)["type"]) == "Suit"

    def test_finds_nothing_when_absent(self) -> None:
        assert find_template("{{stub}} text", name="Infobox/Mobile Weapon") is None

    def test_ignores_nested_templates(self) -> None:
        text = "{{top|{{Infobox/Mobile Weapon|type=Suit}}}}"

        assert find_template(text, name="Infobox/Mobile Weapon") is None

    def test_finds_an_opening_template_the_parser_reads_as_text(
        self, mocker: MockerFixture
    ) -> None:
        """Markup later on a page can make the parser read the whole
        page as text, as on five dump pages; the span alone parses."""
        opening = "{{Infobox/Mobile Weapon\n|type=Suit\n}}"
        page = f"{opening}\nThe ''Epsy Gundam"
        # The whole page reads as text; the span alone, and the
        # template found in it, parse as they really do.
        parse = mocker.patch(
            "ingest.parsers.wikitext.mwparserfromhell.parse",
            autospec=True,
            side_effect=[
                Wikicode([Text(page)]),
                mwparserfromhell.parse(opening),
                mwparserfromhell.parse(opening),
            ],
        )

        template = find_template(page, name="Infobox/Mobile Weapon")

        assert [call.args[0] for call in parse.call_args_list] == [
            page,
            opening,
            opening,
        ]
        assert template is not None
        assert plain_text(template_fields(template)["type"]) == "Suit"

    @pytest.mark.parametrize(
        "text", ["Text first {{Box|a=1}}", "{{Box|a=1", "{{Box|a={{b}}"]
    )
    def test_finds_no_opening_template_without_one(self, text: str) -> None:
        assert find_template(text, name="Infobox/Mobile Weapon") is None

    def test_keeps_a_repeated_fields_last_value(self) -> None:
        template = find_template("{{Box| a = 1 |a=2}}", name="Box")

        assert template is not None
        assert {
            name: str(value) for name, value in template_fields(template).items()
        } == {"a": "2"}


class TestNormalizeName:
    @pytest.mark.parametrize(
        ("name", "normalized"),
        [
            ("Mobile_Suit_Gundam_UC_Testament", "Mobile Suit Gundam UC Testament"),
            ("  RX-78-2   Gundam \n", "RX-78-2 Gundam"),
            ("Infobox/Mobile Weapon‎", "Infobox/Mobile Weapon"),
        ],
    )
    def test_normalizes(self, name: str, normalized: str) -> None:
        assert normalize_name(name) == normalized
