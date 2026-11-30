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
from models.organization.facade import OrganizationFacade

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from ingest.loaders.fandom_pages import OrganizationPage
    from ingest.slugs import SlugPlan
    from models.base.facade import SlugKey

FIELD_NAME = "parent"


def write_organizations(
    context: LoadContext,
    *,
    plan: SlugPlan,
    keys: Sequence[SlugKey],
    redirects: Mapping[int, Sequence[str]],
) -> None:
    """Write every faction page, parents first, each committed.

    A page that fails is rolled back and listed (decision 14).
    """
    facade = OrganizationFacade(db_session=context.session)
    context.organization_ids = {
        key.fandom_page_id: key.id for key in keys if key.fandom_page_id
    }
    items: dict[int, list[ReviewItem]] = {
        page.page.page_id: [] for page in context.scanned.organizations
    }
    parents = _parents(context, items)
    for organization, slug in context.slugged(_parents_first(context, parents), plan):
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
        try:
            row = facade.create_or_update_by_page_id(
                payload={
                    "fandom_page_id": page.page_id,
                    "fandom_page_title": page.title,
                    "name": infobox.name,
                    "parent_organization_id": parent_id,
                    "slug": slug,
                }
            )
            context.stats.rows_written += 1
            context.organization_ids[page.page_id] = row.id
            source_id = context.source_ids[page.page_id]
            work_ids = context.appearance_work_ids(infobox.appearances, page_items)
            for work_id in work_ids:
                facade.create_or_update_appearance(
                    payload={
                        "organization_id": row.id,
                        "source_id": source_id,
                        "work_id": work_id,
                    }
                )
                context.stats.rows_written += 1
            for old_slug in redirects.get(page.page_id, ()):
                facade.create_or_update_slug_redirect(
                    payload={"old_slug": old_slug, "organization_id": row.id}
                )
                context.stats.rows_written += 1
            context.replace_items(page, page_items)
            context.session.commit()
            context.appearing.update((row.id, work_id) for work_id in work_ids)
        except Exception as exc:  # noqa: BLE001 - a batch boundary (PY-23)
            context.fail(page, exc)
            # A new row was rolled back with its page; an existing one
            # keeps its ID, so its children can still name it.
            if before is None:
                context.organization_ids.pop(page.page_id, None)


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
        ref = context.scanned.resolve(name)
        if ref is None:
            reason = IngestReviewReason.UNRESOLVED_NAME
        elif context.page_kinds.get(ref.page_id) is not PageKind.ORGANIZATION:
            reason = IngestReviewReason.UNEXPECTED_KIND
        else:
            parents[page_id] = ref.page_id
            names[page_id] = name
            continue
        items[page_id].append(item(reason, field_name=FIELD_NAME, value=name))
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
