"""Data access for ``armaments`` (SQLA-16)."""

from collections.abc import Mapping
from typing import Any

from models.armament.db import ArmamentDB
from models.armament.entity import ArmamentEntity
from models.base.facade import BaseFacade, SlugKey


class ArmamentFacade(BaseFacade):
    """Write armaments; sheets read them through their listings."""

    def create_or_update(self, *, payload: Mapping[str, Any]) -> ArmamentEntity:
        """Upsert an armament on its slug (SQLA-25)."""
        part = self._upsert(ArmamentDB, payload=payload, conflict_columns=["slug"])
        return ArmamentEntity.model_validate(part)

    def create_or_update_by_page_id(
        self, *, payload: Mapping[str, Any]
    ) -> ArmamentEntity:
        """Upsert on the Gundam Wiki page ID (D2, SQLA-25).

        A renamed page updates its row in place, slug and all.

        Raises:
            ValueError: The payload has no ``fandom_page_id``, or a
                key that is not a column (SQLA-26).
        """
        row = self._upsert_by_page_id(ArmamentDB, payload=payload)
        return ArmamentEntity.model_validate(row)

    def get_slug_keys(self) -> list[SlugKey]:
        """Return each row's ID, page ID and slug, by slug (D2)."""
        return self._get_slug_keys(
            ArmamentDB.id, ArmamentDB.fandom_page_id, ArmamentDB.slug
        )
