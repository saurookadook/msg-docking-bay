"""Link a suit to its pilots, organizations and designers.

fandom-people-seed.md decisions 8 to 12. The links come from the unit
page, in its second pass, once every appearance is written:

- ``pilot`` names characters; ``manufacturer``, ``operator`` and
  ``developer`` name organizations in that role; ``mechdesigner`` names
  designers. A name whose page is of another kind is listed as
  ``unexpected_kind``, one with no page as ``unresolved_name``.
- A tag names a work, through the dump's short names or a work's
  title. A pair with any tag that holds gets one link per work, and
  its "work unknown" link is deleted: the one deletion a load makes.
  A pair with none gets one "work unknown" link, unless an earlier
  load left it a work-specific one.
- A tag holds only when both sides appear in its work, since the link
  table's composite keys need both appearances; otherwise it is listed
  as ``missing_appearance`` and the claim counts as untagged.
"""

import uuid
from collections import Counter
from functools import partial
from typing import TYPE_CHECKING, Any, Final, Protocol

from constants.catalog import IngestReviewReason, MobileSuitOrganizationRole
from ingest.loaders.fandom.context import LoadContext, PageKind, ReviewItem, item
from ingest.loaders.fandom.designers import designer_key
from ingest.parsers.fandom_infobox import (
    DESIGNER_FIELD,
    ORGANIZATION_FIELDS,
    PILOT_FIELD,
)
from models.mobile_suit_designer.facade import MobileSuitDesignerFacade
from models.mobile_suit_organization.facade import MobileSuitOrganizationFacade
from models.mobile_suit_pilot.facade import MobileSuitPilotFacade

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from ingest.loaders.fandom_pages import UnitPage
    from ingest.parsers.fandom_infobox import Claim

ORGANIZATION_FIELD_NAMES: Final = {
    role: field_name for field_name, role in ORGANIZATION_FIELDS.items()
}


class _LinkFacade(Protocol):
    """What the pilot and organization link facades share."""

    def create_or_update(self, *, payload: Mapping[str, Any]) -> object: ...

    def create_or_update_unknown_work(
        self, *, payload: Mapping[str, Any]
    ) -> object | None: ...


