"""Load the saved pages (SOUP-14) into the test database."""

import itertools
import re
from collections.abc import Callable, Iterator, Mapping
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

import pytest
from sqlalchemy import func, select

from _factories.mobile_suit.db import MobileSuitDBFactory
from constants.catalog import (
    ArmamentMount,
    IngestReviewReason,
    MobileSuitRelationType,
    WorkType,
)
from ingest._tests.dumps import pack_dump, page_xml, saved_pages_xml
from ingest.loaders.fandom import NOTE_MAX_LENGTH, LoadReport, load_dump
from ingest.loaders.fandom_pages import scan
from ingest.runs import RunStats, SessionFactory
from ingest.services.fandom_dump import open_dump
from models.armament.db import ArmamentDB
from models.armament.facade import ArmamentFacade
from models.continuity.db import ContinuityDB
from models.ingest_review_item.db import IngestReviewItemDB
from models.mobile_suit.db import MobileSuitDB
from models.mobile_suit.facade import MobileSuitFacade
from models.mobile_suit_appearance.db import MobileSuitAppearanceDB
from models.mobile_suit_relation.db import MobileSuitRelationDB
from models.mobile_suit_slug_redirect.db import MobileSuitSlugRedirectDB
from models.powerplant.db import PowerplantDB
from models.source.db import SourceDB
from models.spec_sheet.db import SpecSheetDB
from models.spec_sheet_armament.db import SpecSheetArmamentDB
from models.work.db import WorkDB
from models.work.facade import WorkFacade
from models.work_short_name.db import WorkShortNameDB
from models.work_slug_redirect.db import WorkSlugRedirectDB

if TYPE_CHECKING:
    from pathlib import Path

    from pytest_mock import MockerFixture
    from sqlalchemy.orm import Session

    from db.base_db import RootDB

MADE_AT = datetime(2026, 11, 15, 23, 31, 33, tzinfo=UTC)
NEWEST_SAVED_REVISION = datetime(2026, 11, 11, 9, 38, 35, tzinfo=UTC)
NU = "\N{GREEK SMALL LETTER NU}"

type Load = Callable[[str], tuple[RunStats, LoadReport]]

UNIT_SLUGS = {
    "gat-x105b-fp-build-strike-gundam-full-package",
    "ms-06f-zaku-ii",
    "ms-06rd-4-zaku-high-mobility-test-type",
    "ms-09-dom",
    "ms-09r-rick-dom",
    "msz-010-zetazeta-gundam",
    "rx-78-02-gundam",
    "rx-78-1-prototype-gundam",
    "rx-78-2-gundam",
    "rx-78f00-gundam",
    "rx-93-nu-gundam",
    "system-turn-a-99-turn-a-gundam",
}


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


def with_pages(*pages: str, xml: str | None = None) -> str:
    """Return the saved pages with more pages appended."""
    base = saved_pages_xml() if xml is None else xml
    return base.replace("</mediawiki>", "".join(pages) + "</mediawiki>")


def without_page(title: str) -> str:
    pattern = rf"<page>\s*<title>{re.escape(title)}</title>.*?</page>"
    xml, removed = re.subn(pattern, "", saved_pages_xml(), flags=re.DOTALL)
    assert removed == 1
    return xml


def renamed(*, old: str, new: str) -> str:
    return saved_pages_xml().replace(f"<title>{old}</title>", f"<title>{new}</title>")


def unit_page(page_id: int, *, title: str, fields: str) -> str:
    text = f"{{{{Infobox/Mobile Weapon\n|type=Suit\n{fields}\n}}}}"
    return page_xml(
        page_id=page_id,
        title=title,
        revisions=[(page_id, "2026-01-01T00:00:00Z", text)],
    )


def series_page(page_id: int, *, title: str, fields: str) -> str:
    text = f"{{{{Infobox/Gundam/Series\n{fields}\n}}}}"
    return page_xml(
        page_id=page_id,
        title=title,
        revisions=[(page_id, "2026-01-01T00:00:00Z", text)],
    )


def redirect_page(page_id: int, *, title: str, target: str) -> str:
    return page_xml(
        page_id=page_id,
        title=title,
        redirect_to=target,
        revisions=[(page_id, "2026-01-01T00:00:00Z", f"#REDIRECT [[{target}]]")],
    )


