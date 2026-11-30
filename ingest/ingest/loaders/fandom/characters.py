"""Write characters from the dump's character pages (decisions 1 to 5).

Each page commits on its own, with its appearances and old slugs. A
version page (``Amuro Ray (Origin)``) and an unnamed character are
characters of their own.
"""

from typing import TYPE_CHECKING

from ingest.loaders.fandom.context import LoadContext, ReviewItem
from models.character.facade import CharacterFacade

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from ingest.slugs import SlugPlan
    from models.base.facade import SlugKey


def write_characters(
    context: LoadContext,
    *,
    plan: SlugPlan,
    keys: Sequence[SlugKey],
    redirects: Mapping[int, Sequence[str]],
) -> None:
    """Write every character page, each committed on its own.

    A page that fails is rolled back and listed (decision 14).
    """
    facade = CharacterFacade(db_session=context.session)
    context.character_ids = {
        key.fandom_page_id: key.id for key in keys if key.fandom_page_id
    }
    for character, slug in context.slugged(context.scanned.characters, plan):
        page, infobox = character.page, character.infobox
        items: list[ReviewItem] = []
        try:
            row = facade.create_or_update_by_page_id(
                payload={
                    "fandom_page_id": page.page_id,
                    "fandom_page_title": page.title,
                    "name": infobox.name,
                    "name_ja": infobox.name_ja,
                    "slug": slug,
                }
            )
            context.stats.rows_written += 1
            source_id = context.source_ids[page.page_id]
            work_ids = context.appearance_work_ids(infobox.appearances, items)
            for work_id in work_ids:
                facade.create_or_update_appearance(
                    payload={
                        "character_id": row.id,
                        "source_id": source_id,
                        "work_id": work_id,
                    }
                )
                context.stats.rows_written += 1
            for old_slug in redirects.get(page.page_id, ()):
                facade.create_or_update_slug_redirect(
                    payload={"character_id": row.id, "old_slug": old_slug}
                )
                context.stats.rows_written += 1
            context.replace_items(page, items)
            context.session.commit()
        except Exception as exc:  # noqa: BLE001 - a batch boundary (PY-23)
            context.fail(page, exc)
            continue
        context.character_ids[page.page_id] = row.id
        context.committed_appearances.update((row.id, work_id) for work_id in work_ids)
