"""Load a scanned Gundam Wiki dump into the catalog, through facades.

The order follows fandom-dump-seed.md decision 15. First the shared
rows, each step committed: sources, continuities, parts, then the
site-wide review items. Then each work page commits on its own, then
each unit page twice: first whole (its suit row, sheets, listings,
appearances and redirects), then its lineage, once every suit exists
for it to name. A page that fails is rolled back alone and listed for
review, and the load goes on (decision 16).

Loads only upsert (decision 17): no row is ever deleted, so a page
gone from the dump keeps its rows, and is only counted.
"""

import logging
import uuid
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final, Literal, assert_never

from sqlalchemy.orm import Session

from constants.catalog import (
    ArmamentMount,
    ContentLicense,
    EquipmentFit,
    IngestReviewReason,
    MaterialUse,
    MobileSuitRelationType,
    SourceKind,
)
from ingest.loaders.fandom_pages import PageMeta, PageRef, ScannedDump, UnitPage
from ingest.parsers.fandom_infobox import Lineage, Part, parent_era
from ingest.runs import RunStats, summarize_error
from ingest.services.fandom_dump import page_url
from ingest.slugs import SlugPlan, plan_redirect_slugs, plan_slugs, slugify
from models.armament.facade import ArmamentFacade
from models.base.facade import SlugKey
from models.continuity.facade import ContinuityFacade
from models.equipment.facade import EquipmentFacade
from models.ingest_review_item.facade import IngestReviewItemFacade
from models.material.facade import MaterialFacade
from models.mobile_suit.facade import MobileSuitFacade
from models.powerplant.facade import PowerplantFacade
from models.source.facade import SourceFacade
from models.spec_sheet.entity import SPEC_SHEET_FIELDS
from models.spec_sheet_armament.facade import SpecSheetArmamentFacade
from models.spec_sheet_equipment.facade import SpecSheetEquipmentFacade
from models.spec_sheet_material.facade import SpecSheetMaterialFacade
from models.spec_sheet_powerplant.facade import SpecSheetPowerplantFacade
from models.work.facade import WorkFacade

logger = logging.getLogger(__name__)

KIND: Final = SourceKind.FANDOM_PAGE

NOTE_MAX_LENGTH: Final = 200
"""The longest part note kept (decision 12); the wiki's longest is 57
characters, so a longer one is a parse gone wrong."""

type PartKind = Literal["armament", "equipment", "material", "powerplant"]

PART_KINDS: Final[tuple[PartKind, ...]] = (
    "armament",
    "equipment",
    "material",
    "powerplant",
)
type ReviewItem = dict[str, Any]
type PartFacade = ArmamentFacade | EquipmentFacade | MaterialFacade | PowerplantFacade


@dataclass
class LoadReport:
    """What a load found, beyond the run's counts."""

    gone_suits: int = 0
    """Suits with a page ID that no unit page in this dump has."""
    gone_works: int = 0
    review_items: Counter[IngestReviewReason] = field(
        default_factory=Counter[IngestReviewReason]
    )
    """The review items written, by reason."""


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
    return _Loader(session, stats, scanned, retrieved_at).run()


