"""Data access for ``powerplants`` (SQLA-16)."""

from collections.abc import Mapping
from typing import Any

from models.base.facade import BaseFacade, SlugKey
from models.powerplant.db import PowerplantDB
from models.powerplant.entity import PowerplantEntity


class PowerplantFacade(BaseFacade):
    """Write powerplants; sheets read them through their listings."""

    def create_or_update(self, *, payload: Mapping[str, Any]) -> PowerplantEntity:
        """Upsert a powerplant on its slug (SQLA-25)."""
        part = self._upsert(PowerplantDB, payload=payload, conflict_columns=["slug"])
        return PowerplantEntity.model_validate(part)

    def create_or_update_by_page_id(
        self, *, payload: Mapping[str, Any]
    ) -> PowerplantEntity:
        """Upsert on the Gundam Wiki page ID (D2, SQLA-25).

        A renamed page updates its row in place, slug and all.

        Raises:
            ValueError: The payload has no ``fandom_page_id``, or a
                key that is not a column (SQLA-26).
        """
        row = self._upsert_by_page_id(PowerplantDB, payload=payload)
        return PowerplantEntity.model_validate(row)

    def get_slug_keys(self) -> list[SlugKey]:
        """Return each row's ID, page ID and slug, by slug (D2)."""
        return self._get_slug_keys(
            PowerplantDB.id, PowerplantDB.fandom_page_id, PowerplantDB.slug
        )
