"""The page-ID upserts and slug keys every loaded entity's facade has.

One table of cases rather than nine copies: each facade forwards to the
same ``BaseFacade`` helpers, so the cases check the wiring per entity.
"""

import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final, Protocol

import pytest
from sqlalchemy.orm import Session

from _factories.armament.db import ArmamentDBFactory
from _factories.character.db import CharacterDBFactory
from _factories.equipment.db import EquipmentDBFactory
from _factories.material.db import MaterialDBFactory
from _factories.mechanical_designer.db import MechanicalDesignerDBFactory
from _factories.mobile_suit.db import MobileSuitDBFactory
from _factories.organization.db import OrganizationDBFactory
from _factories.powerplant.db import PowerplantDBFactory
from _factories.work.db import WorkDBFactory
from constants.catalog import UnitType, WorkType
from models.armament.facade import ArmamentFacade
from models.base.facade import SlugKey
from models.character.facade import CharacterFacade
from models.equipment.facade import EquipmentFacade
from models.material.facade import MaterialFacade
from models.mechanical_designer.facade import MechanicalDesignerFacade
from models.mobile_suit.facade import MobileSuitFacade
from models.organization.facade import OrganizationFacade
from models.powerplant.facade import PowerplantFacade
from models.work.facade import WorkFacade


class Written(Protocol):
    """What every written entity has, for the assertions."""

    @property
    def id(self) -> uuid.UUID: ...
    @property
    def slug(self) -> str: ...
    @property
    def updated_at(self) -> datetime: ...


class PageIdFacade(Protocol):
    """The two methods under test, on any of the nine facades."""

    def create_or_update_by_page_id(self, *, payload: Mapping[str, Any]) -> Written: ...
    def get_slug_keys(self) -> list[SlugKey]: ...


@dataclass(frozen=True)
class Case:
    facade: Callable[..., PageIdFacade]
    factory: Callable[..., Any]
    named: tuple[str, ...]
    """The columns that hold a row's name."""
    fixed: Mapping[str, Any] = field(default_factory=dict[str, Any])
    """The other non-key columns a row needs, the same on every row."""

    def payload(self, name: str) -> dict[str, Any]:
        """Return the non-key columns of a row named ``name``."""
        return {**dict.fromkeys(self.named, name), **self.fixed}


PAGE_NAMED: Final = ("fandom_page_title", "name")
"""Parts, people and organizations keep their page's title too."""

CASES: dict[str, Case] = {
    "mobile suit": Case(
        MobileSuitFacade, MobileSuitDBFactory, ("name",), {"unit_type": UnitType.SUIT}
    ),
    "work": Case(
        WorkFacade, WorkDBFactory, ("title",), {"work_type": WorkType.TV_SERIES}
    ),
    "armament": Case(ArmamentFacade, ArmamentDBFactory, PAGE_NAMED),
    "equipment": Case(EquipmentFacade, EquipmentDBFactory, PAGE_NAMED),
    "material": Case(MaterialFacade, MaterialDBFactory, PAGE_NAMED),
    "powerplant": Case(PowerplantFacade, PowerplantDBFactory, PAGE_NAMED),
    "character": Case(CharacterFacade, CharacterDBFactory, PAGE_NAMED),
    "organization": Case(OrganizationFacade, OrganizationDBFactory, PAGE_NAMED),
    "mechanical designer": Case(
        MechanicalDesignerFacade, MechanicalDesignerDBFactory, PAGE_NAMED
    ),
}


@pytest.fixture(params=list(CASES), ids=list(CASES))
def case(request: pytest.FixtureRequest) -> Case:
    return CASES[request.param]


class TestCreateOrUpdateByPageId:
    def test_create_or_update_by_page_id_inserts_a_new_page(
        self, test_db_session: Session, case: Case
    ) -> None:
        facade = case.facade(db_session=test_db_session)

        row = facade.create_or_update_by_page_id(
            payload={**case.payload("Gundam"), "fandom_page_id": 2586, "slug": "gundam"}
        )

        assert row.slug == "gundam"
        assert facade.get_slug_keys() == [SlugKey(row.id, 2586, "gundam")]

    def test_create_or_update_by_page_id_updates_a_renamed_page(
        self, test_db_session: Session, mock_utcnow: datetime, case: Case
    ) -> None:
        existing = case.factory(
            **case.payload("Gundam"), fandom_page_id=2586, slug="gundam"
        )
        test_db_session.commit()

        row = case.facade(db_session=test_db_session).create_or_update_by_page_id(
            payload={
                **case.payload("RX-78-2 Gundam"),
                "fandom_page_id": 2586,
                "slug": "rx-78-2-gundam",
            }
        )

        assert row.id == existing.id
        assert row.slug == "rx-78-2-gundam"
        assert row.updated_at != mock_utcnow

    def test_create_or_update_by_page_id_leaves_an_unchanged_page(
        self, test_db_session: Session, mock_utcnow: datetime, case: Case
    ) -> None:
        """A re-load must not make every row look updated (D5)."""
        payload = {**case.payload("Gundam"), "fandom_page_id": 2586, "slug": "gundam"}
        existing = case.factory(**payload)
        test_db_session.commit()

        row = case.facade(db_session=test_db_session).create_or_update_by_page_id(
            payload=payload
        )

        assert row.id == existing.id
        assert row.updated_at == mock_utcnow

    @pytest.mark.parametrize("payload", [{}, {"fandom_page_id": None}])
    def test_create_or_update_by_page_id_rejects_no_page_id(
        self, test_db_session: Session, case: Case, payload: dict[str, Any]
    ) -> None:
        facade = case.facade(db_session=test_db_session)

        with pytest.raises(ValueError, match="non-null fandom_page_id"):
            facade.create_or_update_by_page_id(
                payload={**case.payload("Gundam"), "slug": "gundam", **payload}
            )


class TestGetSlugKeys:
    def test_get_slug_keys_lists_every_row_by_slug(
        self, test_db_session: Session, case: Case
    ) -> None:
        zaku = case.factory(**case.payload("Zaku"), fandom_page_id=7305, slug="zaku")
        pageless = case.factory(**case.payload("Beam Saber"), slug="beam-saber")
        test_db_session.flush()

        keys = case.facade(db_session=test_db_session).get_slug_keys()

        assert keys == [
            SlugKey(pageless.id, pageless.fandom_page_id, "beam-saber"),
            SlugKey(zaku.id, 7305, "zaku"),
        ]

    def test_get_slug_keys_is_empty_for_an_empty_table(
        self, test_db_session: Session, case: Case
    ) -> None:
        assert case.facade(db_session=test_db_session).get_slug_keys() == []
