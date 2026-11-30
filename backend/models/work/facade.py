"""Data access for ``works`` (SQLA-16)."""

import uuid
from collections.abc import Mapping
from typing import Any, Final

from sqlalchemy import ColumnElement, SQLColumnExpression, case, func, or_, select
from sqlalchemy.orm import aliased, joinedload

from constants.catalog import WorkType
from models.base.facade import BaseFacade, SlugColumns, SlugKey
from models.base.page import Page
from models.continuity.db import ContinuityDB
from models.source.entity import SourceCitationEntity
from models.work.db import WorkDB
from models.work.entity import (
    RelatedWorkEntity,
    WorkCardEntity,
    WorkDetailEntity,
    WorkEntity,
    WorkRefEntity,
)
from models.work_relation.db import WorkRelationDB
from models.work_relation.entity import WorkRelationEntity
from models.work_short_name.db import WorkShortNameDB
from models.work_short_name.entity import WorkShortNameEntity
from models.work_slug_redirect.db import WorkSlugRedirectDB
from models.work_slug_redirect.entity import WorkSlugRedirectEntity

_SLUG_COLUMNS: Final = SlugColumns(
    WorkDB.slug, WorkDB.id, WorkSlugRedirectDB.old_slug, WorkSlugRedirectDB.work_id
)


