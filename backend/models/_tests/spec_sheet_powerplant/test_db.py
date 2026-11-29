import uuid
from datetime import datetime
from typing import Any

import pytest
from sqlalchemy import Table, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from _factories.powerplant.db import PowerplantDBFactory
from _factories.spec_sheet_powerplant.db import SpecSheetPowerplantDBFactory
from db.base_db import BaseDB
from models._tests.integrity import violated_constraint
from models._tests.spec_sheet_parts import SHEET_ID, row_count, seed_sheet
from models.powerplant.db import PowerplantDB
from models.spec_sheet.db import SpecSheetDB
from models.spec_sheet_powerplant.db import SpecSheetPowerplantDB

PART_ID = uuid.UUID("019a1984-0750-7142-aedd-75295c000011")
MISSING_ID = uuid.UUID("019a1984-0750-7142-aedd-75295c0000ff")


@pytest.fixture
def sheet_and_powerplant(test_db_session: Session) -> None:
    seed_sheet(test_db_session)
    PowerplantDBFactory(id=PART_ID, name="Minovsky Ultracompact Fusion Reactor")
    test_db_session.commit()


def listing(**overrides: Any) -> None:
    SpecSheetPowerplantDBFactory(
        **{"powerplant_id": PART_ID, "spec_sheet_id": SHEET_ID, **overrides}
    )


class TestSpecSheetPowerplantDBTable:
    def test_has_the_listing_as_its_primary_key_and_no_surrogate_id(self) -> None:
        """A junction table's key is what it joins (RDB-2, RDB-11)."""
        table: Table = BaseDB.metadata.tables["spec_sheet_powerplants"]

        assert "id" not in table.c
        assert [c.name for c in table.primary_key] == ["powerplant_id", "spec_sheet_id"]
        assert "updated_at" not in table.c

    def test_has_no_source_id(self) -> None:
        """The sheet's source covers the parts it lists (Phase 1)."""
        assert "source_id" not in BaseDB.metadata.tables["spec_sheet_powerplants"].c


@pytest.mark.usefixtures("sheet_and_powerplant")
class TestSpecSheetPowerplantDB:
    def test_round_trips_every_column(
        self, test_db_session: Session, mock_utcnow: datetime
    ) -> None:
        listing(quantity_max=4, quantity_min=2, note="as written in the infobox")
        test_db_session.commit()
        test_db_session.expunge_all()

        row = test_db_session.execute(select(SpecSheetPowerplantDB)).scalar_one()

        assert row.powerplant_id == PART_ID
        assert row.note == "as written in the infobox"
        assert row.quantity_max == 4
        assert row.quantity_min == 2
        assert row.spec_sheet_id == SHEET_ID
        assert row.created_at == mock_utcnow

    def test_deletes_the_listing_when_the_sheet_is_deleted(
        self, test_db_session: Session
    ) -> None:
        listing()
        test_db_session.commit()

        test_db_session.delete(test_db_session.get_one(SpecSheetDB, SHEET_ID))
        test_db_session.commit()

        assert row_count(test_db_session, SpecSheetPowerplantDB) == 0


@pytest.mark.usefixtures("sheet_and_powerplant")
class TestSpecSheetPowerplantDBConstraints:
    def test_rejects_a_duplicate_listing(self, test_db_session: Session) -> None:
        listing()
        test_db_session.commit()
        test_db_session.expunge_all()
        listing()

        with pytest.raises(IntegrityError) as exc_info:
            test_db_session.flush()

        assert violated_constraint(exc_info.value) == (
            "23505",
            "spec_sheet_powerplants_pkey",
        )

    def test_rejects_an_empty_note(self, test_db_session: Session) -> None:
        listing(note="")

        with pytest.raises(IntegrityError) as exc_info:
            test_db_session.flush()

        assert violated_constraint(exc_info.value) == (
            "23514",
            "ck_spec_sheet_powerplants_note_not_empty",
        )

    @pytest.mark.parametrize(
        "overrides",
        [{"quantity_min": 2}, {"quantity_min": 2, "quantity_max": 2}],
    )
    def test_accepts_an_exact_quantity(
        self, test_db_session: Session, overrides: dict[str, Any]
    ) -> None:
        listing(**overrides)

        test_db_session.flush()

    @pytest.mark.parametrize(
        "overrides",
        [
            {"quantity_min": 0, "quantity_max": 2},
            {"quantity_min": 0, "quantity_max": 1},
        ],
    )
    def test_accepts_a_range_from_zero(
        self, test_db_session: Session, overrides: dict[str, Any]
    ) -> None:
        """``0-2 x`` on the wiki: up to two."""
        listing(**overrides)

        test_db_session.flush()

    @pytest.mark.parametrize(
        "overrides, constraint",
        [
            (
                {"quantity_min": 0},
                "ck_spec_sheet_powerplants_quantity_min_positive_unless_range",
            ),
            (
                {"quantity_min": 0, "quantity_max": 0},
                "ck_spec_sheet_powerplants_quantity_min_positive_unless_range",
            ),
            (
                {"quantity_min": -1, "quantity_max": 2},
                "ck_spec_sheet_powerplants_quantity_min_positive_unless_range",
            ),
            (
                {"quantity_min": 4, "quantity_max": 2},
                "ck_spec_sheet_powerplants_quantities_in_order",
            ),
            (
                {"quantity_max": 2},
                "ck_spec_sheet_powerplants_quantity_max_needs_quantity_min",
            ),
        ],
    )
    def test_rejects_an_invalid_quantity(
        self, test_db_session: Session, overrides: dict[str, Any], constraint: str
    ) -> None:
        listing(**overrides)

        with pytest.raises(IntegrityError) as exc_info:
            test_db_session.flush()

        assert violated_constraint(exc_info.value) == ("23514", constraint)

    @pytest.mark.parametrize(
        "column, constraint",
        [
            ("powerplant_id", "spec_sheet_powerplants_powerplant_id_fkey"),
            ("spec_sheet_id", "spec_sheet_powerplants_spec_sheet_id_fkey"),
        ],
    )
    def test_rejects_a_missing_reference(
        self, test_db_session: Session, column: str, constraint: str
    ) -> None:
        listing(**{column: MISSING_ID})

        with pytest.raises(IntegrityError) as exc_info:
            test_db_session.flush()

        assert violated_constraint(exc_info.value) == ("23503", constraint)

    def test_blocks_deleting_a_powerplant_a_sheet_still_lists(
        self, test_db_session: Session
    ) -> None:
        """RESTRICT: a listed part cannot vanish from under a sheet."""
        listing()
        test_db_session.commit()

        test_db_session.delete(test_db_session.get_one(PowerplantDB, PART_ID))
        with pytest.raises(IntegrityError) as exc_info:
            test_db_session.flush()

        # 23001 is restrict_violation; a missing key is 23503.
        assert violated_constraint(exc_info.value) == (
            "23001",
            "spec_sheet_powerplants_powerplant_id_fkey",
        )
