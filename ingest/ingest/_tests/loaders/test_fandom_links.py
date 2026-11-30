"""Link suits to their pilots, organizations and designers."""

from typing import TYPE_CHECKING

from sqlalchemy import select

from constants.catalog import IngestReviewReason, MobileSuitOrganizationRole
from ingest._tests.loaders.support import (
    Load,
    fail_for,
    fresh,
    review_items,
    unit_page,
    with_pages,
)
from ingest.loaders.fandom import LoadReport
from ingest.runs import RunStats
from models.character.db import CharacterDB
from models.mechanical_designer.db import MechanicalDesignerDB
from models.mobile_suit.db import MobileSuitDB
from models.mobile_suit_designer.db import MobileSuitDesignerDB
from models.mobile_suit_organization.db import MobileSuitOrganizationDB
from models.mobile_suit_pilot.db import MobileSuitPilotDB
from models.mobile_suit_pilot.facade import MobileSuitPilotFacade
from models.organization.db import OrganizationDB
from models.work.db import WorkDB

if TYPE_CHECKING:
    from pytest_mock import MockerFixture
    from sqlalchemy.orm import Session

TEST_SUIT = "RX-78-7 Test Gundam"
TEST_SUIT_ID = 90050

type Pilots = set[tuple[str, str, str | None]]
type Organizations = set[tuple[str, MobileSuitOrganizationRole, str, str | None]]


def pilots(session: Session) -> Pilots:
    """Each pilot link, as (suit, character, work) slugs."""
    rows = fresh(session).execute(
        select(MobileSuitDB.slug, CharacterDB.slug, WorkDB.slug)
        .select_from(MobileSuitPilotDB)
        .join(MobileSuitDB, MobileSuitDB.id == MobileSuitPilotDB.mobile_suit_id)
        .join(CharacterDB, CharacterDB.id == MobileSuitPilotDB.character_id)
        .outerjoin(WorkDB, WorkDB.id == MobileSuitPilotDB.work_id)
    )
    return {(suit, character, work) for suit, character, work in rows}


def organizations(session: Session) -> Organizations:
    """Each organization link, as (suit, role, organization, work)."""
    rows = fresh(session).execute(
        select(
            MobileSuitDB.slug,
            MobileSuitOrganizationDB.role,
            OrganizationDB.slug,
            WorkDB.slug,
        )
        .select_from(MobileSuitOrganizationDB)
        .join(MobileSuitDB, MobileSuitDB.id == MobileSuitOrganizationDB.mobile_suit_id)
        .join(
            OrganizationDB,
            OrganizationDB.id == MobileSuitOrganizationDB.organization_id,
        )
        .outerjoin(WorkDB, WorkDB.id == MobileSuitOrganizationDB.work_id)
    )
    return {(suit, role, org, work) for suit, role, org, work in rows}


def credits(session: Session) -> set[tuple[str, str]]:
    """Each design credit, as (suit, designer) slugs."""
    rows = fresh(session).execute(
        select(MobileSuitDB.slug, MechanicalDesignerDB.slug)
        .select_from(MobileSuitDesignerDB)
        .join(MobileSuitDB, MobileSuitDB.id == MobileSuitDesignerDB.mobile_suit_id)
        .join(
            MechanicalDesignerDB,
            MechanicalDesignerDB.id == MobileSuitDesignerDB.mechanical_designer_id,
        )
    )
    return {(suit, designer) for suit, designer in rows}


def suit_with(fields: str) -> str:
    """A suit in Mobile Suit Gundam, with the given link fields."""
    return unit_page(
        TEST_SUIT_ID,
        title=TEST_SUIT,
        fields=f"|series=Mobile Suit Gundam, Mobile Suit Gundam I\n{fields}",
    )