def load_gquuuuuux(load: Load) -> None:
    """Load a GQ-era suit that debuts in the first of its two works."""
    load(
        with_pages(
            unit_page(
                90014,
                title="GQX-1 Test Gundam",
                fields="|era=Universal Century (GQ)\n|debut=MSG"
                "\n|series=Mobile Suit Gundam, Mobile Suit Gundam I",
            )
        )
    )


def load_self_linked_nu(load: Load) -> None:
    """Load a suit that links itself and names one work twice."""
    load(
        with_pages(
            unit_page(
                90015,
                title=f"RX-93X Test {NU} Gundam",
                fields=(
                    f"|tabs=RX-93X Test {NU} Gundam;Main"
                    f"\n|archetype=RX-93X Test {NU} Gundam"
                    "\n|series=Mobile Suit Gundam, MSG"
                ),
            )
        )
    )


def fail_for(
    mocker: MockerFixture,
    facade: type[object],
    method: str,
    *,
    when: Callable[[Mapping[str, Any]], bool],
) -> None:
    """Make a facade method raise for the payloads ``when`` picks.

    Every other payload is written as usual. The message stands in
    for page text, which the review list must never hold.
    """
    real = getattr(facade, method)

    def failing(self: object, *, payload: Mapping[str, Any]) -> object:
        if when(payload):
            raise RuntimeError("the page's text")
        return real(self, payload=payload)

    mocker.patch.object(facade, method, failing)


def fresh(session: Session) -> Session:
    """Drop cached rows, so reads see what the loads wrote."""
    session.expire_all()
    return session


def suit(session: Session, slug: str) -> MobileSuitDB:
    return (
        fresh(session)
        .scalars(select(MobileSuitDB).where(MobileSuitDB.slug == slug))
        .one()
    )


def count(session: Session, model: type[RootDB]) -> int:
    return fresh(session).scalar(select(func.count()).select_from(model)) or 0


def review_items(
    session: Session,
) -> set[tuple[int | None, str, IngestReviewReason, str]]:
    return {
        (item.fandom_page_id, item.field, item.reason, item.value)
        for item in fresh(session).scalars(select(IngestReviewItemDB))
    }


def relations(session: Session) -> set[tuple[str, MobileSuitRelationType, str]]:
    slugs = {row.id: row.slug for row in fresh(session).scalars(select(MobileSuitDB))}
    return {
        (
            slugs[row.from_mobile_suit_id],
            row.relation_type,
            slugs[row.to_mobile_suit_id],
        )
        for row in session.scalars(select(MobileSuitRelationDB))
    }


def snapshot(session: Session) -> dict[str, int | datetime | None]:
    """Every count, and when each timestamped table last changed."""
    fresh(session)
    counted = (
        ArmamentDB,
        ContinuityDB,
        IngestReviewItemDB,
        MobileSuitAppearanceDB,
        MobileSuitDB,
        MobileSuitRelationDB,
        MobileSuitSlugRedirectDB,
        PowerplantDB,
        SourceDB,
        SpecSheetArmamentDB,
        SpecSheetDB,
        WorkDB,
        WorkShortNameDB,
        WorkSlugRedirectDB,
    )
    state: dict[str, int | datetime | None] = {
        model.__tablename__: count(session, model) for model in counted
    }
    for model in (
        ArmamentDB,
        ContinuityDB,
        MobileSuitDB,
        SourceDB,
        SpecSheetDB,
        WorkDB,
    ):
        state[f"{model.__tablename__}.updated_at"] = session.scalar(
            select(func.max(model.updated_at))
        )
    return state