class WorkFacade(BaseFacade):
    """Read and write works, their relations, and their old slugs."""

    class NotFoundError(Exception):
        """No work has the slug, as a current or an old one."""

    def get_page(
        self,
        *,
        continuity_slug: str | None = None,
        work_type: WorkType | None = None,
        q: str | None = None,
        limit: int,
        offset: int,
    ) -> Page[WorkCardEntity]:
        """Return one page of works, first released first (D3).

        Works with no known date come last. ``q`` matches the normalized
        slug and title, prefix matches first (D8). Filters match current
        slugs only: an unknown continuity gives an empty page, not an
        error.
        """
        filters: list[ColumnElement[bool]] = []
        if continuity_slug is not None:
            filters.append(
                WorkDB.continuity_id.in_(
                    select(ContinuityDB.id).where(ContinuityDB.slug == continuity_slug)
                )
            )
        if work_type is not None:
            filters.append(WorkDB.work_type == work_type)
        order: list[ColumnElement[Any]] = []
        search = self._search_clauses(q, (WorkDB.slug, WorkDB.title))
        if search is not None:
            filters.append(search.filter)
            order.append(search.rank)

        works = self.db_session.scalars(
            select(WorkDB)
            .options(joinedload(WorkDB.continuity))
            .where(*filters)
            .order_by(
                *order,
                WorkDB.start_date.asc().nulls_last(),
                WorkDB.title,
                WorkDB.id,
            )
            .limit(limit)
            .offset(offset)
        ).all()
        total = self.db_session.execute(
            select(func.count()).select_from(WorkDB).where(*filters)
        ).scalar_one()
        return Page[WorkCardEntity](
            items=[WorkCardEntity.model_validate(work) for work in works], total=total
        )

    def get_id_by_slug(self, slug: str) -> uuid.UUID:
        """Return the ID of the work with this current or old slug (D2).

        Raises:
            WorkFacade.NotFoundError: when neither matches.
        """
        return self._first_by_slug(
            select(WorkDB.id),
            slug,
            columns=_SLUG_COLUMNS,
            not_found=WorkFacade.NotFoundError,
            record="Work",
        )

    def get_one_by_slug(self, slug: str) -> WorkDetailEntity:
        """Return a work, with its parent and relations, by any slug.

        An old slug finds the renamed work, whose ``slug`` field then
        holds the current one (D2). Two queries, however many relations.

        Raises:
            WorkFacade.NotFoundError: when no work has the slug.
        """
        work = self._first_by_slug(
            select(WorkDB).options(
                joinedload(WorkDB.continuity), joinedload(WorkDB.parent_work)
            ),
            slug,
            columns=_SLUG_COLUMNS,
            not_found=WorkFacade.NotFoundError,
            record="Work",
        )

        card = WorkCardEntity.model_validate(work)
        parent = work.parent_work
        return WorkDetailEntity.model_validate(
            {
                **card.model_dump(),
                "parent_work": None
                if parent is None
                else WorkRefEntity.model_validate(parent),
                "relations": self._get_relations(work.id),
            }
        )

    def create_or_update(self, *, payload: Mapping[str, Any]) -> WorkEntity:
        """Upsert a work on its slug (SQLA-25)."""
        work = self._upsert(WorkDB, payload=payload, conflict_columns=["slug"])
        return WorkEntity.model_validate(work)

    def create_or_update_by_page_id(self, *, payload: Mapping[str, Any]) -> WorkEntity:
        """Upsert on the Gundam Wiki page ID (D2, SQLA-25).

        A renamed page updates its row in place, slug and all.

        Raises:
            ValueError: The payload has no ``fandom_page_id``, or a
                key that is not a column (SQLA-26).
        """
        row = self._upsert_by_page_id(WorkDB, payload=payload)
        return WorkEntity.model_validate(row)

    def get_slug_keys(self) -> list[SlugKey]:
        """Return each row's ID, page ID and slug, by slug (D2)."""
        return self._get_slug_keys(WorkDB.id, WorkDB.fandom_page_id, WorkDB.slug)

    def create_or_update_relation(
        self, *, payload: Mapping[str, Any]
    ) -> WorkRelationEntity:
        """Upsert a relation on its edge, updating only its source."""
        relation = self._upsert(
            WorkRelationDB,
            payload=payload,
            conflict_columns=["from_work_id", "relation_type", "to_work_id"],
        )
        return WorkRelationEntity.model_validate(relation)

    def create_or_update_short_name(
        self, *, payload: Mapping[str, Any]
    ) -> WorkShortNameEntity:
        """Upsert a short name on its text, pointing it at a work.

        A short name names one work (``work_short_names``), so a rerun
        that finds it on another work's page repoints it.
        """
        short_name = self._upsert(
            WorkShortNameDB, payload=payload, conflict_columns=["short_name"]
        )
        return WorkShortNameEntity.model_validate(short_name)

    def create_or_update_slug_redirect(
        self, *, payload: Mapping[str, Any]
    ) -> WorkSlugRedirectEntity:
        """Upsert an old slug, pointing it at a work (D2)."""
        return self._upsert_slug_redirect(
            WorkSlugRedirectDB, WorkSlugRedirectEntity, payload=payload
        )

    @staticmethod
    def released_first(
        work_id: SQLColumnExpression[uuid.UUID | None],
    ) -> tuple[SQLColumnExpression[Any], ...]:
        """Order links by their work, first released first.

        For a select that outer-joins ``WorkDB`` on ``work_id``: links
        with no recorded work come last, then works with no date. The
        caller adds its own unique tiebreaker (RDB-22).
        """
        return (
            work_id.is_(None),
            WorkDB.start_date.asc().nulls_last(),
            WorkDB.title,
        )

    def _get_relations(self, work_id: uuid.UUID) -> list[RelatedWorkEntity]:
        """Return every edge that touches the work, from its side (D5).

        Ordered by type, then direction, then the other work's title.
        """
        other = aliased(WorkDB)
        is_outgoing = WorkRelationDB.from_work_id == work_id
        direction = case((is_outgoing, "outgoing"), else_="incoming").label("direction")
        other_id = case(
            (is_outgoing, WorkRelationDB.to_work_id), else_=WorkRelationDB.from_work_id
        )
        rows = self.db_session.execute(
            select(WorkRelationDB, other, direction)
            .join(other, other.id == other_id)
            .where(or_(is_outgoing, WorkRelationDB.to_work_id == work_id))
            .options(joinedload(WorkRelationDB.source), joinedload(other.continuity))
            .order_by(WorkRelationDB.relation_type, direction, other.title, other.slug)
        ).all()
        return [
            RelatedWorkEntity.model_validate(
                {
                    "created_at": relation.created_at,
                    "direction": row_direction,
                    "relation_type": relation.relation_type,
                    "source": SourceCitationEntity.model_validate(relation.source),
                    "work": WorkCardEntity.model_validate(other_work),
                }
            )
            for relation, other_work, row_direction in rows
        ]
