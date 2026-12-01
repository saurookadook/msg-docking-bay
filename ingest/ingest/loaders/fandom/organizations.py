"""Write organizations from the dump's faction pages (decision 7).

Each page commits on its own, with its appearances and old slugs. The
pages are written parents first, so each row's parent is written
before it and its ID is known. A parent that is no organization page,
or a chain of parents that loops, is listed and left unwritten; so is
one that would loop through a row a failed page left as it was.
"""

from typing import TYPE_CHECKING

from constants.catalog import IngestReviewReason
from ingest.loaders.fandom.context import LoadContext, PageKind, ReviewItem, item
from ingest.loaders.fandom.paged_rows import write_paged_row
from models.organization.facade import OrganizationFacade

if TYPE_CHECKING:
    from collections.abc import Mapping

    from ingest.loaders.fandom.context import KindSlugs
    from ingest.loaders.fandom_pages import OrganizationPage

FIELD_NAME = "parent"


def write_organizations(
    context: LoadContext,
    *,
    slugs: KindSlugs,
) -> None:
    """Write every faction page, parents first, each committed."""
    facade = OrganizationFacade(db_session=context.session)
    context.organization_ids = slugs.row_ids()
    items: dict[int, list[ReviewItem]] = {
        page.page.page_id: [] for page in context.scanned.organizations
    }
    parents = _parents(context, items)
    for organization, slug in context.slugged(
        _parents_first(context, parents), slugs.plan
    ):
        page, infobox = organization.page, organization.infobox
        page_items = items[page.page_id]
        before = context.organization_ids.get(page.page_id)
        parent = parents.get(page.page_id)
        parent_id = context.organization_ids.get(parent) if parent else None
        if (
            before is not None
            and parent_id is not None
            and before in facade.get_lineage_ids(parent_id)
        ):
            # NOTE: a page that failed keeps its stored parent, which
            # this dump's parents never show, so the stored rows are
            # checked too: this one would close a loop through them.
            page_items.append(
                item(
                    IngestReviewReason.PARENT_CYCLE,
                    field_name=FIELD_NAME,
                    value=infobox.parent or "",
                )
            )
            parent_id = None
        row_id = write_paged_row(
            context,
            facade,
            page,
            payload={
                "fandom_page_id": page.page_id,
                "fandom_page_title": page.title,
                "name": infobox.name,
                "parent_organization_id": parent_id,
                "slug": slug,
            },
            owner="organization_id",
            appearances=infobox.appearances,
            slugs=slugs,
            items=page_items,
        )
        # NOTE: a failed page's stored row keeps the ID already held,
        # so its children can still name it; a new one has none.
        if row_id is not None:
            context.organization_ids[page.page_id] = row_id


def _parents(
    context: LoadContext, items: dict[int, list[ReviewItem]]
) -> dict[int, int]:
    """Return each page's parent page, listing those it cannot keep."""
    parents: dict[int, int] = {}
    names: dict[int, str] = {}
    for organization in context.scanned.organizations:
        name = organization.infobox.parent
        if name is None:
            continue
        page_id = organization.page.page_id
        parent = context.page_of_kind(
            name, PageKind.ORGANIZATION, field_name=FIELD_NAME, items=items[page_id]
        )
        if parent is not None:
            parents[page_id] = parent
            names[page_id] = name
    for page_id in _in_cycles(parents):
        items[page_id].append(
            item(
                IngestReviewReason.PARENT_CYCLE,
                field_name=FIELD_NAME,
                value=names[page_id],
            )
        )
        del parents[page_id]
    return parents


def _in_cycles(parents: Mapping[int, int]) -> list[int]:
    """Return every page whose chain of parents comes back to it."""
    looped: list[int] = []
    for start in sorted(parents):
        seen = {start}
        current = parents[start]
        while current in parents and current not in seen:
            seen.add(current)
            current = parents[current]
        if current == start:
            looped.append(start)
    return looped


def _parents_first(
    context: LoadContext, parents: Mapping[int, int]
) -> list[OrganizationPage]:
    """Order the pages so each parent comes before its children."""
    pages = {page.page.page_id: page for page in context.scanned.organizations}
    ordered: dict[int, OrganizationPage] = {}

    def visit(page_id: int) -> None:
        # NOTE: no cycle is left in ``parents``, so this ends.
        if page_id in ordered:
            return
        if (parent := parents.get(page_id)) is not None:
            visit(parent)
        ordered[page_id] = pages[page_id]

    for page_id in pages:
        visit(page_id)
    return list(ordered.values())