class TestLoadsTheSavedPages:
    def test_loads_every_unit_in_scope(
        self, test_db_session: Session, loaded: tuple[RunStats, LoadReport]
    ) -> None:
        """Not the Core Fighter, a Vehicle, nor White Base, a Ship."""
        slugs = set(fresh(test_db_session).scalars(select(MobileSuitDB.slug)))

        assert slugs == UNIT_SLUGS

    def test_reads_a_suits_identity_and_timeline(
        self, test_db_session: Session, loaded: tuple[RunStats, LoadReport]
    ) -> None:
        gundam = suit(test_db_session, "rx-78-2-gundam")
        continuity = test_db_session.get_one(ContinuityDB, gundam.continuity_id)

        assert (gundam.fandom_page_id, gundam.model_number, gundam.name) == (
            2586,
            "RX-78-2",
            "Gundam",
        )
        assert gundam.name_ja == "ガンダム"
        assert (continuity.name, continuity.slug) == (
            "Universal Century",
            "universal-century",
        )

    def test_writes_each_sheet_with_its_source(
        self, test_db_session: Session, loaded: tuple[RunStats, LoadReport]
    ) -> None:
        gundam = suit(test_db_session, "rx-78-2-gundam")
        sheets = {
            sheet.configuration: sheet
            for sheet in test_db_session.scalars(
                select(SpecSheetDB).where(SpecSheetDB.mobile_suit_id == gundam.id)
            )
        }
        source = test_db_session.get_one(SourceDB, sheets[None].source_id)

        assert sheets.keys() == {None, "after magnet coating upgrade"}
        assert (sheets[None].head_height_m, sheets[None].turn_time_s) == pytest.approx(
            (18.0, 1.5)
        )
        assert sheets["after magnet coating upgrade"].turn_time_s == pytest.approx(1.1)
        assert sheets["after magnet coating upgrade"].head_height_m is None
        assert (source.external_id, source.revision_id) == ("2586", 707889)
        assert source.url == "https://gundam.fandom.com/wiki/RX-78-2_Gundam"
        assert source.retrieved_at == MADE_AT

    def test_lists_parts_by_their_page_or_their_name(
        self, test_db_session: Session, loaded: tuple[RunStats, LoadReport]
    ) -> None:
        """The reactor redirects out of the main namespace: no page."""
        fresh(test_db_session)
        saber = test_db_session.scalars(
            select(ArmamentDB).where(ArmamentDB.slug == "beam-saber")
        ).one()
        reactor = test_db_session.scalars(
            select(PowerplantDB).where(
                PowerplantDB.slug == "minovsky-ultracompact-fusion-reactor"
            )
        ).one()
        listing = test_db_session.scalars(
            select(SpecSheetArmamentDB)
            .join(SpecSheetDB)
            .join(MobileSuitDB)
            .where(
                MobileSuitDB.slug == "rx-78-2-gundam",
                SpecSheetArmamentDB.armament_id == saber.id,
            )
        ).one()

        assert (saber.fandom_page_id, saber.fandom_page_title) == (2405, "Beam Saber")
        assert (reactor.fandom_page_id, reactor.fandom_page_title) == (None, None)
        assert listing.mount is ArmamentMount.HANDHELD
        assert (listing.quantity_min, listing.quantity_max, listing.note) == (
            2,
            2,
            "2 x Beam Javelin",
        )

    def test_writes_lineage_from_tabs_and_archetypes(
        self, test_db_session: Session, loaded: tuple[RunStats, LoadReport]
    ) -> None:
        assert relations(test_db_session) == {
            (
                "rx-78-02-gundam",
                MobileSuitRelationType.ALTERNATE_VERSION_OF,
                "rx-78-2-gundam",
            ),
            (
                "rx-78f00-gundam",
                MobileSuitRelationType.ALTERNATE_VERSION_OF,
                "rx-78-2-gundam",
            ),
            (
                "rx-78-2-gundam",
                MobileSuitRelationType.DEVELOPED_FROM,
                "rx-78-1-prototype-gundam",
            ),
            ("ms-09r-rick-dom", MobileSuitRelationType.VARIANT_OF, "ms-09-dom"),
            (
                "ms-09r-rick-dom",
                MobileSuitRelationType.DEVELOPED_FROM,
                "ms-06rd-4-zaku-high-mobility-test-type",
            ),
            (
                "ms-06rd-4-zaku-high-mobility-test-type",
                MobileSuitRelationType.DEVELOPED_FROM,
                "ms-06f-zaku-ii",
            ),
        }

    def test_writes_works_with_short_names_and_appearances(
        self, test_db_session: Session, loaded: tuple[RunStats, LoadReport]
    ) -> None:
        fresh(test_db_session)
        work = test_db_session.scalars(
            select(WorkDB).where(WorkDB.slug == "mobile-suit-gundam")
        ).one()
        short_name = test_db_session.scalars(
            select(WorkShortNameDB).where(WorkShortNameDB.short_name == "MSG")
        ).one()
        appearance = test_db_session.scalars(
            select(MobileSuitAppearanceDB).where(
                MobileSuitAppearanceDB.work_id == work.id,
                MobileSuitAppearanceDB.mobile_suit_id
                == suit(test_db_session, "rx-78-2-gundam").id,
            )
        ).one()

        assert (work.fandom_page_id, work.work_type) == (10, WorkType.TV_SERIES)
        assert short_name.work_id == work.id
        assert (appearance.first_episode, appearance.last_episode) == (1, 43)
        assert appearance.is_debut is False

    def test_turns_redirect_pages_into_old_slugs(
        self, test_db_session: Session, loaded: tuple[RunStats, LoadReport]
    ) -> None:
        gundam = suit(test_db_session, "rx-78-2-gundam")
        suit_redirect = test_db_session.get_one(MobileSuitSlugRedirectDB, "rx-78-2")
        work_redirect = test_db_session.get_one(WorkSlugRedirectDB, "msg")

        assert suit_redirect.mobile_suit_id == gundam.id
        assert test_db_session.get_one(WorkDB, work_redirect.work_id).slug == (
            "mobile-suit-gundam"
        )

    def test_lists_names_it_cannot_resolve(
        self, test_db_session: Session, loaded: tuple[RunStats, LoadReport]
    ) -> None:
        """The saved pages hold four works; most series are unknown."""
        items = review_items(test_db_session)
        _, report = loaded

        assert (
            2586,
            "series",
            IngestReviewReason.UNRESOLVED_NAME,
            "Mobile Fighter G Gundam",
        ) in items
        assert (
            7305,
            "archetype",
            IngestReviewReason.UNRESOLVED_NAME,
            "MS-06C Zaku II Early Production Type",
        ) in items
        assert report.review_items == {IngestReviewReason.UNRESOLVED_NAME: len(items)}

    def test_reports_the_runs_counts(self, loaded: tuple[RunStats, LoadReport]) -> None:
        stats, report = loaded

        assert (stats.pages_seen, stats.error_count) == (39, 0)
        assert stats.rows_written > 0
        assert stats.watermark_at == NEWEST_SAVED_REVISION
        assert (report.gone_suits, report.gone_works) == (0, 0)