class TestLinksTheSavedPages:
    def test_links_tagged_pilots_in_their_work(
        self, test_db_session: Session, loaded: tuple[RunStats, LoadReport]
    ) -> None:
        found = {
            link for link in pilots(test_db_session) if link[0] == "rx-78-2-gundam"
        }

        assert found == {
            ("rx-78-2-gundam", "amuro-ray", "mobile-suit-gundam"),
            ("rx-78-2-gundam", "sayla-mass", "mobile-suit-gundam"),
        }

    def test_links_untagged_pilots_with_no_work(
        self, test_db_session: Session, loaded: tuple[RunStats, LoadReport]
    ) -> None:
        suit = "gat-x105b-fp-build-strike-gundam-full-package"

        assert {link for link in pilots(test_db_session) if link[0] == suit} == {
            (suit, "reiji", None),
            (suit, "sei-iori", None),
        }

    def test_links_organizations_in_their_roles(
        self, test_db_session: Session, loaded: tuple[RunStats, LoadReport]
    ) -> None:
        """The operator is named through a redirect, with its tag."""
        found = organizations(test_db_session)

        assert {
            (
                "rx-78-2-gundam",
                MobileSuitOrganizationRole.MANUFACTURER,
                "earth-federation",
                None,
            ),
            (
                "rx-78-2-gundam",
                MobileSuitOrganizationRole.OPERATOR,
                "earth-federation-forces",
                "mobile-suit-gundam",
            ),
            ("ms-06f-zaku-ii", MobileSuitOrganizationRole.MANUFACTURER, "zeonic", None),
        } <= found

    def test_credits_designers(
        self, test_db_session: Session, loaded: tuple[RunStats, LoadReport]
    ) -> None:
        found = credits(test_db_session)

        assert {
            ("rx-78-2-gundam", "kunio-okawara"),
            ("rx-78-02-gundam", "kunio-okawara"),
            ("rx-78-02-gundam", "hajime-katoki"),
        } <= found
        assert ("ms-09-dom", "kimitoshi-yamane") in found

    def test_lists_names_that_are_no_page_or_the_wrong_kind(
        self, test_db_session: Session, loaded: tuple[RunStats, LoadReport]
    ) -> None:
        items = review_items(test_db_session)

        assert {
            (2586, "pilot", IngestReviewReason.UNRESOLVED_NAME, "Ryu Jose"),
            (2586, "manufacturer", IngestReviewReason.UNRESOLVED_NAME, "Project V"),
            (56077, "manufacturer", IngestReviewReason.UNEXPECTED_KIND, "Sei Iori"),
        } <= items


class TestTags:
    def test_falls_back_when_a_side_has_no_appearance(
        self, test_db_session: Session, load: Load
    ) -> None:
        """Reiji's page lists no Mobile Suit Gundam I; Amuro's does."""
        load(
            with_pages(
                suit_with(
                    "|pilot=Reiji [MSG I], Amuro Ray [MSG I], Sayla Mass"
                    " [Mobile Suit Gundam: The Origin]"
                )
            )
        )

        test = "rx-78-7-test-gundam"
        assert {link for link in pilots(test_db_session) if link[0] == test} == {
            (test, "reiji", None),
            (test, "amuro-ray", "mobile-suit-gundam-i"),
            (test, "sayla-mass", None),
        }
        assert {
            (TEST_SUIT_ID, "pilot", IngestReviewReason.MISSING_APPEARANCE, "MSG I"),
            (
                TEST_SUIT_ID,
                "pilot",
                IngestReviewReason.MISSING_APPEARANCE,
                "Mobile Suit Gundam: The Origin",
            ),
        } <= review_items(test_db_session)

    def test_reads_an_unknown_tag_as_no_work(
        self, test_db_session: Session, load: Load
    ) -> None:
        load(with_pages(suit_with("|operator=Zeonic [No Such Series]")))

        assert (
            "rx-78-7-test-gundam",
            MobileSuitOrganizationRole.OPERATOR,
            "zeonic",
            None,
        ) in organizations(test_db_session)
        assert (
            TEST_SUIT_ID,
            "operator",
            IngestReviewReason.UNRESOLVED_NAME,
            "No Such Series",
        ) in review_items(test_db_session)

    def test_merges_two_names_for_one_character(
        self, test_db_session: Session, load: Load
    ) -> None:
        load(
            with_pages(
                suit_with(
                    "|pilot=Amuro Ray [MSG], Amuro Ray (Origin), Amuro Ray [MSG I]"
                )
            )
        )

        test = "rx-78-7-test-gundam"
        assert {link for link in pilots(test_db_session) if link[0] == test} == {
            (test, "amuro-ray", "mobile-suit-gundam"),
            (test, "amuro-ray", "mobile-suit-gundam-i"),
            (test, "amuro-ray-origin", None),
        }


