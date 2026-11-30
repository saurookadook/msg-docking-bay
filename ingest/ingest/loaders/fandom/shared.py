"""Write the rows every page draws on: sources and continuities."""

from collections import Counter

from constants.catalog import ContentLicense, IngestReviewReason
from ingest.loaders.fandom.context import KIND, LoadContext, era_slug, item
from ingest.parsers.fandom_infobox import parent_era
from ingest.services.fandom_dump import page_url
from ingest.slugs import slugify
from models.continuity.facade import ContinuityFacade
from models.source.facade import SourceFacade


def write_sources(context: LoadContext) -> None:
    """Write one source row per loaded page, then commit."""
    sources = SourceFacade(db_session=context.session)
    scanned = context.scanned
    pages = [
        *(work.page for work in scanned.works),
        *(unit.page for unit in scanned.units),
        *(character.page for character in scanned.characters),
        *(organization.page for organization in scanned.organizations),
    ]
    for page in pages:
        source = sources.create_or_update(
            payload={
                "content_license": ContentLicense.CC_BY_SA_3_0,
                "external_id": str(page.page_id),
                "kind": KIND,
                "retrieved_at": context.retrieved_at,
                "revision_id": page.revision_id,
                "url": page_url(page.title),
            }
        )
        context.source_ids[page.page_id] = source.id
        context.stats.rows_written += 1
    context.session.commit()


def write_continuities(context: LoadContext) -> None:
    """Write each era once, merged on its slug (decision 14).

    Spellings that differ only in case or punctuation share a slug,
    so they are one era, named by the spelling most pages use; one
    write per era keeps a re-load from touching it. A ``Universal
    Century (X)`` era is a child of the Universal Century, which is
    written first so the parent exists.
    """
    scanned = context.scanned
    spellings: dict[str, Counter[str]] = {}
    unmapped: set[str] = set()
    eras = [work.infobox.era for work in scanned.works] + [
        unit.infobox.era for unit in scanned.units
    ]
    for era in eras:
        if era is None:
            continue
        if (slug := slugify(era)) is None:
            unmapped.add(era)
            continue
        spellings.setdefault(slug, Counter())[era] += 1
        if (parent := parent_era(era)) is not None:
            # NOTE: += 0 makes sure the parent is written, without
            # counting it as a spelling some page used.
            spellings.setdefault(era_slug(parent), Counter())[parent] += 0
    for era in sorted(unmapped):
        context.site_items.append(
            item(IngestReviewReason.UNMAPPED_TITLE, field_name="era", value=era)
        )
    names = {
        slug: min(counts, key=lambda name: (-counts[name], name))
        for slug, counts in spellings.items()
    }
    continuities = ContinuityFacade(db_session=context.session)
    # Parents first: an era with no parent sorts before children.
    for slug, name in sorted(
        names.items(), key=lambda entry: (parent_era(entry[1]) is not None, entry[0])
    ):
        parent = parent_era(name)
        continuity = continuities.create_or_update(
            payload={
                "name": name,
                "parent_continuity_id": (
                    context.continuity_ids.get(era_slug(parent)) if parent else None
                ),
                "slug": slug,
            }
        )
        context.continuity_ids[slug] = continuity.id
        context.stats.rows_written += 1
    context.session.commit()