class TestReloads:
    def test_changes_nothing_when_nothing_changed(
        self, test_db_session: Session, load: Load, saved_xml: str
    ) -> None:
        load(saved_xml)
        before = snapshot(test_db_session)

        load(saved_xml)

        assert snapshot(test_db_session) == before

    def test_renames_a_suit_in_place_and_redirects_its_old_slug(
        self, test_db_session: Session, load: Load, saved_xml: str
    ) -> None:
        load(saved_xml)
        before = suit(test_db_session, "rx-78-2-gundam").id

        load(renamed(old="RX-78-2 Gundam", new="RX-78-2 First Gundam"))

        after = suit(test_db_session, "rx-78-2-first-gundam")
        redirect = test_db_session.get_one(MobileSuitSlugRedirectDB, "rx-78-2-gundam")
        assert after.id == before
        assert redirect.mobile_suit_id == before

    def test_lists_an_old_slug_a_redirect_claims_for_another_page(
        self, test_db_session: Session, load: Load, saved_xml: str
    ) -> None:
        """Neither the renamed suit nor the redirect target gets it."""
        load(saved_xml)
        xml = with_pages(
            redirect_page(90020, title="RX-78-2 Gundam", target="MS-06F Zaku II"),
            xml=renamed(old="RX-78-2 Gundam", new="RX-78-2 First Gundam"),
        )

        load(xml)

        assert test_db_session.get(MobileSuitSlugRedirectDB, "rx-78-2-gundam") is None
        assert (
            None,
            "redirect",
            IngestReviewReason.AMBIGUOUS_REDIRECT,
            "rx-78-2-gundam",
        ) in review_items(test_db_session)

    def test_keeps_a_stale_redirect_when_a_title_comes_back(
        self, test_db_session: Session, load: Load, saved_xml: str
    ) -> None:
        """D2 as amended: the current slug wins over the stale one."""
        load(saved_xml)
        load(renamed(old="RX-78-2 Gundam", new="RX-78-2 First Gundam"))

        load(saved_xml)

        served = MobileSuitFacade(db_session=fresh(test_db_session)).get_one_by_slug(
            "rx-78-2-gundam"
        )
        gundam = suit(test_db_session, "rx-78-2-gundam")
        old = test_db_session.get_one(MobileSuitSlugRedirectDB, "rx-78-2-first-gundam")
        assert (served.slug, served.name) == ("rx-78-2-gundam", "Gundam")
        assert old.mobile_suit_id == gundam.id
        assert (
            test_db_session.get(MobileSuitSlugRedirectDB, "rx-78-2-gundam") is not None
        )

    def test_keeps_and_counts_the_rows_of_a_page_gone_from_the_dump(
        self, test_db_session: Session, load: Load, saved_xml: str
    ) -> None:
        load(saved_xml)

        _, report = load(without_page("MS-09 Dom"))

        assert report.gone_suits == 1
        assert suit(test_db_session, "ms-09-dom").fandom_page_id == 2728

    def test_suffixes_a_slug_another_row_holds(
        self, test_db_session: Session, load: Load, saved_xml: str
    ) -> None:
        other = MobileSuitDBFactory(slug="ms-06f-zaku-ii", name="Zaku II")
        test_db_session.flush()

        load(saved_xml)

        assert suit(test_db_session, "ms-06f-zaku-ii-7305").fandom_page_id == 7305
        assert suit(test_db_session, "ms-06f-zaku-ii").id == other.id


