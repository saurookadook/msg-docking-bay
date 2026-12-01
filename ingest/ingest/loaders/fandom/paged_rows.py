"""Write one character or organization page's row, in its own commit.

Both kinds write the same way: the row upserted on its page ID, its
appearances cited to its page, its old slugs, its review items, then
one commit. A page that fails is rolled back and listed (decision 14).
"""

import uuid
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    from ingest.loaders.fandom.context import KindSlugs, LoadContext, ReviewItem
    from ingest.loaders.fandom_pages import PageMeta
    from ingest.parsers.fandom_infobox import Appearance


class _Row(Protocol):
    @property
    def id(self) -> uuid.UUID: ...


class PagedRowFacade(Protocol):
    """What the character and organization facades share."""

    def create_or_update_by_page_id(self, *, payload: Mapping[str, Any]) -> _Row:
        """Upsert a row on its page ID."""
        ...

    def create_or_update_appearance(self, *, payload: Mapping[str, Any]) -> object:
        """Upsert the row's appearance in a work."""
        ...

    def create_or_update_slug_redirect(self, *, payload: Mapping[str, Any]) -> object:
        """Upsert one of the row's old slugs."""
        ...


def write_paged_row(
    context: LoadContext,
    facade: PagedRowFacade,
    page: PageMeta,
    *,
    payload: Mapping[str, Any],
    owner: str,
    appearances: Sequence[Appearance],
    slugs: KindSlugs,
    items: list[ReviewItem],
) -> uuid.UUID | None:
    """Write a page's row and what hangs off it; commit; return its ID.

    ``owner`` is the column the appearance and redirect rows name the
    row by. ``None`` for a page that failed: it was rolled back, so a
    stored row keeps the ID the caller already holds.
    """
    try:
        row_id = facade.create_or_update_by_page_id(payload=payload).id
        context.stats.rows_written += 1
        source_id = context.source_ids[page.page_id]
        work_ids = context.appearance_work_ids(appearances, items)
        for work_id in work_ids:
            facade.create_or_update_appearance(
                payload={owner: row_id, "source_id": source_id, "work_id": work_id}
            )
            context.stats.rows_written += 1
        for old_slug in slugs.redirects.get(page.page_id, ()):
            facade.create_or_update_slug_redirect(
                payload={owner: row_id, "old_slug": old_slug}
            )
            context.stats.rows_written += 1
        context.replace_items(page, items)
        context.session.commit()
    except Exception as exc:  # noqa: BLE001 - a batch boundary (PY-23)
        context.fail(page, exc)
        return None
    context.committed_appearances.update((row_id, work_id) for work_id in work_ids)
    return row_id
