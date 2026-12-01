import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from _factories.character.db import CharacterDBFactory
from _factories.character_appearance.db import CharacterAppearanceDBFactory
from _factories.mobile_suit.db import MobileSuitDBFactory
from _factories.mobile_suit_appearance.db import MobileSuitAppearanceDBFactory
from _factories.mobile_suit_pilot.db import MobileSuitPilotDBFactory
from _factories.source.db import SourceDBFactory
from _factories.work.db import WorkDBFactory
from models.mobile_suit_pilot.db import MobileSuitPilotDB
from models.mobile_suit_pilot.facade import MobileSuitPilotFacade

MISSING_ID = uuid.UUID("019a1984-0750-7142-aedd-7529c1f000ff")


class TestMobileSuitPilotFacadeReads:
    def test_get_for_suit_with_no_pilots(self, test_db_session: Session) -> None:
        """An unknown suit has no pilots; the caller owns the 404."""
        assert (
            MobileSuitPilotFacade(db_session=test_db_session).get_for_suit(MISSING_ID)
            == []
        )

    def test_get_for_character_with_no_suits(self, test_db_session: Session) -> None:
        assert (
            MobileSuitPilotFacade(db_session=test_db_session).get_for_character(
                MISSING_ID
            )
            == []
        )

    def test_reads_both_ways(self, test_db_session: Session) -> None:
        amuro = CharacterDBFactory(name="Amuro Ray", slug="amuro-ray")
        rx_78_2_gundam = MobileSuitDBFactory(slug="rx-78-2-gundam")
        source = SourceDBFactory()
        test_db_session.flush()
        MobileSuitPilotDBFactory(
            character_id=amuro.id,
            mobile_suit_id=rx_78_2_gundam.id,
            source_id=source.id,
            work_id=None,
        )
        test_db_session.commit()
        facade = MobileSuitPilotFacade(db_session=test_db_session)

        [credit] = facade.get_for_suit(rx_78_2_gundam.id)
        [piloted] = facade.get_for_character(amuro.id)

        assert (credit.character.slug, credit.work) == ("amuro-ray", None)
        assert (piloted.mobile_suit.slug, piloted.work) == ("rx-78-2-gundam", None)


class TestMobileSuitPilotFacadeCreateOrUpdate:
    def test_with_no_work(self, test_db_session: Session) -> None:
        """A rerun finds the null-work pairing, not a second one."""
        amuro = CharacterDBFactory()
        rx_78_2_gundam = MobileSuitDBFactory()
        source, new_source = SourceDBFactory(), SourceDBFactory()
        test_db_session.commit()
        facade = MobileSuitPilotFacade(db_session=test_db_session)
        payload = {
            "character_id": amuro.id,
            "mobile_suit_id": rx_78_2_gundam.id,
            "source_id": source.id,
            "work_id": None,
        }

        first = facade.create_or_update(payload=payload)
        rerun = facade.create_or_update(payload={**payload, "source_id": new_source.id})

        assert rerun.id == first.id
        assert rerun.source_id == new_source.id


class TestMobileSuitPilotFacadeDeleteUnknownWork:
    def test_delete_unknown_work_deletes_only_the_pairs_row(
        self, test_db_session: Session
    ) -> None:
        amuro, sayla = CharacterDBFactory(), CharacterDBFactory()
        rx_78_2_gundam = MobileSuitDBFactory()
        source = SourceDBFactory()
        gundam = WorkDBFactory()
        test_db_session.flush()
        CharacterAppearanceDBFactory(
            character_id=amuro.id, source_id=source.id, work_id=gundam.id
        )
        MobileSuitAppearanceDBFactory(
            mobile_suit_id=rx_78_2_gundam.id, source_id=source.id, work_id=gundam.id
        )
        test_db_session.flush()
        pair = {"mobile_suit_id": rx_78_2_gundam.id, "source_id": source.id}
        MobileSuitPilotDBFactory(character_id=amuro.id, **pair)
        specific = MobileSuitPilotDBFactory(
            character_id=amuro.id, work_id=gundam.id, **pair
        )
        other_pair = MobileSuitPilotDBFactory(character_id=sayla.id, **pair)
        test_db_session.flush()

        deleted = MobileSuitPilotFacade(db_session=test_db_session).delete_unknown_work(
            character_id=amuro.id, mobile_suit_id=rx_78_2_gundam.id
        )

        left = test_db_session.scalars(
            select(MobileSuitPilotDB.id).order_by(MobileSuitPilotDB.id)
        ).all()
        assert deleted == 1
        assert sorted(left) == sorted([specific.id, other_pair.id])

    def test_delete_unknown_work_deletes_nothing_without_one(
        self, test_db_session: Session
    ) -> None:
        amuro = CharacterDBFactory()
        rx_78_2_gundam = MobileSuitDBFactory()
        test_db_session.flush()

        deleted = MobileSuitPilotFacade(db_session=test_db_session).delete_unknown_work(
            character_id=amuro.id, mobile_suit_id=rx_78_2_gundam.id
        )

        assert deleted == 0


class TestMobileSuitPilotFacadeCreateOrUpdateUnknownWork:
    def test_create_or_update_unknown_work_when_no_work_is_known(
        self, test_db_session: Session
    ) -> None:
        amuro = CharacterDBFactory()
        rx_78_2_gundam = MobileSuitDBFactory()
        source = SourceDBFactory()
        test_db_session.flush()

        written = MobileSuitPilotFacade(
            db_session=test_db_session
        ).create_or_update_unknown_work(
            payload={
                "character_id": amuro.id,
                "mobile_suit_id": rx_78_2_gundam.id,
                "source_id": source.id,
            }
        )

        assert written is not None
        assert written.work_id is None

    def test_create_or_update_unknown_work_when_a_work_is_known(
        self, test_db_session: Session
    ) -> None:
        amuro = CharacterDBFactory()
        rx_78_2_gundam = MobileSuitDBFactory()
        source = SourceDBFactory()
        gundam = WorkDBFactory()
        test_db_session.flush()
        CharacterAppearanceDBFactory(
            character_id=amuro.id, source_id=source.id, work_id=gundam.id
        )
        MobileSuitAppearanceDBFactory(
            mobile_suit_id=rx_78_2_gundam.id, source_id=source.id, work_id=gundam.id
        )
        test_db_session.flush()
        specific = MobileSuitPilotDBFactory(
            character_id=amuro.id,
            mobile_suit_id=rx_78_2_gundam.id,
            source_id=source.id,
            work_id=gundam.id,
        )
        test_db_session.flush()

        written = MobileSuitPilotFacade(
            db_session=test_db_session
        ).create_or_update_unknown_work(
            payload={
                "character_id": amuro.id,
                "mobile_suit_id": rx_78_2_gundam.id,
                "source_id": source.id,
            }
        )

        left = test_db_session.scalars(select(MobileSuitPilotDB.id)).all()
        assert written is None
        assert left == [specific.id]