class TestFailingPages:
    @pytest.fixture
    def failing_gundam_appearances(self, mocker: MockerFixture) -> Iterator[None]:
        """Fail the RX-78-2's page after its suit row and sheets."""
        fail_for(
            mocker,
            MobileSuitFacade,
            "create_or_update_appearance",
            when=lambda payload: (
                (payload["first_episode"], payload["last_episode"]) == (1, 43)
            ),
        )
        yield
        mocker.stopall()

    def test_rolls_back_a_failing_page_and_loads_the_rest(
        self,
        test_db_session: Session,
        load: Load,
        failing_gundam_appearances: None,
        saved_xml: str,
    ) -> None:
        """The page goes whole: no suit row is left without sheets."""
        stats, report = load(saved_xml)

        slugs = set(fresh(test_db_session).scalars(select(MobileSuitDB.slug)))
        sheets = test_db_session.scalars(select(SpecSheetDB.mobile_suit_id)).all()
        assert slugs == UNIT_SLUGS - {"rx-78-2-gundam"}
        assert suit(test_db_session, "rx-78-02-gundam").id in sheets
        assert stats.error_count == 1
        assert report.review_items[IngestReviewReason.PAGE_FAILED] == 1
        assert (2586, "page", IngestReviewReason.PAGE_FAILED, "RuntimeError") in (
            review_items(test_db_session)
        )

    def test_replaces_a_pages_review_items_on_the_next_load(
        self,
        test_db_session: Session,
        load: Load,
        mocker: MockerFixture,
        failing_gundam_appearances: None,
        saved_xml: str,
    ) -> None:
        load(saved_xml)
        mocker.stopall()

        stats, _ = load(saved_xml)

        reasons = {
            reason
            for page_id, _, reason, _ in review_items(test_db_session)
            if page_id == 2586
        }
        assert stats.error_count == 0
        assert reasons == {IngestReviewReason.UNRESOLVED_NAME}

    def test_keeps_a_pages_rows_when_only_its_lineage_fails(
        self,
        test_db_session: Session,
        load: Load,
        mocker: MockerFixture,
        saved_xml: str,
    ) -> None:
        """Lineage needs every suit written, so it commits after."""
        fail_for(
            mocker,
            MobileSuitFacade,
            "create_or_update_relation",
            when=lambda payload: (
                payload["relation_type"] is MobileSuitRelationType.VARIANT_OF
            ),
        )

        stats, _ = load(saved_xml)

        rick_dom = suit(test_db_session, "ms-09r-rick-dom")
        sheets = test_db_session.scalars(select(SpecSheetDB.mobile_suit_id)).all()
        assert rick_dom.id in sheets
        assert stats.error_count == 1
        assert not any(
            row[0] == "ms-09r-rick-dom" for row in relations(test_db_session)
        )
        assert (6648, "page", IngestReviewReason.PAGE_FAILED, "RuntimeError") in (
            review_items(test_db_session)
        )

    def test_leaves_out_a_suit_whose_row_fails(
        self,
        test_db_session: Session,
        load: Load,
        mocker: MockerFixture,
        saved_xml: str,
    ) -> None:
        fail_for(
            mocker,
            MobileSuitFacade,
            "create_or_update_by_page_id",
            when=lambda payload: payload["fandom_page_id"] == 2586,
        )

        stats, _ = load(saved_xml)

        assert "rx-78-2-gundam" not in set(
            fresh(test_db_session).scalars(select(MobileSuitDB.slug))
        )
        assert stats.error_count == 1
        assert (
            27439,
            "tabs",
            IngestReviewReason.UNRESOLVED_NAME,
            "RX-78-2 Gundam",
        ) in review_items(test_db_session)

    def test_lists_a_work_page_that_fails(
        self,
        test_db_session: Session,
        load: Load,
        mocker: MockerFixture,
        saved_xml: str,
    ) -> None:
        mocker.patch.object(
            WorkFacade,
            "create_or_update_short_name",
            autospec=True,
            side_effect=RuntimeError,
        )

        stats, _ = load(saved_xml)

        assert stats.error_count == 4
        assert count(test_db_session, WorkDB) == 0
        assert (10, "page", IngestReviewReason.PAGE_FAILED, "RuntimeError") in (
            review_items(test_db_session)
        )

    def test_lists_a_part_it_cannot_write(
        self,
        test_db_session: Session,
        load: Load,
        mocker: MockerFixture,
        saved_xml: str,
    ) -> None:
        fail_for(
            mocker,
            ArmamentFacade,
            "create_or_update_by_page_id",
            when=lambda payload: payload["fandom_page_id"] == 2405,
        )

        stats, _ = load(saved_xml)

        items = review_items(test_db_session)
        assert stats.error_count == 1
        assert (
            None,
            "armament",
            IngestReviewReason.PAGE_FAILED,
            "RuntimeError",
        ) in items
        assert test_db_session.scalars(
            select(IngestReviewItemDB.page_title).where(
                IngestReviewItemDB.reason == IngestReviewReason.PAGE_FAILED
            )
        ).all() == ["Beam Saber"]
        assert (
            2586,
            "armament",
            IngestReviewReason.UNMAPPED_TITLE,
            "Beam Saber",
        ) in items


