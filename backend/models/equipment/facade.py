"""Data access for ``equipment`` (SQLA-16)."""

from collections.abc import Mapping
from typing import Any

from models.base.facade import BaseFacade, SlugKey
from models.equipment.db import EquipmentDB
from models.equipment.entity import EquipmentEntity


class EquipmentFacade(BaseFacade):
    """Write equipment; sheets read them through their listings."""

    def create_or_update(self, *, payload: Mapping[str, Any]) -> EquipmentEntity:
        """Upsert an item of equipment on its slug (SQLA-25)."""
        part = self._upsert(EquipmentDB, payload=payload, conflict_columns=["slug"])
        return EquipmentEntity.model_validate(part)

    def create_or_update_by_page_id(
        self, *, payload: Mapping[str, Any]
    ) -> EquipmentEntity:
        """Upsert on the Gundam Wiki page ID (D2, SQLA-25).

        A renamed page updates its row in place, slug and all.

        Raises:
            ValueError: The payload has no ``fandom_page_id``, or a
                key that is not a column (SQLA-26).
        """
        row = self._upsert_by_page_id(EquipmentDB, payload=payload)
        return EquipmentEntity.model_validate(row)

    def get_slug_keys(self) -> list[SlugKey]:
        """Return each row's ID, page ID and slug, by slug (D2)."""
        return self._get_slug_keys(
            EquipmentDB.id, EquipmentDB.fandom_page_id, EquipmentDB.slug
        )
