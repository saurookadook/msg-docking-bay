"""Data access for ``materials`` (SQLA-16)."""

from collections.abc import Mapping
from typing import Any

from models.base.facade import BaseFacade, SlugKey
from models.material.db import MaterialDB
from models.material.entity import MaterialEntity


class MaterialFacade(BaseFacade):
    """Write materials; sheets read them through their listings."""

    def create_or_update(self, *, payload: Mapping[str, Any]) -> MaterialEntity:
        """Upsert a material on its slug (SQLA-25)."""
        part = self._upsert(MaterialDB, payload=payload, conflict_columns=["slug"])
        return MaterialEntity.model_validate(part)

    def create_or_update_by_page_id(
        self, *, payload: Mapping[str, Any]
    ) -> MaterialEntity:
        """Upsert on the Gundam Wiki page ID (D2, SQLA-25).

        A renamed page updates its row in place, slug and all.

        Raises:
            ValueError: The payload has no ``fandom_page_id``, or a
                key that is not a column (SQLA-26).
        """
        row = self._upsert_by_page_id(MaterialDB, payload=payload)
        return MaterialEntity.model_validate(row)

    def get_slug_keys(self) -> list[SlugKey]:
        """Return each row's ID, page ID and slug, by slug (D2)."""
        return self._get_slug_keys(
            MaterialDB.id, MaterialDB.fandom_page_id, MaterialDB.slug
        )
