"""Load characters, organizations and designers from the saved pages."""

from typing import TYPE_CHECKING, Final

from sqlalchemy import select

from _factories.character.db import CharacterDBFactory
from constants.catalog import IngestReviewReason
from ingest._tests.dumps import page_xml
from ingest._tests.loaders.support import (
    Load,
    fail_for,
    fresh,
    infobox_page,
    renamed,
    review_items,
    unit_page,
    with_pages,
    without_page,
)
from ingest.loaders.fandom import LoadReport
from ingest.runs import RunStats
from models.character.db import CharacterDB
from models.character.facade import CharacterFacade
from models.character_appearance.db import CharacterAppearanceDB
from models.character_slug_redirect.db import CharacterSlugRedirectDB
from models.mechanical_designer.db import MechanicalDesignerDB
from models.mechanical_designer.facade import MechanicalDesignerFacade
from models.organization.db import OrganizationDB
from models.organization.facade import OrganizationFacade
from models.organization_appearance.db import OrganizationAppearanceDB
from models.source.db import SourceDB
from models.work.db import WorkDB

if TYPE_CHECKING:
    from pytest_mock import MockerFixture
    from sqlalchemy.orm import Session

CHARACTER: Final = "Gundam/Character"
FACTION: Final = "Gundam/Faction"
CHARACTER_SLUGS = {
    "amuro-ray",
    "amuro-ray-origin",
    "char-aznable",
    "reiji",
    "sayla-mass",
    "sei-iori",
    "silver-fox",
}
ORGANIZATION_SLUGS = {
    "anaheim-electronics",
    "earth-federation",
    "earth-federation-forces",
    "principality-of-zeon",
    "zeonic",
}


def character(session: Session, slug: str) -> CharacterDB:
    return (
        fresh(session)
        .scalars(select(CharacterDB).where(CharacterDB.slug == slug))
        .one()
    )


def organization(session: Session, slug: str) -> OrganizationDB:
    return (
        fresh(session)
        .scalars(select(OrganizationDB).where(OrganizationDB.slug == slug))
        .one()
    )


def designers(session: Session) -> dict[str, int | None]:
    """Each designer's slug, with their page ID."""
    return {
        row.slug: row.fandom_page_id
        for row in fresh(session).scalars(select(MechanicalDesignerDB))
    }


