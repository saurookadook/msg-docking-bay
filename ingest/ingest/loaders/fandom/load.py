"""Run a load's steps in decision 15's order."""

import logging
from typing import TYPE_CHECKING

from constants.catalog import IngestReviewReason
from ingest.loaders.fandom.characters import write_characters
from ingest.loaders.fandom.context import (
    KindSlugs,
    LoadContext,
    LoadReport,
    Paged,
    PageKind,
    item,
)
from ingest.loaders.fandom.designers import write_designers
from ingest.loaders.fandom.organizations import write_organizations
from ingest.loaders.fandom.parts import PartWriter
from ingest.loaders.fandom.shared import write_continuities, write_sources
from ingest.loaders.fandom.suits import SuitWriter
from ingest.loaders.fandom.works import list_duplicate_short_names, write_works
from ingest.slugs import SlugPlan, plan_redirect_slugs, plan_slugs
from models.character.facade import CharacterFacade
from models.mobile_suit.facade import MobileSuitFacade
from models.organization.facade import OrganizationFacade
from models.work.facade import WorkFacade

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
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
    write_designers(context)
    works = _plan_kind(
        context, scanned.works, WorkFacade(db_session=session).get_slug_keys()
    )
    suits = _plan_kind(
        context, scanned.units, MobileSuitFacade(db_session=session).get_slug_keys()
    )
    organizations = _plan_kind(
        context,
        scanned.organizations,
        OrganizationFacade(db_session=session).get_slug_keys(),
    )
    characters = _plan_kind(
        context, scanned.characters, CharacterFacade(db_session=session).get_slug_keys()
    )
    duplicates = list_duplicate_short_names(context)
    context.replace_items(None, context.site_items)
    session.commit()
    _list_invalid_pages(context)
    write_works(context, slugs=works, duplicates=duplicates)
    write_organizations(context, slugs=organizations)
    write_characters(context, slugs=characters)
    SuitWriter(context, parts=parts).write_suits(slugs=suits)
    _count_gone(
        context,
        {
            PageKind.UNIT: (suits, scanned.units),
            PageKind.WORK: (works, scanned.works),
            PageKind.ORGANIZATION: (organizations, scanned.organizations),
            PageKind.CHARACTER: (characters, scanned.characters),
        },
    )
    return context.report


def _plan_kind(
    context: LoadContext, pages: Sequence[Paged], keys: Sequence[SlugKey]
) -> KindSlugs:
    """Plan one page kind's slugs against its stored rows' keys."""
    plan = plan_slugs({paged.page.page_id: paged.page.title for paged in pages}, keys)
    return KindSlugs(
        plan=plan, keys=keys, redirects=_old_slugs(context, plan=plan, keys=keys)
    )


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
    kinds: Mapping[PageKind, tuple[KindSlugs, Sequence[Paged]]],
) -> None:
    """Count each kind's rows whose pages the dump lacks; all kept."""
    report = context.report
    for kind, (slugs, pages) in kinds.items():
        loaded = {paged.page.page_id for paged in pages}
        gone = sum(
            1
            for key in slugs.keys
            if key.fandom_page_id and key.fandom_page_id not in loaded
        )
        if gone:
            report.gone[kind] = gone
    if report.gone.total():
        logger.info(
            "Kept rows whose pages the dump lacks: suits='%s' works='%s' "
            "organizations='%s' characters='%s'",
            *report.gone_counts().values(),
        )