class TestUnknownWorkRows:
    def test_a_tag_added_later_replaces_the_unknown_work_link(
        self, test_db_session: Session, load: Load
    ) -> None:
        load(with_pages(suit_with("|pilot=Amuro Ray\n|operator=Principality of Zeon")))

        load(
            with_pages(
                suit_with(
                    "|pilot=Amuro Ray [MSG]\n|operator=Principality of Zeon [MSG]"
                )
            )
        )

        test = "rx-78-7-test-gundam"
        assert {link for link in pilots(test_db_session) if link[0] == test} == {
            (test, "amuro-ray", "mobile-suit-gundam")
        }
        assert {link for link in organizations(test_db_session) if link[0] == test} == {
            (
                test,
                MobileSuitOrganizationRole.OPERATOR,
                "principality-of-zeon",
                "mobile-suit-gundam",
            )
        }

    def test_a_tag_dropped_later_keeps_only_the_specific_link(
        self, test_db_session: Session, load: Load
    ) -> None:
        """Upsert-only keeps the old link; no unknown one joins it."""
        load(
            with_pages(
                suit_with(
                    "|pilot=Amuro Ray [MSG]\n|operator=Principality of Zeon [MSG]"
                )
            )
        )

        load(with_pages(suit_with("|pilot=Amuro Ray\n|operator=Principality of Zeon")))

        test = "rx-78-7-test-gundam"
        assert {link for link in pilots(test_db_session) if link[0] == test} == {
            (test, "amuro-ray", "mobile-suit-gundam")
        }
        assert {link for link in organizations(test_db_session) if link[0] == test} == {
            (
                test,
                MobileSuitOrganizationRole.OPERATOR,
                "principality-of-zeon",
                "mobile-suit-gundam",
            )
        }


class TestDesignerCredits:
    def test_lists_a_designer_whose_page_is_a_character(
        self, test_db_session: Session, load: Load
    ) -> None:
        load(with_pages(suit_with("|mechdesigner=Sei Iori, Kunio Okawara, 大河原邦男")))

        assert credits(test_db_session) >= {("rx-78-7-test-gundam", "kunio-okawara")}
        assert not {
            credit for credit in credits(test_db_session) if credit[1] == "sei-iori"
        }
        assert (
            TEST_SUIT_ID,
            "mechdesigner",
            IngestReviewReason.UNEXPECTED_KIND,
            "Sei Iori",
        ) in review_items(test_db_session)

    def test_lists_a_designer_whose_page_is_an_out_of_scope_unit(
        self, test_db_session: Session, load: Load
    ) -> None:
        """A ship's page is no unit the load writes, but no person
        either."""
        load(with_pages(suit_with("|mechdesigner=SCV-70 White Base")))

        assert not {
            credit
            for credit in credits(test_db_session)
            if credit[0] == "rx-78-7-test-gundam"
        }
        assert (
            fresh(test_db_session)
            .scalars(
                select(MechanicalDesignerDB).where(
                    MechanicalDesignerDB.fandom_page_id == 1787
                )
            )
            .first()
            is None
        )
        assert (
            TEST_SUIT_ID,
            "mechdesigner",
            IngestReviewReason.UNEXPECTED_KIND,
            "SCV-70 White Base",
        ) in review_items(test_db_session)


class TestFailingLinks:
    def test_rolls_back_a_pages_links_and_keeps_its_suit(
        self,
        test_db_session: Session,
        load: Load,
        mocker: MockerFixture,
    ) -> None:
        fail_for(
            mocker,
            MobileSuitPilotFacade,
            "create_or_update",
            when=lambda payload: payload["work_id"] is not None,
        )

        stats, _ = load(with_pages(suit_with("|pilot=Amuro Ray [MSG]")))

        assert stats.error_count == 2
        assert not {
            link for link in pilots(test_db_session) if link[0] == "rx-78-7-test-gundam"
        }
        assert (
            fresh(test_db_session)
            .scalars(
                select(MobileSuitDB.slug).where(
                    MobileSuitDB.slug == "rx-78-7-test-gundam"
                )
            )
            .one()
        )
        assert (
            TEST_SUIT_ID,
            "page",
            IngestReviewReason.PAGE_FAILED,
            "RuntimeError",
        ) in review_items(test_db_session)