class TestLoadsThePeople:
    def test_loads_every_character_page(
        self, test_db_session: Session, loaded: tuple[RunStats, LoadReport]
    ) -> None:
        """A version page and an unnamed character are characters."""
        slugs = set(fresh(test_db_session).scalars(select(CharacterDB.slug)))

        assert slugs == CHARACTER_SLUGS

    def test_reads_a_characters_names_and_page(
        self, test_db_session: Session, loaded: tuple[RunStats, LoadReport]
    ) -> None:
        origin = character(test_db_session, "amuro-ray-origin")

        assert (origin.name, origin.name_ja) == ("Amuro Ray", "アムロ・レイ")
        assert (origin.fandom_page_id, origin.fandom_page_title) == (
            84207,
            "Amuro Ray (Origin)",
        )
        assert character(test_db_session, "char-aznable").name == "Char Aznable"

    def test_writes_appearances_cited_to_the_characters_page(
        self, test_db_session: Session, loaded: tuple[RunStats, LoadReport]
    ) -> None:
        amuro = character(test_db_session, "amuro-ray")
        rows = test_db_session.execute(
            select(WorkDB.slug, SourceDB.external_id)
            .join(CharacterAppearanceDB, CharacterAppearanceDB.work_id == WorkDB.id)
            .join(SourceDB, SourceDB.id == CharacterAppearanceDB.source_id)
            .where(CharacterAppearanceDB.character_id == amuro.id)
        ).all()

        assert set(rows) == {
            ("mobile-suit-gundam", "2461"),
            ("mobile-suit-gundam-i", "2461"),
        }

    def test_loads_every_faction_page_under_its_parent(
        self, test_db_session: Session, loaded: tuple[RunStats, LoadReport]
    ) -> None:
        slugs = set(fresh(test_db_session).scalars(select(OrganizationDB.slug)))
        forces = organization(test_db_session, "earth-federation-forces")
        federation = organization(test_db_session, "earth-federation")

        assert slugs == ORGANIZATION_SLUGS
        assert forces.parent_organization_id == federation.id
        assert federation.parent_organization_id is None

    def test_writes_an_organizations_appearances(
        self, test_db_session: Session, loaded: tuple[RunStats, LoadReport]
    ) -> None:
        zeon = organization(test_db_session, "principality-of-zeon")
        works = test_db_session.scalars(
            select(WorkDB.slug)
            .join(
                OrganizationAppearanceDB, OrganizationAppearanceDB.work_id == WorkDB.id
            )
            .where(OrganizationAppearanceDB.organization_id == zeon.id)
        ).all()

        assert set(works) == {"mobile-suit-gundam", "mobile-suit-gundam-i"}

    def test_writes_designers_by_page_or_by_name(
        self, test_db_session: Session, loaded: tuple[RunStats, LoadReport]
    ) -> None:
        """Only units in scope credit designers: not White Base's."""
        assert designers(test_db_session) == {
            "atsushi-shigeta": None,
            "hajime-katoki": None,
            "hideo-okamoto": None,
            "hiroyuki-kitazume": None,
            "kimitoshi-yamane": None,
            "kunio-okawara": 2701,
            "makoto-kobayashi": None,
            "masaki-kawahara": None,
            "mika-akitaka": None,
            "syd-mead": None,
            "yutaka-izubuchi": None,
        }

    def test_lists_series_a_character_names_that_are_not_works(
        self, test_db_session: Session, loaded: tuple[RunStats, LoadReport]
    ) -> None:
        assert (
            2461,
            "series",
            IngestReviewReason.UNRESOLVED_NAME,
            "Mobile Suit Zeta Gundam",
        ) in review_items(test_db_session)

    def test_reports_no_people_gone(self, loaded: tuple[RunStats, LoadReport]) -> None:
        _, report = loaded

        assert (report.gone_characters, report.gone_organizations) == (0, 0)


class TestPeopleReloads:
    def test_renames_a_character_in_place_and_redirects_its_old_slug(
        self, test_db_session: Session, load: Load, saved_xml: str
    ) -> None:
        load(saved_xml)
        before = character(test_db_session, "sayla-mass").id

        load(renamed(old="Sayla Mass", new="Artesia Som Deikun"))

        after = character(test_db_session, "artesia-som-deikun")
        redirect = test_db_session.get_one(CharacterSlugRedirectDB, "sayla-mass")
        assert after.id == before
        assert redirect.character_id == before

    def test_keeps_and_counts_people_gone_from_the_dump(
        self, test_db_session: Session, load: Load, saved_xml: str
    ) -> None:
        load(saved_xml)

        _, report = load(without_page("Reiji"))
        xml = without_page("Zeonic")
        _, zeonic_gone = load(xml)

        assert report.gone_characters == 1
        assert zeonic_gone.gone_organizations == 1
        assert character(test_db_session, "reiji").fandom_page_id == 56126
        assert organization(test_db_session, "zeonic").fandom_page_id == 13138

    def test_suffixes_a_character_slug_another_row_holds(
        self, test_db_session: Session, load: Load, saved_xml: str
    ) -> None:
        other = CharacterDBFactory(slug="reiji", name="Reiji")
        test_db_session.flush()

        load(saved_xml)

        assert character(test_db_session, "reiji-56126").fandom_page_id == 56126
        assert character(test_db_session, "reiji").id == other.id


