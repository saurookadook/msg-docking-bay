"""Write works from the dump's Series pages (decision 2)."""

from collections import Counter
from collections.abc import Mapping, Sequence
from collections.abc import Set as AbstractSet

from constants.catalog import IngestReviewReason
from ingest.loaders.fandom.context import LoadContext, item
from ingest.slugs import SlugPlan
from models.base.facade import SlugKey
from models.work.facade import WorkFacade


def list_duplicate_short_names(context: LoadContext) -> set[str]:
    """List each short name two works claim; neither will get it."""
    counts = Counter(
        work.infobox.short_name
        for work in context.scanned.works
        if work.infobox.short_name is not None
    )
    duplicates = {name for name, count in counts.items() if count > 1}
    for name in sorted(duplicates):
        context.site_items.append(
            item(
                IngestReviewReason.DUPLICATE_SHORT_NAME,
                field_name="shortname",
                value=name,
            )
        )
    return duplicates


def write_works(
    context: LoadContext,
    *,
    plan: SlugPlan,
    keys: Sequence[SlugKey],
    redirects: Mapping[int, Sequence[str]],
    duplicates: AbstractSet[str],
) -> None:
    """Write each work page with its short name and old slugs.

    Each page commits on its own; one that fails is rolled back and
    listed (decision 16).
    """
    works = WorkFacade(db_session=context.session)
    context.work_ids = {
        key.fandom_page_id: key.id for key in keys if key.fandom_page_id
    }
    for work in context.scanned.works:
        page, infobox = work.page, work.infobox
        slug = plan.slugs.get(page.page_id)
        if slug is None:
            context.skip_unmapped(page)
            continue
        try:
            row = works.create_or_update_by_page_id(
                payload={
                    "continuity_id": context.continuity_id(infobox.era),
                    "end_date": infobox.end_date,
                    "fandom_page_id": page.page_id,
                    "fandom_page_title": page.title,
                    "slug": slug,
                    "start_date": infobox.start_date,
                    "title": infobox.title,
                    "title_ja": infobox.title_ja,
                    "work_type": infobox.work_type,
                }
            )
            context.stats.rows_written += 1
            if infobox.short_name and infobox.short_name not in duplicates:
                works.create_or_update_short_name(
                    payload={"short_name": infobox.short_name, "work_id": row.id}
                )
                context.stats.rows_written += 1
            for old_slug in redirects.get(page.page_id, ()):
                works.create_or_update_slug_redirect(
                    payload={"old_slug": old_slug, "work_id": row.id}
                )
                context.stats.rows_written += 1
            context.replace_items(page, [])
            context.session.commit()
        except Exception as exc:  # noqa: BLE001 - a batch boundary (PY-23)
            context.fail(page, exc)
            continue
        context.work_ids[page.page_id] = row.id
