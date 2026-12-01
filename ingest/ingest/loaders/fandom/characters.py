"""Write characters from the dump's character pages (decisions 1 to 5).

Each page commits on its own, with its appearances and old slugs. A
version page (``Amuro Ray (Origin)``) and an unnamed character are
characters of their own.
"""

from typing import TYPE_CHECKING

from ingest.loaders.fandom.context import LoadContext, ReviewItem
from ingest.loaders.fandom.paged_rows import write_paged_row
from models.character.facade import CharacterFacade

if TYPE_CHECKING:
    from ingest.loaders.fandom.context import KindSlugs


def write_characters(
    context: LoadContext,
    *,
    slugs: KindSlugs,
) -> None:
    """Write every character page, each committed on its own."""
    facade = CharacterFacade(db_session=context.session)
    context.character_ids = slugs.row_ids()
    for character, slug in context.slugged(context.scanned.characters, slugs.plan):
        page, infobox = character.page, character.infobox
        items: list[ReviewItem] = []
        row_id = write_paged_row(
            context,
            facade,
            page,
            payload={
                "fandom_page_id": page.page_id,
                "fandom_page_title": page.title,
                "name": infobox.name,
                "name_ja": infobox.name_ja,
                "slug": slug,
            },
            owner="character_id",
            appearances=infobox.appearances,
            slugs=slugs,
            items=items,
        )
        if row_id is not None:
            context.character_ids[page.page_id] = row_id