class TestOrganizationParents:
    def test_lists_a_parent_it_cannot_keep(
        self, test_db_session: Session, load: Load
    ) -> None:
        """A loop, a character and a missing page: none is written."""
        load(
            with_pages(
                infobox_page(
                    90030, title="Titans", infobox=FACTION, fields="|parent=Test Fleet"
                ),
                infobox_page(
                    90031, title="Test Fleet", infobox=FACTION, fields="|parent=Titans"
                ),
                infobox_page(
                    90032, title="Karaba", infobox=FACTION, fields="|parent=Amuro Ray"
                ),
                infobox_page(
                    90033,
                    title="AEUG",
                    infobox=FACTION,
                    fields="|parent=No Such Faction",
                ),
                infobox_page(
                    90034, title="Test Squad", infobox=FACTION, fields="|parent=Titans"
                ),
            )
        )

        items = review_items(test_db_session)
        assert {
            (90030, "parent", IngestReviewReason.PARENT_CYCLE, "Test Fleet"),
            (90031, "parent", IngestReviewReason.PARENT_CYCLE, "Titans"),
            (90032, "parent", IngestReviewReason.UNEXPECTED_KIND, "Amuro Ray"),
            (90033, "parent", IngestReviewReason.UNRESOLVED_NAME, "No Such Faction"),
        } <= items
        for slug in ("titans", "test-fleet", "karaba", "aeug"):
            assert organization(test_db_session, slug).parent_organization_id is None
        assert (
            organization(test_db_session, "test-squad").parent_organization_id
            == organization(test_db_session, "titans").id
        )

    def test_writes_a_parent_listed_after_its_child(
        self, test_db_session: Session, load: Load
    ) -> None:
        load(
            with_pages(
                infobox_page(
                    90035,
                    title="Test Child",
                    infobox=FACTION,
                    fields="|parent=Test Parent",
                ),
                infobox_page(90036, title="Test Parent", infobox=FACTION, fields=""),
            )
        )

        assert (
            organization(test_db_session, "test-child").parent_organization_id
            == organization(test_db_session, "test-parent").id
        )


