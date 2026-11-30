"""Setup and cases shared by the spec sheet part junction tests."""

import uuid
from typing import Final

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from _factories.mobile_suit.db import MobileSuitDBFactory
from _factories.source.db import SourceDBFactory
from _factories.spec_sheet.db import SpecSheetDBFactory
from db.base_db import RootDB

SUIT_ID: Final = uuid.UUID("019a1984-0750-7142-aedd-75295bd10001")
SOURCE_ID: Final = uuid.UUID("019a1984-0750-7142-aedd-75295bd10002")
SHEET_ID: Final = uuid.UUID("019a1984-0750-7142-aedd-75295bd10003")

RANGES_FROM_ZERO: Final[tuple[dict[str, int], ...]] = (
    {"quantity_min": 0, "quantity_max": 2},
    {"quantity_min": 0, "quantity_max": 1},
)
"""Counts the armament and powerplant listings accept: ``0-2 x`` on
the wiki means up to two."""


def seed_sheet(test_db_session: Session) -> None:
    """Add the suit, source and sheet a part listing hangs from."""
    MobileSuitDBFactory(id=SUIT_ID)
    SourceDBFactory(id=SOURCE_ID)
    test_db_session.flush()
    SpecSheetDBFactory(id=SHEET_ID, mobile_suit_id=SUIT_ID, source_id=SOURCE_ID)


def row_count(test_db_session: Session, model: type[RootDB]) -> int:
    """Count a table's rows, as ``SELECT count(*)`` would."""
    return test_db_session.execute(select(func.count()).select_from(model)).scalar_one()


def invalid_quantities(table: str) -> list[tuple[dict[str, int], str]]:
    """Return each count a counted listing refuses, with its check.

    Shared by the armament and powerplant junctions, so the zero rule
    (``positive_unless_range``) is pinned once for both.
    """
    unless_range = f"ck_{table}_quantity_min_positive_unless_range"
    return [
        ({"quantity_min": 0}, unless_range),
        ({"quantity_min": 0, "quantity_max": 0}, unless_range),
        ({"quantity_min": -1, "quantity_max": 2}, unless_range),
        ({"quantity_min": 4, "quantity_max": 2}, f"ck_{table}_quantities_in_order"),
        ({"quantity_max": 2}, f"ck_{table}_quantity_max_needs_quantity_min"),
    ]