class _Loader:
    def __init__(
        self,
        session: Session,
        stats: RunStats,
        scanned: ScannedDump,
        retrieved_at: datetime,
    ) -> None:
        self.session: Session = session
        self.stats: RunStats = stats
        self.scanned: ScannedDump = scanned
        self.retrieved_at: datetime = retrieved_at
        self.report: LoadReport = LoadReport()
        self.reviews: IngestReviewItemFacade = IngestReviewItemFacade(
            db_session=session
        )
        self.suits: MobileSuitFacade = MobileSuitFacade(db_session=session)
        self.works: WorkFacade = WorkFacade(db_session=session)
        self.part_facades: dict[PartKind, PartFacade] = {
            "armament": ArmamentFacade(db_session=session),
            "equipment": EquipmentFacade(db_session=session),
            "material": MaterialFacade(db_session=session),
            "powerplant": PowerplantFacade(db_session=session),
        }
        self.armament_listings: SpecSheetArmamentFacade = SpecSheetArmamentFacade(
            db_session=session
        )
        self.equipment_listings: SpecSheetEquipmentFacade = SpecSheetEquipmentFacade(
            db_session=session
        )
        self.material_listings: SpecSheetMaterialFacade = SpecSheetMaterialFacade(
            db_session=session
        )
        self.powerplant_listings: SpecSheetPowerplantFacade = SpecSheetPowerplantFacade(
            db_session=session
        )
        self.site_items: list[ReviewItem] = []
        self.source_ids: dict[int, uuid.UUID] = {}
        self.continuity_ids: dict[str, uuid.UUID] = {}
        self.part_ids: dict[tuple[PartKind, str], uuid.UUID] = {}
        self.work_ids: dict[int, uuid.UUID] = {}
        self.suit_ids: dict[int, uuid.UUID] = {}

    def run(self) -> LoadReport:
        self.stats.pages_seen = self.scanned.pages_seen
        self.stats.watermark_at = self.scanned.newest_revision_at
        self._write_sources()
        self._write_continuities()
        self._write_parts()
        work_keys = self.works.get_all_slug_keys()
        suit_keys = self.suits.get_all_slug_keys()
        work_plan = plan_slugs(
            {work.page.page_id: work.page.title for work in self.scanned.works},
            work_keys,
        )
        suit_plan = plan_slugs(
            {unit.page.page_id: unit.page.title for unit in self.scanned.units},
            suit_keys,
        )
        work_redirects = self._redirects(work_plan, work_keys)
        suit_redirects = self._redirects(suit_plan, suit_keys)
        duplicates = self._duplicate_short_names()
        self._replace_items(None, None, self.site_items)
        self.session.commit()
        self._write_invalid_pages()
        self._write_works(work_plan, work_keys, work_redirects, duplicates)
        self._write_suits(suit_plan, suit_keys, suit_redirects)
        self._count_gone(work_keys=work_keys, suit_keys=suit_keys)
        return self.report

    # ----- shared rows

    def _write_sources(self) -> None:
        sources = SourceFacade(db_session=self.session)
        pages = [work.page for work in self.scanned.works] + [
            unit.page for unit in self.scanned.units
        ]
        for page in pages:
            source = sources.create_or_update(
                payload={
                    "content_license": ContentLicense.CC_BY_SA_3_0,
                    "external_id": str(page.page_id),
                    "kind": KIND,
                    "retrieved_at": self.retrieved_at,
                    "revision_id": page.revision_id,
                    "url": page_url(page.title),
                }
            )
            self.source_ids[page.page_id] = source.id
            self.stats.rows_written += 1
        self.session.commit()

    def _write_continuities(self) -> None:
        """Write each era once, merged on its slug (decision 14).

        Spellings that differ only in case or punctuation share a slug,
        so they are one era, named by the spelling most pages use; one
        write per era keeps a re-load from touching it. A ``Universal
        Century (X)`` era is a child of the Universal Century, which is
        written first so the parent exists.
        """
        spellings: dict[str, Counter[str]] = {}
        unmapped: set[str] = set()
        eras = [work.infobox.era for work in self.scanned.works] + [
            unit.infobox.era for unit in self.scanned.units
        ]
        for era in eras:
            if era is None:
                continue
            if (slug := slugify(era)) is None:
                unmapped.add(era)
                continue
            spellings.setdefault(slug, Counter())[era] += 1
            if (parent := parent_era(era)) is not None:
                spellings.setdefault(_era_slug(parent), Counter())[parent] += 0
        for era in sorted(unmapped):
            self.site_items.append(
                _item(IngestReviewReason.UNMAPPED_TITLE, field_name="era", value=era)
            )
        names = {
            slug: min(counts, key=lambda name: (-counts[name], name))
            for slug, counts in spellings.items()
        }
        continuities = ContinuityFacade(db_session=self.session)
        # Parents first: an era with no parent sorts before children.
        for slug, name in sorted(
            names.items(), key=lambda item: (parent_era(item[1]) is not None, item[0])
        ):
            parent = parent_era(name)
            continuity = continuities.create_or_update(
                payload={
                    "name": name,
                    "parent_continuity_id": (
                        self.continuity_ids.get(_era_slug(parent)) if parent else None
                    ),
                    "slug": slug,
                }
            )
            self.continuity_ids[slug] = continuity.id
            self.stats.rows_written += 1
        self.session.commit()

    def _write_parts(self) -> None:
        """Write every part a base sheet lists, once per load.

        A part whose name is, or redirects to, an article is keyed on
        that page (decision 11). Any other part is keyed on its slug,
        and joins a paged part that has the same slug: the same name
        written without a link.
        """
        for kind in PART_KINDS:
            paged: dict[int, PageRef] = {}
            pageless: dict[str, str] = {}
            for unit in self.scanned.units:
                for part in _parts_of(unit, kind):
                    if (ref := self._resolve_part(part)) is not None:
                        paged[ref.page_id] = ref
                    elif (slug := slugify(part.name)) is not None:
                        pageless.setdefault(slug, part.name)
            facade = self.part_facades[kind]
            plan = plan_slugs(
                {ref.page_id: ref.title for ref in paged.values()},
                facade.get_all_slug_keys(),
            )
            by_slug: dict[str, uuid.UUID] = {}
            for page_id, slug in sorted(plan.slugs.items()):
                ref = paged[page_id]
                part_id = self._write_part(
                    kind,
                    payload={
                        "fandom_page_id": ref.page_id,
                        "fandom_page_title": ref.title,
                        "name": ref.title,
                        "slug": slug,
                    },
                )
                if part_id is not None:
                    self.part_ids[(kind, f"page:{page_id}")] = part_id
                    by_slug[slugify(ref.title) or slug] = part_id
            for page_id in plan.unmapped:
                self.site_items.append(
                    _item(
                        IngestReviewReason.UNMAPPED_TITLE,
                        field_name=kind,
                        value=paged[page_id].title,
                    )
                )
            for slug, name in sorted(pageless.items()):
                if slug in by_slug:
                    self.part_ids[(kind, f"slug:{slug}")] = by_slug[slug]
                    continue
                part_id = self._write_part(kind, payload={"name": name, "slug": slug})
                if part_id is not None:
                    self.part_ids[(kind, f"slug:{slug}")] = part_id
            self.session.commit()

    def _write_part(
        self, kind: PartKind, *, payload: Mapping[str, Any]
    ) -> uuid.UUID | None:
        """Upsert a part on its page ID, or on its slug if it has none.

        A savepoint per part: one bad part must not undo the others,
        and committing each of some 9,000 parts would be slow.
        """
        facade = self.part_facades[kind]
        name = str(payload["name"])
        try:
            with self.session.begin_nested():
                if payload.get("fandom_page_id") is None:
                    part_id = facade.create_or_update(payload=payload).id
                else:
                    part_id = facade.create_or_update_by_page_id(payload=payload).id
        except Exception as exc:  # noqa: BLE001 - a batch boundary (PY-23)
            summary = summarize_error(exc)
            logger.warning("Could not write %s name='%s': %s", kind, name, summary)
            self.stats.error_count += 1
            # The part's title rides in page_title, so the value is the
            # summary alone, as on a page's own page_failed item.
            self.site_items.append(
                {
                    **_item(
                        IngestReviewReason.PAGE_FAILED, field_name=kind, value=summary
                    ),
                    "page_title": name,
                }
            )
            return None
        self.stats.rows_written += 1
        return part_id

    def _duplicate_short_names(self) -> set[str]:
        counts = Counter(
            work.infobox.short_name
            for work in self.scanned.works
            if work.infobox.short_name is not None
        )
        duplicates = {name for name, count in counts.items() if count > 1}
        for name in sorted(duplicates):
            self.site_items.append(
                _item(
                    IngestReviewReason.DUPLICATE_SHORT_NAME,
                    field_name="shortname",
                    value=name,
                )
            )
        return duplicates

    def _write_invalid_pages(self) -> None:
        for invalid in self.scanned.invalid:
            self.stats.error_count += 1
            items = [
                _item(
                    IngestReviewReason.MISSING_REQUIRED,
                    field_name=name,
                    value=invalid.page.title,
                )
                for name in invalid.missing
            ]
            self._replace_items(invalid.page.page_id, invalid.page.title, items)
            self.session.commit()

    # ----- works

    def _write_works(
        self,
        plan: SlugPlan,
        keys: Sequence[SlugKey],
        redirects: Mapping[int, Sequence[str]],
        duplicates: AbstractSet[str],
    ) -> None:
        self.work_ids = {
            key.fandom_page_id: key.id for key in keys if key.fandom_page_id
        }
        for work in self.scanned.works:
            page, infobox = work.page, work.infobox
            slug = plan.slugs.get(page.page_id)
            if slug is None:
                self._skip_unmapped(page)
                continue
            try:
                row = self.works.create_or_update_by_page_id(
                    payload={
                        "continuity_id": self._continuity(infobox.era),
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
                self.stats.rows_written += 1
                if infobox.short_name and infobox.short_name not in duplicates:
                    self.works.create_or_update_short_name(
                        payload={"short_name": infobox.short_name, "work_id": row.id}
                    )
                    self.stats.rows_written += 1
                for old_slug in redirects.get(page.page_id, ()):
                    self.works.create_or_update_slug_redirect(
                        payload={"old_slug": old_slug, "work_id": row.id}
                    )
                    self.stats.rows_written += 1
                self._replace_items(page.page_id, page.title, [])
                self.session.commit()
            except Exception as exc:  # noqa: BLE001 - a batch boundary (PY-23)
                self._fail(page, exc)
                continue
            self.work_ids[page.page_id] = row.id

    # ----- suits

    def _write_suits(
        self,
        plan: SlugPlan,
        keys: Sequence[SlugKey],
        redirects: Mapping[int, Sequence[str]],
    ) -> None:
        self.suit_ids = {
            key.fandom_page_id: key.id for key in keys if key.fandom_page_id
        }
        # Pass 1: each page whole (its suit row, sheets, listings,
        # appearances and redirects) or not at all.
        written: dict[int, tuple[UnitPage, list[ReviewItem]]] = {}
        for unit in self.scanned.units:
            page = unit.page
            slug = plan.slugs.get(page.page_id)
            if slug is None:
                self._skip_unmapped(page)
                continue
            before = self.suit_ids.get(page.page_id)
            items: list[ReviewItem] = []
            try:
                self._write_suit_page(unit, slug, redirects, items)
                self.session.commit()
            except Exception as exc:  # noqa: BLE001 - a batch boundary (PY-23)
                self._fail(page, exc)
                # A new row was rolled back with its page; an existing
                # one keeps its ID, so lineage can still name it.
                if before is None:
                    self.suit_ids.pop(page.page_id, None)
                continue
            written[page.page_id] = (unit, items)
        # Pass 2: lineage, which can name any suit now that all are
        # written, then the page's review items, found in both passes.
        for unit, items in written.values():
            try:
                self._write_relations(unit, items)
                self._replace_items(unit.page.page_id, unit.page.title, items)
                self.session.commit()
            except Exception as exc:  # noqa: BLE001 - a batch boundary (PY-23)
                self._fail(unit.page, exc)

    def _write_suit_page(
        self,
        unit: UnitPage,
        slug: str,
        redirects: Mapping[int, Sequence[str]],
        items: list[ReviewItem],
    ) -> None:
        page, infobox = unit.page, unit.infobox
        row = self.suits.create_or_update_by_page_id(
            payload={
                "continuity_id": self._continuity(infobox.era),
                "fandom_page_id": page.page_id,
                "model_number": infobox.model_number,
                "name": infobox.name,
                "name_ja": infobox.name_ja,
                "slug": slug,
                "unit_type": infobox.unit_type,
            }
        )
        self.stats.rows_written += 1
        suit_id = self.suit_ids[page.page_id] = row.id
        source_id = self.source_ids[page.page_id]
        sheet_ids: list[uuid.UUID] = []
        for sheet in infobox.sheets:
            values: dict[str, Any] = dict.fromkeys(SPEC_SHEET_FIELDS)
            values.update(sheet.values)
            row = self.suits.create_or_update_spec_sheet(
                payload={
                    **values,
                    "configuration": sheet.configuration,
                    "mobile_suit_id": suit_id,
                    "raw_infobox": sheet.raw_infobox,
                    "source_id": source_id,
                }
            )
            sheet_ids.append(row.id)
            self.stats.rows_written += 1
        # Parts belong to the base sheet: the infobox lists one set.
        self._write_listings(unit, sheet_ids[0], items)
        self._write_appearances(unit, suit_id=suit_id, source_id=source_id, items=items)
        for old_slug in redirects.get(page.page_id, ()):
            self.suits.create_or_update_slug_redirect(
                payload={"mobile_suit_id": suit_id, "old_slug": old_slug}
            )
            self.stats.rows_written += 1

    def _write_listings(
        self, unit: UnitPage, sheet_id: uuid.UUID, items: list[ReviewItem]
    ) -> None:
        parts = unit.infobox.parts
        listings: dict[tuple[PartKind, uuid.UUID, str], Part] = {}
        tagged: list[tuple[PartKind, str, Part]] = [
            *(("armament", mount, part) for mount, part in parts.armaments),
            *(("equipment", fit, part) for fit, part in parts.equipment),
            *(("material", use, part) for use, part in parts.materials),
            *(("powerplant", "", part) for part in parts.powerplants),
        ]
        for kind, slot, part in tagged:
            part_id = self.part_ids.get((kind, self._part_key(part)))
            if part_id is None:
                items.append(
                    _item(
                        IngestReviewReason.UNMAPPED_TITLE,
                        field_name=kind,
                        value=part.name,
                    )
                )
                continue
            key = (kind, part_id, slot)
            listings[key] = (
                _merge(first=listings[key], second=part) if key in listings else part
            )
        for (kind, part_id, slot), part in listings.items():
            note = part.note
            if note is not None and len(note) > NOTE_MAX_LENGTH:
                items.append(
                    _item(IngestReviewReason.NOTE_TOO_LONG, field_name=kind, value=note)
                )
                note = None
            self._write_listing(
                kind,
                part_id=part_id,
                slot=slot,
                sheet_id=sheet_id,
                part=part.with_note(note),
            )
            self.stats.rows_written += 1

    def _write_listing(
        self,
        kind: PartKind,
        *,
        part_id: uuid.UUID,
        slot: str,
        sheet_id: uuid.UUID,
        part: Part,
    ) -> None:
        listed = {"note": part.note, "spec_sheet_id": sheet_id}
        counted = {
            **listed,
            "quantity_max": part.quantity_max,
            "quantity_min": part.quantity_min,
        }
        match kind:
            case "armament":
                self.armament_listings.create_or_update(
                    payload={
                        **counted,
                        "armament_id": part_id,
                        "mount": ArmamentMount(slot),
                    }
                )
            case "equipment":
                self.equipment_listings.create_or_update(
                    payload={
                        **listed,
                        "equipment_id": part_id,
                        "fit": EquipmentFit(slot),
                    }
                )
            case "material":
                self.material_listings.create_or_update(
                    payload={
                        **listed,
                        "material_id": part_id,
                        "material_use": MaterialUse(slot),
                    }
                )
            case "powerplant":
                self.powerplant_listings.create_or_update(
                    payload={**counted, "powerplant_id": part_id}
                )
            case _:
                assert_never(kind)

    def _write_appearances(
        self,
        unit: UnitPage,
        *,
        suit_id: uuid.UUID,
        source_id: uuid.UUID,
        items: list[ReviewItem],
    ) -> None:
        infobox = unit.infobox
        debut = self._work_id(infobox.debut) if infobox.debut else None
        seen: set[uuid.UUID] = set()
        for appearance in infobox.appearances:
            work_id = self._work_id(appearance.title)
            if work_id is None:
                items.append(
                    _item(
                        IngestReviewReason.UNRESOLVED_NAME,
                        field_name="series",
                        value=appearance.title,
                    )
                )
                continue
            if work_id in seen:
                continue
            seen.add(work_id)
            first, last = _episodes(
                first=appearance.first_episode, last=appearance.last_episode
            )
            self.suits.create_or_update_appearance(
                payload={
                    "first_episode": first,
                    "is_debut": work_id == debut,
                    "last_episode": last,
                    "mobile_suit_id": suit_id,
                    "source_id": source_id,
                    "work_id": work_id,
                }
            )
            self.stats.rows_written += 1

    def _write_relations(self, unit: UnitPage, items: list[ReviewItem]) -> None:
        """Write the page's own lineage edges (decision 8).

        A page that is not its tab set's first is an alternate version
        of the first; each archetype is a variant or a base design.
        """
        infobox = unit.infobox
        suit_id = self.suit_ids[unit.page.page_id]
        source_id = self.source_ids[unit.page.page_id]
        edges: dict[tuple[MobileSuitRelationType, uuid.UUID], None] = {}
        if infobox.tabs:
            main = self._suit_id(infobox.tabs[0])
            if main is None:
                items.append(
                    _item(
                        IngestReviewReason.UNRESOLVED_NAME,
                        field_name="tabs",
                        value=infobox.tabs[0],
                    )
                )
            elif main != suit_id:
                edges[(MobileSuitRelationType.ALTERNATE_VERSION_OF, main)] = None
        for archetype in infobox.archetypes:
            relation_type = archetype.lineage.relation_type
            if archetype.lineage is Lineage.COMPONENT or relation_type is None:
                items.append(
                    _item(
                        IngestReviewReason.COMPONENT_ARCHETYPE,
                        field_name="archetype",
                        value=archetype.name,
                    )
                )
                continue
            target = self._suit_id(archetype.name)
            if target is None:
                items.append(
                    _item(
                        IngestReviewReason.UNRESOLVED_NAME,
                        field_name="archetype",
                        value=archetype.name,
                    )
                )
            elif target != suit_id:
                edges[(relation_type, target)] = None
        for relation_type, target in edges:
            self.suits.create_or_update_relation(
                payload={
                    "from_mobile_suit_id": suit_id,
                    "relation_type": relation_type,
                    "source_id": source_id,
                    "to_mobile_suit_id": target,
                }
            )
            self.stats.rows_written += 1

    # ----- helpers

    def _redirects(
        self, plan: SlugPlan, keys: Sequence[SlugKey]
    ) -> dict[int, list[str]]:
        """Return each page's old slugs, less any that are doubtful.

        A page's old slugs are its own past ones and its redirect
        pages' (decision 7). A renamed row's old slug that a redirect
        page claims for another page is doubtful too: neither keeps it,
        and it is listed for review.
        """
        current: dict[str, int | None] = {
            key.slug: key.fandom_page_id
            for key in keys
            if key.fandom_page_id not in plan.slugs
        }
        current.update({slug: page_id for page_id, slug in plan.slugs.items()})
        from_wiki = plan_redirect_slugs(
            redirects=self.scanned.redirects_to(plan.slugs), current=current
        )
        for title in from_wiki.ambiguous:
            self.site_items.append(
                _item(
                    IngestReviewReason.AMBIGUOUS_REDIRECT,
                    field_name="redirect",
                    value=title,
                )
            )
        clashes = {
            slug
            for slug, page_id in from_wiki.redirects.items()
            if plan.redirects.get(slug, page_id) != page_id
        }
        for slug in sorted(clashes):
            self.site_items.append(
                _item(
                    IngestReviewReason.AMBIGUOUS_REDIRECT,
                    field_name="redirect",
                    value=slug,
                )
            )
        by_page: dict[int, list[str]] = {}
        for old_slug, page_id in sorted(
            {**from_wiki.redirects, **plan.redirects}.items()
        ):
            if old_slug not in clashes:
                by_page.setdefault(page_id, []).append(old_slug)
        return by_page

    def _resolve_part(self, part: Part) -> PageRef | None:
        return self.scanned.resolve(part.page or part.name)

    def _part_key(self, part: Part) -> str:
        if (ref := self._resolve_part(part)) is not None:
            return f"page:{ref.page_id}"
        return f"slug:{slugify(part.name)}"

    def _continuity(self, era: str | None) -> uuid.UUID | None:
        return self.continuity_ids.get(_era_slug(era)) if era else None

    def _work_id(self, title: str) -> uuid.UUID | None:
        ref = self.scanned.resolve(title)
        return self.work_ids.get(ref.page_id) if ref else None

    def _suit_id(self, title: str) -> uuid.UUID | None:
        ref = self.scanned.resolve(title)
        return self.suit_ids.get(ref.page_id) if ref else None

    def _skip_unmapped(self, page: PageMeta) -> None:
        item = _item(
            IngestReviewReason.UNMAPPED_TITLE, field_name="title", value=page.title
        )
        self._replace_items(page.page_id, page.title, [item])
        self.session.commit()

    def _fail(self, page: PageMeta, exc: Exception) -> None:
        """Roll back a page and list it for review (decision 16).

        The summary is a SQLSTATE and constraint, or a class name:
        never the message, which can quote the page's text.
        """
        self.session.rollback()
        summary = summarize_error(exc)
        logger.warning(
            "Could not load page_id=%s title='%s': %s",
            page.page_id,
            page.title,
            summary,
        )
        self.stats.error_count += 1
        item = _item(IngestReviewReason.PAGE_FAILED, field_name="page", value=summary)
        self._replace_items(page.page_id, page.title, [item])
        self.session.commit()

    def _replace_items(
        self, page_id: int | None, title: str | None, items: Iterable[ReviewItem]
    ) -> None:
        written = self.reviews.replace_for_page(
            source_kind=KIND,
            fandom_page_id=page_id,
            # An item may name its own title: a failed part, site-wide.
            items=[{"page_title": title, **item} for item in items],
        )
        self.report.review_items.update(row.reason for row in written)

    def _count_gone(
        self, *, work_keys: Sequence[SlugKey], suit_keys: Sequence[SlugKey]
    ) -> None:
        loaded_works = {work.page.page_id for work in self.scanned.works}
        loaded_units = {unit.page.page_id for unit in self.scanned.units}
        self.report.gone_works = sum(
            1
            for key in work_keys
            if key.fandom_page_id and key.fandom_page_id not in loaded_works
        )
        self.report.gone_suits = sum(
            1
            for key in suit_keys
            if key.fandom_page_id and key.fandom_page_id not in loaded_units
        )
        if self.report.gone_works or self.report.gone_suits:
            logger.info(
                "Kept rows whose pages the dump lacks: works=%s suits=%s",
                self.report.gone_works,
                self.report.gone_suits,
            )


def _era_slug(era: str) -> str:
    # An era with no slug was listed for review and has no row.
    return slugify(era) or ""


def _parts_of(unit: UnitPage, kind: PartKind) -> list[Part]:
    parts = unit.infobox.parts
    match kind:
        case "armament":
            return [part for _, part in parts.armaments]
        case "equipment":
            return [part for _, part in parts.equipment]
        case "material":
            return [part for _, part in parts.materials]
        case "powerplant":
            return list(parts.powerplants)
        case _:
            assert_never(kind)


def _merge(*, first: Part, second: Part) -> Part:
    """Merge a part listed twice in one slot (risk: duplicates).

    Counts add up when both are given; otherwise the count is unknown.
    Distinct notes are joined.
    """

    def total(a: int | None, b: int | None) -> int | None:
        return a + b if a is not None and b is not None else None

    notes = [note for note in (first.note, second.note) if note]
    return Part.model_validate(
        first.model_dump()
        | {
            "note": "; ".join(dict.fromkeys(notes)) or None,
            "quantity_max": total(first.quantity_max, second.quantity_max),
            "quantity_min": total(first.quantity_min, second.quantity_min),
        }
    )


def _episodes(*, first: int | None, last: int | None) -> tuple[int | None, int | None]:
    """Drop a last episode the table's checks would refuse.

    The parser already gives no episode below 1.
    """
    if first is None or (last is not None and last < first):
        last = None
    return first, last


def _item(reason: IngestReviewReason, *, field_name: str, value: str) -> ReviewItem:
    return {"field": field_name, "reason": reason, "value": value}