class TestFailingPeoplePages:
    def test_rolls_back_a_failing_character_and_loads_the_rest(
        self,
        test_db_session: Session,
        load: Load,
        mocker: MockerFixture,
        saved_xml: str,
    ) -> None:
        amuro_id = 2461
        fail_for(
            mocker,
            CharacterFacade,
            "create_or_update_by_page_id",
            when=lambda payload: payload["fandom_page_id"] == amuro_id,
        )

        stats, _ = load(saved_xml)

        slugs = set(fresh(test_db_session).scalars(select(CharacterDB.slug)))
        assert stats.error_count == 1
        assert slugs == CHARACTER_SLUGS - {"amuro-ray"}
        assert (
            amuro_id,
            "page",
            IngestReviewReason.PAGE_FAILED,
            "RuntimeError",
        ) in review_items(test_db_session)

    def test_writes_a_child_without_the_parent_that_failed(
        self,
        test_db_session: Session,
        load: Load,
        mocker: MockerFixture,
        saved_xml: str,
    ) -> None:
        federation_id = 2711
        fail_for(
            mocker,
            OrganizationFacade,
            "create_or_update_by_page_id",
            when=lambda payload: payload["fandom_page_id"] == federation_id,
        )

        load(saved_xml)

        forces = organization(test_db_session, "earth-federation-forces")
        assert forces.parent_organization_id is None

    def test_keeps_an_existing_parent_when_its_page_fails(
        self,
        test_db_session: Session,
        load: Load,
        mocker: MockerFixture,
        saved_xml: str,
    ) -> None:
        load(saved_xml)
        federation = organization(test_db_session, "earth-federation")
        fail_for(
            mocker,
            OrganizationFacade,
            "create_or_update_slug_redirect",
            when=lambda payload: True,
        )
        fail_for(
            mocker,
            OrganizationFacade,
            "create_or_update_appearance",
            when=lambda payload: payload["organization_id"] == federation.id,
        )

        load(saved_xml)

        forces = organization(test_db_session, "earth-federation-forces")
        assert forces.parent_organization_id == federation.id

    def test_writes_no_parent_that_loops_through_a_failed_page(
        self,
        test_db_session: Session,
        load: Load,
        mocker: MockerFixture,
    ) -> None:
        """The failed page keeps its stored parent, the child."""
        load(
            with_pages(
                infobox_page(
                    90037,
                    title="Test Wing",
                    infobox=FACTION,
                    fields="|parent=Test Corps",
                ),
                infobox_page(90038, title="Test Corps", infobox=FACTION, fields=""),
            )
        )
        fail_for(
            mocker,
            OrganizationFacade,
            "create_or_update_by_page_id",
            when=lambda payload: payload["fandom_page_id"] == 90037,
        )

        load(
            with_pages(
                infobox_page(90037, title="Test Wing", infobox=FACTION, fields=""),
                infobox_page(
                    90038,
                    title="Test Corps",
                    infobox=FACTION,
                    fields="|parent=Test Wing",
                ),
            )
        )

        corps = organization(test_db_session, "test-corps")
        assert corps.parent_organization_id is None
        assert (
            organization(test_db_session, "test-wing").parent_organization_id
            == corps.id
        )
        assert (
            90038,
            "parent",
            IngestReviewReason.PARENT_CYCLE,
            "Test Wing",
        ) in review_items(test_db_session)

    def test_lists_a_designer_it_cannot_write(
        self,
        test_db_session: Session,
        load: Load,
        mocker: MockerFixture,
        saved_xml: str,
    ) -> None:
        fail_for(
            mocker,
            MechanicalDesignerFacade,
            "create_or_update",
            when=lambda payload: payload["slug"] == "syd-mead",
        )

        stats, _ = load(saved_xml)

        assert stats.error_count == 1
        assert "syd-mead" not in designers(test_db_session)
        assert (
            None,
            "mechdesigner",
            IngestReviewReason.PAGE_FAILED,
            "RuntimeError",
        ) in review_items(test_db_session)


class TestDesignerNames:
    def test_joins_an_unlinked_name_to_the_page_with_its_slug(
        self, test_db_session: Session, load: Load
    ) -> None:
        load(
            with_pages(
                unit_page(
                    90040,
                    title="RX-78-9 Test Gundam",
                    fields="|mechdesigner=Kunio-Okawara, Sei Iori, 大河原邦男",
                )
            )
        )

        found = designers(test_db_session)
        assert found["kunio-okawara"] == 2701
        assert "kunio-okawara-2701" not in found
        assert "sei-iori" not in found
        assert (
            None,
            "mechdesigner",
            IngestReviewReason.UNMAPPED_TITLE,
            "大河原邦男",
        ) in review_items(test_db_session)

    def test_lists_a_paged_designer_with_no_slug(
        self, test_db_session: Session, load: Load
    ) -> None:
        load(
            with_pages(
                page_xml(
                    page_id=90041,
                    title="富野由悠季",
                    revisions=[(90041, "2026-01-01T00:00:00Z", "{{nihongo}}")],
                ),
                unit_page(
                    90042,
                    title="RX-78-8 Test Gundam",
                    fields="|mechdesigner=富野由悠季",
                ),
            )
        )

        assert (
            None,
            "mechdesigner",
            IngestReviewReason.UNMAPPED_TITLE,
            "富野由悠季",
        ) in review_items(test_db_session)

    def test_lists_a_character_page_with_no_slug(
        self, test_db_session: Session, load: Load
    ) -> None:
        load(
            with_pages(
                infobox_page(90043, title="ララァ", infobox=CHARACTER, fields="")
            )
        )

        assert (
            90043,
            "title",
            IngestReviewReason.UNMAPPED_TITLE,
            "ララァ",
        ) in review_items(test_db_session)