class TestReviewItems:
    @pytest.mark.parametrize(
        ("length", "kept"),
        [(NOTE_MAX_LENGTH, True), (NOTE_MAX_LENGTH + 1, False)],
        ids=["at the limit", "one over"],
    )
    def test_keeps_a_note_up_to_the_length_limit(
        self, test_db_session: Session, load: Load, length: int, kept: bool
    ) -> None:
        note = "x" * length
        load(
            with_pages(
                unit_page(
                    90003,
                    title="MS-09X Test Dom",
                    fields=f"|handheldArmaments=Beam Saber~{note}",
                )
            )
        )

        notes = set(fresh(test_db_session).scalars(select(SpecSheetArmamentDB.note)))
        item = (90003, "armament", IngestReviewReason.NOTE_TOO_LONG, note)
        assert (note in notes) is kept
        assert (item in review_items(test_db_session)) is not kept

    def test_lists_what_it_could_not_load(
        self, test_db_session: Session, load: Load
    ) -> None:
        long_note = "x" * 201
        xml = with_pages(
            page_xml(
                page_id=90001,
                title="Sunborn",
                revisions=[
                    (1, "2026-01-01T00:00:00Z", "{{Infobox/Mobile Weapon|era=AD}}")
                ],
            ),
            unit_page(90002, title="侍ノ弐 Sengoku Astray Gundam", fields=""),
            unit_page(
                90003,
                title="MS-09X Test Dom",
                fields=f"|archetype=MS-09 Dom~C\n|handheldArmaments=Beam Saber~{long_note}",
            ),
            series_page(90004, title="Gundam Side A", fields="|shortname=GSA"),
            series_page(90005, title="Gundam Side B", fields="|shortname=GSA"),
            redirect_page(90006, title="Gundam", target="RX-78-2 Gundam"),
            redirect_page(90007, title="GUNDAM", target="RX-78-02 Gundam"),
            unit_page(90008, title="MS-09Y Era Dom", fields="|era=侍"),
        )

        xml = with_pages(
            series_page(90009, title="侍ノ弐 (Series)", fields="|media=Manga"),
            page_xml(
                page_id=90010,
                title="侍ノ刀",
                revisions=[(1, "2026-01-01T00:00:00Z", "A sword.")],
            ),
            unit_page(
                90011, title="MS-09Z Sword Dom", fields="|handheldArmaments=侍ノ刀"
            ),
            xml=xml,
        )

        stats, report = load(xml)

        items = review_items(test_db_session)
        assert {
            (90001, "type", IngestReviewReason.MISSING_REQUIRED, "Sunborn"),
            (
                90002,
                "title",
                IngestReviewReason.UNMAPPED_TITLE,
                "侍ノ弐 Sengoku Astray Gundam",
            ),
            (90003, "archetype", IngestReviewReason.COMPONENT_ARCHETYPE, "MS-09 Dom"),
            (90003, "armament", IngestReviewReason.NOTE_TOO_LONG, long_note),
            (None, "shortname", IngestReviewReason.DUPLICATE_SHORT_NAME, "GSA"),
            (None, "redirect", IngestReviewReason.AMBIGUOUS_REDIRECT, "GUNDAM"),
            (None, "redirect", IngestReviewReason.AMBIGUOUS_REDIRECT, "Gundam"),
            (None, "era", IngestReviewReason.UNMAPPED_TITLE, "侍"),
            (90009, "title", IngestReviewReason.UNMAPPED_TITLE, "侍ノ弐 (Series)"),
            (None, "armament", IngestReviewReason.UNMAPPED_TITLE, "侍ノ刀"),
            (90011, "armament", IngestReviewReason.UNMAPPED_TITLE, "侍ノ刀"),
        } <= items
        assert stats.error_count == 1
        assert report.review_items[IngestReviewReason.AMBIGUOUS_REDIRECT] == 2
        assert "GSA" not in set(
            test_db_session.scalars(select(WorkShortNameDB.short_name))
        )

    def test_writes_a_long_note_as_none(
        self, test_db_session: Session, load: Load
    ) -> None:
        load(
            with_pages(
                unit_page(
                    90003,
                    title="MS-09X Test Dom",
                    fields=f"|handheldArmaments=Beam Saber~{'x' * 201}",
                )
            )
        )

        listing = test_db_session.scalars(
            select(SpecSheetArmamentDB)
            .join(SpecSheetDB)
            .where(
                SpecSheetDB.mobile_suit_id
                == suit(test_db_session, "ms-09x-test-dom").id
            )
        ).one()
        assert listing.note is None