class LinkWriter:
    """Write each unit page's links, in its page's transaction."""

    def __init__(self, context: LoadContext) -> None:
        """Open the link facades, and index the works by short name."""
        self.context: LoadContext = context
        session = context.session
        self._pilots: MobileSuitPilotFacade = MobileSuitPilotFacade(db_session=session)
        self._organizations: MobileSuitOrganizationFacade = (
            MobileSuitOrganizationFacade(db_session=session)
        )
        self._designers: MobileSuitDesignerFacade = MobileSuitDesignerFacade(
            db_session=session
        )
        self._short_names: dict[str, int] = _short_names(context)

    def write_links(self, unit: UnitPage, items: list[ReviewItem]) -> None:
        """Write a written suit's links; list what cannot be linked."""
        self._write_pilots(unit, items)
        self._write_organizations(unit, items)
        self._write_designers(unit, items)

    def _write_pilots(self, unit: UnitPage, items: list[ReviewItem]) -> None:
        context = self.context
        suit_id = context.suit_ids[unit.page.page_id]
        source_id = context.source_ids[unit.page.page_id]
        works: dict[uuid.UUID, set[uuid.UUID]] = {}
        for claim in unit.infobox.pilots:
            character_id = self._linked_id(
                claim.name,
                kind=PageKind.CHARACTER,
                ids=context.character_ids,
                field_name=PILOT_FIELD,
                items=items,
            )
            if character_id is None:
                continue
            works.setdefault(character_id, set()).update(
                self._verified_works(
                    claim,
                    link_ids=(character_id, suit_id),
                    field=PILOT_FIELD,
                    items=items,
                )
            )
        for character_id, work_ids in works.items():
            self._write_rows(
                self._pilots,
                {"character_id": character_id, "mobile_suit_id": suit_id},
                work_ids,
                source_id=source_id,
                delete_unknown=partial(
                    self._pilots.delete_unknown_work,
                    character_id=character_id,
                    mobile_suit_id=suit_id,
                ),
            )

    def _write_organizations(self, unit: UnitPage, items: list[ReviewItem]) -> None:
        context = self.context
        suit_id = context.suit_ids[unit.page.page_id]
        source_id = context.source_ids[unit.page.page_id]
        works: dict[tuple[uuid.UUID, MobileSuitOrganizationRole], set[uuid.UUID]] = {}
        for role, claim in unit.infobox.organizations:
            organization_id = self._linked_id(
                claim.name,
                kind=PageKind.ORGANIZATION,
                ids=context.organization_ids,
                field_name=ORGANIZATION_FIELD_NAMES[role],
                items=items,
            )
            if organization_id is None:
                continue
            works.setdefault((organization_id, role), set()).update(
                self._verified_works(
                    claim,
                    link_ids=(organization_id, suit_id),
                    field=ORGANIZATION_FIELD_NAMES[role],
                    items=items,
                )
            )
        for (organization_id, role), work_ids in works.items():
            self._write_rows(
                self._organizations,
                {
                    "mobile_suit_id": suit_id,
                    "organization_id": organization_id,
                    "role": role,
                },
                work_ids,
                source_id=source_id,
                delete_unknown=partial(
                    self._organizations.delete_unknown_work,
                    mobile_suit_id=suit_id,
                    organization_id=organization_id,
                    role=role,
                ),
            )

    def _write_designers(self, unit: UnitPage, items: list[ReviewItem]) -> None:
        context = self.context
        suit_id = context.suit_ids[unit.page.page_id]
        source_id = context.source_ids[unit.page.page_id]
        designer_ids: dict[uuid.UUID, None] = {}
        for name in unit.infobox.designers:
            ref = context.scanned.resolve(name)
            if ref is not None and ref.page_id in context.page_kinds:
                items.append(
                    item(
                        IngestReviewReason.UNEXPECTED_KIND,
                        field_name=DESIGNER_FIELD,
                        value=name,
                    )
                )
                continue
            key = designer_key(ref, name)
            # NOTE: a designer with no ID was listed site-wide when its
            # row was written: no slug, or a write that failed.
            if (designer_id := context.designer_ids.get(key)) is not None:
                designer_ids[designer_id] = None
        for designer_id in designer_ids:
            self._designers.create_or_update(
                payload={
                    "mechanical_designer_id": designer_id,
                    "mobile_suit_id": suit_id,
                    "source_id": source_id,
                }
            )
            context.stats.rows_written += 1

    def _write_rows(
        self,
        facade: _LinkFacade,
        link: Mapping[str, object],
        work_ids: set[uuid.UUID],
        *,
        source_id: uuid.UUID,
        delete_unknown: Callable[[], int],
    ) -> None:
        """Write a link's rows: one per work, or one "work unknown".

        A link with works loses its "work unknown" row (decision 10).
        """
        if work_ids:
            delete_unknown()
            for work_id in sorted(work_ids):
                facade.create_or_update(
                    payload={**link, "source_id": source_id, "work_id": work_id}
                )
                self.context.stats.rows_written += 1
        elif facade.create_or_update_unknown_work(
            payload={**link, "source_id": source_id}
        ):
            self.context.stats.rows_written += 1

    def _linked_id(
        self,
        name: str,
        *,
        kind: PageKind,
        ids: Mapping[int, uuid.UUID],
        field_name: str,
        items: list[ReviewItem],
    ) -> uuid.UUID | None:
        """Return the written row a link names, listing a bad name.

        ``None`` too for a page of the right kind with no row: its own
        page's items say why.
        """
        page_id = self.context.page_of_kind(
            name, kind, field_name=field_name, items=items
        )
        return ids.get(page_id) if page_id is not None else None

    def _verified_works(
        self,
        claim: Claim,
        *,
        link_ids: tuple[uuid.UUID, uuid.UUID],
        field: str,
        items: list[ReviewItem],
    ) -> set[uuid.UUID]:
        """Return the works a claim's tags name that both rows are in.

        ``link_ids`` are the linked row's ID and the suit's. A tag with
        no work, or a work one of them has no appearance in, is listed
        in ``items`` and left out (decisions 9 and 11).
        """
        found: set[uuid.UUID] = set()
        for tag in claim.tags:
            work_id = self._work_id(tag)
            if work_id is None:
                items.append(
                    item(
                        IngestReviewReason.UNRESOLVED_NAME, field_name=field, value=tag
                    )
                )
            elif all(
                (row_id, work_id) in self.context.committed_appearances
                for row_id in link_ids
            ):
                found.add(work_id)
            else:
                items.append(
                    item(
                        IngestReviewReason.MISSING_APPEARANCE,
                        field_name=field,
                        value=tag,
                    )
                )
        return found

    def _work_id(self, tag: str) -> uuid.UUID | None:
        """Return the work a tag names: a short name, or a title."""
        page_id = self._short_names.get(tag)
        if page_id is not None:
            return self.context.work_ids.get(page_id)
        return self.context.work_id(tag)


def _short_names(context: LoadContext) -> dict[str, int]:
    """Return each work page by its short name, less the shared ones."""
    works = [
        (work.infobox.short_name, work.page.page_id)
        for work in context.scanned.works
        if work.infobox.short_name is not None
    ]
    counts = Counter(name for name, _ in works)
    return {name: page_id for name, page_id in works if counts[name] == 1}
