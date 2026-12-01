"""Write the mechanical designers the unit pages credit (decision 12).

Designers have no infobox, so they come from the units' ``mechdesigner``
names, once per load, as parts do. A name that is, or redirects to, an
article gets that page's ID and title. A name with no page is keyed on
its slug, and joins a paged designer that has the same slug: the same
name written without a link. A name whose page is a unit, work,
character or organization is not a designer; the link pass lists it.
"""

import logging
import uuid
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

from constants.catalog import IngestReviewReason
from ingest.loaders.fandom.context import LoadContext, item
from ingest.parsers.fandom_infobox import DESIGNER_FIELD
from ingest.runs import summarize_error
from ingest.slugs import plan_slugs, slugify
from models.mechanical_designer.facade import MechanicalDesignerFacade

if TYPE_CHECKING:
    from ingest.loaders.fandom_pages import PageRef

logger = logging.getLogger(__name__)


def designer_key(ref: PageRef | None, name: str) -> str:
    """Return the key a credited name's designer ID is kept under.

    ``page:<id>`` for a name that reaches an article, else
    ``slug:<slug>``: a page-less designer is keyed on its slug.
    """
    return f"page:{ref.page_id}" if ref is not None else f"slug:{slugify(name)}"


def write_designers(context: LoadContext) -> None:
    """Write every credited designer once, then commit.

    A savepoint per designer, so one that fails is listed site-wide
    and the rest are kept.
    """
    facade = MechanicalDesignerFacade(db_session=context.session)
    paged: dict[int, PageRef] = {}
    pageless: dict[str, str] = {}
    for unit in context.scanned.units:
        for name in unit.infobox.designers:
            ref = context.scanned.resolve(name)
            if ref is not None:
                if ref.page_id not in context.page_kinds:
                    paged[ref.page_id] = ref
            elif (slug := slugify(name)) is not None:
                pageless.setdefault(slug, name)
            else:
                context.site_items.append(
                    item(
                        IngestReviewReason.UNMAPPED_TITLE,
                        field_name=DESIGNER_FIELD,
                        value=name,
                    )
                )
    plan = plan_slugs(
        {ref.page_id: ref.title for ref in paged.values()}, facade.get_slug_keys()
    )
    by_slug: dict[str, uuid.UUID] = {}
    for page_id, slug in sorted(plan.slugs.items()):
        ref = paged[page_id]
        designer_id = _write(
            context,
            facade,
            payload={
                "fandom_page_id": ref.page_id,
                "fandom_page_title": ref.title,
                "name": ref.title,
                "slug": slug,
            },
        )
        if designer_id is not None:
            context.designer_ids[designer_key(ref, ref.title)] = designer_id
            by_slug[slugify(ref.title) or slug] = designer_id
    for page_id in plan.unmapped:
        context.site_items.append(
            item(
                IngestReviewReason.UNMAPPED_TITLE,
                field_name=DESIGNER_FIELD,
                value=paged[page_id].title,
            )
        )
    for slug, name in sorted(pageless.items()):
        if slug in by_slug:
            context.designer_ids[designer_key(None, name)] = by_slug[slug]
            continue
        designer_id = _write(context, facade, payload={"name": name, "slug": slug})
        if designer_id is not None:
            context.designer_ids[designer_key(None, name)] = designer_id
    context.session.commit()


def _write(
    context: LoadContext,
    facade: MechanicalDesignerFacade,
    *,
    payload: Mapping[str, Any],
) -> uuid.UUID | None:
    """Upsert a designer on its page ID, or else on its slug."""
    name = str(payload["name"])
    try:
        with context.session.begin_nested():
            if payload.get("fandom_page_id") is None:
                designer_id = facade.create_or_update(payload=payload).id
            else:
                designer_id = facade.create_or_update_by_page_id(payload=payload).id
    except Exception as exc:  # noqa: BLE001 - a batch boundary (PY-23)
        summary = summarize_error(exc)
        logger.warning("Could not write designer name='%s': %s", name, summary)
        context.stats.error_count += 1
        context.site_items.append(
            {
                **item(
                    IngestReviewReason.PAGE_FAILED,
                    field_name=DESIGNER_FIELD,
                    value=summary,
                ),
                "page_title": name,
            }
        )
        return None
    context.stats.rows_written += 1
    return designer_id