class TestEdgeCases:
    def test_merges_a_part_listed_twice_in_one_slot(
        self, test_db_session: Session, load: Load
    ) -> None:
        load(
            with_pages(
                unit_page(
                    90010,
                    title="MS-09X Test Dom",
                    fields="|handheldArmaments=2 x Beam Saber~left, 1 x Beam Saber~right,"
                    " Heat Saber, Heat Saber",
                )
            )
        )

        dom = suit(test_db_session, "ms-09x-test-dom")
        listings = {
            name: (row.quantity_min, row.quantity_max, row.note)
            for row, name in test_db_session.execute(
                select(SpecSheetArmamentDB, ArmamentDB.name)
                .join(ArmamentDB)
                .join(SpecSheetDB)
                .where(SpecSheetDB.mobile_suit_id == dom.id)
            )
        }
        assert listings == {
            "Beam Saber": (3, 3, "left; right"),
            "Heat Saber": (None, None, None),
        }

    def test_joins_an_unlinked_name_to_the_page_with_its_slug(
        self, test_db_session: Session, load: Load
    ) -> None:
        """``beam saber`` is no title, but its slug is Beam Saber's."""
        load(
            with_pages(
                unit_page(
                    90011,
                    title="MS-09X Test Dom",
                    fields="|handheldArmaments=beam saber",
                )
            )
        )

        assert (
            test_db_session.scalar(
                select(func.count()).where(ArmamentDB.slug.like("beam-saber%"))
            )
            == 1
        )

    def test_drops_episodes_the_table_would_refuse(
        self, test_db_session: Session, load: Load
    ) -> None:
        load(
            with_pages(
                unit_page(
                    90012,
                    title="MS-09X Test Dom",
                    fields="|series=Mobile Suit Gundam~~3",
                ),
                unit_page(
                    90013,
                    title="MS-09Y Test Dom",
                    fields="|series=Mobile Suit Gundam~5~2",
                ),
            )
        )

        episodes = {
            slug: (first, last)
            for slug, first, last in fresh(test_db_session).execute(
                select(
                    MobileSuitDB.slug,
                    MobileSuitAppearanceDB.first_episode,
                    MobileSuitAppearanceDB.last_episode,
                )
                .join(MobileSuitAppearanceDB)
                .where(MobileSuitDB.slug.like("ms-09_-test-dom"))
            )
        }
        assert episodes == {
            "ms-09x-test-dom": (None, None),
            "ms-09y-test-dom": (5, None),
        }

    def test_marks_the_debut(self, test_db_session: Session, load: Load) -> None:
        load_gquuuuuux(load)

        gquuuuuux = suit(test_db_session, "gqx-1-test-gundam")
        debuts = {
            title: is_debut
            for title, is_debut in test_db_session.execute(
                select(WorkDB.title, MobileSuitAppearanceDB.is_debut)
                .join(MobileSuitAppearanceDB)
                .where(MobileSuitAppearanceDB.mobile_suit_id == gquuuuuux.id)
            )
        }
        assert debuts == {"Mobile Suit Gundam": True, "Mobile Suit Gundam I": False}

    def test_nests_an_era_under_its_parent(
        self, test_db_session: Session, load: Load
    ) -> None:
        load_gquuuuuux(load)

        gquuuuuux = suit(test_db_session, "gqx-1-test-gundam")
        era = test_db_session.get_one(ContinuityDB, gquuuuuux.continuity_id)
        parent = test_db_session.get_one(ContinuityDB, era.parent_continuity_id)
        assert (era.slug, parent.slug) == ("universal-century-gq", "universal-century")

    def test_merges_eras_that_share_a_slug(
        self, test_db_session: Session, load: Load
    ) -> None:
        """Written once per load, so a re-load leaves the row alone."""
        xml = with_pages(
            unit_page(
                90016,
                title="RX-78TB-1 Test Gundam",
                fields="|era=Universal Century (Thunderbolt)",
            ),
            unit_page(
                90017,
                title="RX-78TB-2 Test Gundam",
                fields="|era=Universal Century (Thunderbolt)",
            ),
            unit_page(
                90018,
                title="RX-78TB-3 Test Gundam",
                fields="|era=Universal Century (thunderbolt!)",
            ),
        )
        load(xml)
        before = snapshot(test_db_session)

        load(xml)

        names = set(
            fresh(test_db_session).scalars(
                select(ContinuityDB.name).where(ContinuityDB.slug.like("%thunderbolt"))
            )
        )
        assert names == {"Universal Century (Thunderbolt)"}
        assert snapshot(test_db_session) == before

    def test_skips_a_self_link(self, test_db_session: Session, load: Load) -> None:
        """The page names itself as its main tab and its archetype."""
        load_self_linked_nu(load)

        assert "rx-93x-test-nu-gundam" not in {
            row[0] for row in relations(test_db_session)
        }

    def test_skips_a_repeated_work(self, test_db_session: Session, load: Load) -> None:
        """``MSG`` redirects to ``Mobile Suit Gundam``, named first."""
        load_self_linked_nu(load)

        test_suit = suit(test_db_session, "rx-93x-test-nu-gundam")
        assert (
            test_db_session.scalar(
                select(func.count()).where(
                    MobileSuitAppearanceDB.mobile_suit_id == test_suit.id
                )
            )
            == 1
        )
