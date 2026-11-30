"""Run a load's steps in decision 15's order."""

import logging
from typing import TYPE_CHECKING

from constants.catalog import IngestReviewReason
from ingest.loaders.fandom.context import LoadContext, LoadReport, item
from ingest.loaders.fandom.parts import PartWriter
from ingest.loaders.fandom.shared import write_continuities, write_sources
from ingest.loaders.fandom.suits import SuitWriter
from ingest.loaders.fandom.works import list_duplicate_short_names, write_works
from ingest.slugs import SlugPlan, plan_redirect_slugs, plan_slugs
from models.mobile_suit.facade import MobileSuitFacade
from models.work.facade import WorkFacade

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime

    from sqlalchemy.orm import Session

    from ingest.loaders.fandom_pages import ScannedDump
    from ingest.runs import RunStats
    from models.base.facade import SlugKey

logger = logging.getLogger(__name__)


def load_dump(
    session: Session, stats: RunStats, *, scanned: ScannedDump, retrieved_at: datetime
) -> LoadReport:
    """Write a scanned dump to the catalog: ``fandom seed``'s job.

    Args:
        session: the run's session; each unit of work is committed.
        stats: the run's counts, filled in as the load goes.
        scanned: the dump's pages, sorted by ``scan``.
        retrieved_at: when the dump was taken, for every source row.
    """
    context = LoadContext(session, stats, scanned=scanned, retrieved_at=retrieved_at)
    stats.pages_seen = scanned.pages_seen
    stats.watermark_at = scanned.newest_revision_at
    write_sources(context)
    write_continuities(context)
    parts = PartWriter(context)
    parts.write_parts()
    work_keys = WorkFacade(db_session=session).get_all_slug_keys()
    suit_keys = MobileSuitFacade(db_session=session).get_all_slug_keys()
    work_plan = plan_slugs(
        {work.page.page_id: work.page.title for work in scanned.works}, work_keys
    )
    suit_plan = plan_slugs(
        {unit.page.page_id: unit.page.title for unit in scanned.units}, suit_keys
    )
    work_redirects = _old_slugs(context, plan=work_plan, keys=work_keys)
    suit_redirects = _old_slugs(context, plan=suit_plan, keys=suit_keys)
    duplicates = list_duplicate_short_names(context)
    context.replace_items(None, context.site_items)
    session.commit()
    _list_invalid_pages(context)
    write_works(
        context,
        plan=work_plan,
        keys=work_keys,
        redirects=work_redirects,
        duplicates=duplicates,
    )
    SuitWriter(context, parts=parts).write_suits(
        plan=suit_plan, keys=suit_keys, redirects=suit_redirects
    )
    _count_gone(context, work_keys=work_keys, suit_keys=suit_keys)
    return context.report


def _old_slugs(
    context: LoadContext, *, plan: SlugPlan, keys: Sequence[SlugKey]
) -> dict[int, list[str]]:
    """Return each page's old slugs, less any that are doubtful.

    A page's old slugs are its own past ones and its redirect pages'
    (decision 7). A renamed row's old slug that a redirect page claims
    for another page is doubtful too: neither keeps it, and it is
    listed for review.
    """
    slug_owners: dict[str, int | None] = {
        key.slug: key.fandom_page_id
        for key in keys
        if key.fandom_page_id not in plan.slugs
    }
    slug_owners.update({slug: page_id for page_id, slug in plan.slugs.items()})
    from_wiki = plan_redirect_slugs(
        redirects=context.scanned.redirects_to(plan.slugs), slug_owners=slug_owners
    )
    clashes = {
        slug
        for slug, page_id in from_wiki.redirects.items()
        if plan.redirects.get(slug, page_id) != page_id
    }
    for value in [*from_wiki.ambiguous, *sorted(clashes)]:
        context.site_items.append(
            item(
                IngestReviewReason.AMBIGUOUS_REDIRECT,
                field_name="redirect",
                value=value,
            )
        )
    by_page: dict[int, list[str]] = {}
    for old_slug, page_id in sorted({**from_wiki.redirects, **plan.redirects}.items()):
        if old_slug not in clashes:
            by_page.setdefault(page_id, []).append(old_slug)
    return by_page


def _list_invalid_pages(context: LoadContext) -> None:
    """List each page missing a required field, one commit each."""
    for invalid in context.scanned.invalid:
        context.stats.error_count += 1
        context.replace_items(
            invalid.page,
            [
                item(
                    IngestReviewReason.MISSING_REQUIRED,
                    field_name=name,
                    value=invalid.page.title,
                )
                for name in invalid.missing
            ],
        )
        context.session.commit()


def _count_gone(
    context: LoadContext,
    *,
    work_keys: Sequence[SlugKey],
    suit_keys: Sequence[SlugKey],
) -> None:
    """Count the rows whose pages the dump lacks; they are kept."""
    report, scanned = context.report, context.scanned
    loaded_works = {work.page.page_id for work in scanned.works}
    loaded_units = {unit.page.page_id for unit in scanned.units}
    report.gone_works = sum(
        1
        for key in work_keys
        if key.fandom_page_id and key.fandom_page_id not in loaded_works
    )
    report.gone_suits = sum(
        1
        for key in suit_keys
        if key.fandom_page_id and key.fandom_page_id not in loaded_units
    )
    if report.gone_works or report.gone_suits:
        logger.info(
            "Kept rows whose pages the dump lacks: works=%s suits=%s",
            report.gone_works,
            report.gone_suits,
        )
