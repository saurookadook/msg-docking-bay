"""Write suits from unit pages, with everything that hangs from them.

That is their sheets, listings, appearances, lineage, old slugs
(fandom-dump-seed.md decisions 8 to 13) and links to people
(fandom-people-seed.md decisions 8 to 12).

Each page is written twice. The first pass writes it whole, its suit
row with everything that hangs from it, or rolls it all back. The
second writes its lineage, which can name any suit once all are
written, and its links, whose works need every appearance written;
then its review items, found in both passes.
"""

from typing import TYPE_CHECKING, Any

from constants.catalog import IngestReviewReason, MobileSuitRelationType
from ingest.loaders.fandom.context import LoadContext, ReviewItem, item
from ingest.loaders.fandom.links import LinkWriter
from ingest.parsers.fandom_infobox import Lineage
from models.mobile_suit.facade import MobileSuitFacade
from models.spec_sheet.entity import SPEC_SHEET_FIELDS

if TYPE_CHECKING:
    import uuid
    from collections.abc import Mapping, Sequence

    from ingest.loaders.fandom.parts import PartWriter
    from ingest.loaders.fandom_pages import UnitPage
    from ingest.slugs import SlugPlan
    from models.base.facade import SlugKey


class SuitWriter:
    """Write the dump's unit pages in two passes."""

    def __init__(self, context: LoadContext, *, parts: PartWriter) -> None:
        """Write through the load's session, listing ``parts``' rows."""
        self.context: LoadContext = context
        self.parts: PartWriter = parts
        self._suits: MobileSuitFacade = MobileSuitFacade(db_session=context.session)
        self._links: LinkWriter = LinkWriter(context)

    def write_suits(
        self,
        *,
        plan: SlugPlan,
        keys: Sequence[SlugKey],
        redirects: Mapping[int, Sequence[str]],
    ) -> None:
        """Write every unit page, each committed on its own.

        A page that fails is rolled back and listed (decision 16).
        """
        context = self.context
        context.suit_ids = {
            key.fandom_page_id: key.id for key in keys if key.fandom_page_id
        }
        written: dict[int, tuple[UnitPage, list[ReviewItem]]] = {}
        for unit, slug in context.slugged(context.scanned.units, plan):
            page = unit.page
            before = context.suit_ids.get(page.page_id)
            items: list[ReviewItem] = []
            try:
                work_ids = self._write_page(
                    unit, slug=slug, redirects=redirects, items=items
                )
                context.session.commit()
            except Exception as exc:  # noqa: BLE001 - a batch boundary (PY-23)
                context.fail(page, exc)
                # A new row was rolled back with its page; an existing
                # one keeps its ID, so lineage can still name it.
                if before is None:
                    context.suit_ids.pop(page.page_id, None)
                continue
            written[page.page_id] = (unit, items)
            suit_id = context.suit_ids[page.page_id]
            context.committed_appearances.update(
                (suit_id, work_id) for work_id in work_ids
            )
        for unit, items in written.values():
            try:
                self._write_relations(unit, items)
                self._links.write_links(unit, items)
                context.replace_items(unit.page, items)
                context.session.commit()
            except Exception as exc:  # noqa: BLE001 - a batch boundary (PY-23)
                context.fail(unit.page, exc)

    def _write_page(
        self,
        unit: UnitPage,
        *,
        slug: str,
        redirects: Mapping[int, Sequence[str]],
        items: list[ReviewItem],
    ) -> list[uuid.UUID]:
        """Write the page's suit row and all that hangs from it.

        Returns the works the suit appears in.
        """
        context = self.context
        page, infobox = unit.page, unit.infobox
        row = self._suits.create_or_update_by_page_id(
            payload={
                "continuity_id": context.continuity_id(infobox.era),
                "fandom_page_id": page.page_id,
                "model_number": infobox.model_number,
                "name": infobox.name,
                "name_ja": infobox.name_ja,
                "slug": slug,
                "unit_type": infobox.unit_type,
            }
        )
        context.stats.rows_written += 1
        suit_id = context.suit_ids[page.page_id] = row.id
        source_id = context.source_ids[page.page_id]
        sheet_ids: list[uuid.UUID] = []
        for sheet in infobox.sheets:
            values: dict[str, Any] = dict.fromkeys(SPEC_SHEET_FIELDS)
            values.update(sheet.values)
            sheet_row = self._suits.create_or_update_spec_sheet(
                payload={
                    **values,
                    "configuration": sheet.configuration,
                    "mobile_suit_id": suit_id,
                    "raw_infobox": sheet.raw_infobox,
                    "source_id": source_id,
                }
            )
            sheet_ids.append(sheet_row.id)
            context.stats.rows_written += 1
        self.parts.write_listings(unit, sheet_id=sheet_ids[0], items=items)
        work_ids = self._write_appearances(
            unit, suit_id=suit_id, source_id=source_id, items=items
        )
        for old_slug in redirects.get(page.page_id, ()):
            self._suits.create_or_update_slug_redirect(
                payload={"mobile_suit_id": suit_id, "old_slug": old_slug}
            )
            context.stats.rows_written += 1
        return work_ids

    def _write_appearances(
        self,
        unit: UnitPage,
        *,
        suit_id: uuid.UUID,
        source_id: uuid.UUID,
        items: list[ReviewItem],
    ) -> list[uuid.UUID]:
        context = self.context
        infobox = unit.infobox
        debut = context.work_id(infobox.debut) if infobox.debut else None
        seen: set[uuid.UUID] = set()
        for appearance in infobox.appearances:
            work_id = context.work_id(appearance.title)
            if work_id is None:
                items.append(
                    item(
                        IngestReviewReason.UNRESOLVED_NAME,
                        field_name="series",
                        value=appearance.title,
                    )
                )
                continue
            if work_id in seen:
                continue
            seen.add(work_id)
            self._suits.create_or_update_appearance(
                payload={
                    "first_episode": appearance.episodes.first,
                    "is_debut": work_id == debut,
                    "last_episode": appearance.episodes.last,
                    "mobile_suit_id": suit_id,
                    "source_id": source_id,
                    "work_id": work_id,
                }
            )
            context.stats.rows_written += 1
        return list(seen)

    def _write_relations(self, unit: UnitPage, items: list[ReviewItem]) -> None:
        """Write the page's own lineage edges (decision 8).

        A page that is not its tab set's first is an alternate version
        of the first; each archetype is a variant or a base design.
        """
        context = self.context
        infobox = unit.infobox
        suit_id = context.suit_ids[unit.page.page_id]
        source_id = context.source_ids[unit.page.page_id]
        edges: dict[tuple[MobileSuitRelationType, uuid.UUID], None] = {}
        if infobox.tabs:
            main = context.suit_id(infobox.tabs[0])
            if main is None:
                items.append(
                    item(
                        IngestReviewReason.UNRESOLVED_NAME,
                        field_name="tabs",
                        value=infobox.tabs[0],
                    )
                )
            elif main != suit_id:
                edges[(MobileSuitRelationType.ALTERNATE_VERSION_OF, main)] = None
        for archetype in infobox.archetypes:
            relation_type = archetype.lineage.relation_type
            if archetype.lineage is Lineage.COMPONENT or relation_type is None:
                items.append(
                    item(
                        IngestReviewReason.COMPONENT_ARCHETYPE,
                        field_name="archetype",
                        value=archetype.name,
                    )
                )
                continue
            target = context.suit_id(archetype.name)
            if target is None:
                items.append(
                    item(
                        IngestReviewReason.UNRESOLVED_NAME,
                        field_name="archetype",
                        value=archetype.name,
                    )
                )
            elif target != suit_id:
                edges[(relation_type, target)] = None
        for relation_type, target in edges:
            self._suits.create_or_update_relation(
                payload={
                    "from_mobile_suit_id": suit_id,
                    "relation_type": relation_type,
                    "source_id": source_id,
                    "to_mobile_suit_id": target,
                }
            )
            context.stats.rows_written += 1
