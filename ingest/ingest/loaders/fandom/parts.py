"""Write parts, and the listings that join them to a base sheet.

Parts are armaments, equipment, materials and powerplants.

Every kind is one row of ``PART_KINDS``: its facades, where the parser
puts its parts, and the key a listing of it takes. Adding a kind is
one new row, so no site that handles parts can miss it.
"""

import logging
import uuid
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final, Literal, Protocol

from sqlalchemy.orm import Session

from constants.catalog import (
    ArmamentMount,
    EquipmentFit,
    IngestReviewReason,
    MaterialUse,
)
from ingest.loaders.fandom.context import LoadContext, ReviewItem, item
from ingest.parsers.fandom_infobox import Part, Parts
from ingest.parsers.wikitext import Quantity
from ingest.runs import summarize_error
from ingest.slugs import plan_slugs, slugify
from models.armament.facade import ArmamentFacade
from models.equipment.facade import EquipmentFacade
from models.material.facade import MaterialFacade
from models.powerplant.facade import PowerplantFacade
from models.spec_sheet_armament.facade import SpecSheetArmamentFacade
from models.spec_sheet_equipment.facade import SpecSheetEquipmentFacade
from models.spec_sheet_material.facade import SpecSheetMaterialFacade
from models.spec_sheet_powerplant.facade import SpecSheetPowerplantFacade

if TYPE_CHECKING:
    from ingest.loaders.fandom_pages import PageRef, UnitPage
    from models.base.facade import SlugKey

logger = logging.getLogger(__name__)

NOTE_MAX_LENGTH: Final = 200
"""The longest part note kept (decision 12); the wiki's longest is 57
characters, so a longer one is a parse gone wrong."""

type PartKind = Literal["armament", "equipment", "material", "powerplant"]


class _Written(Protocol):
    @property
    def id(self) -> uuid.UUID: ...


class _PartFacade(Protocol):
    def create_or_update(self, *, payload: Mapping[str, Any]) -> _Written: ...

    def create_or_update_by_page_id(
        self, *, payload: Mapping[str, Any]
    ) -> _Written: ...

    def get_all_slug_keys(self) -> list[SlugKey]: ...


class _ListingFacade(Protocol):
    def create_or_update(self, *, payload: Mapping[str, Any]) -> object: ...


@dataclass(frozen=True)
class _KindSpec:
    """How one part kind is read and written.

    A table of code rather than parsed data, so a dataclass: its
    fields are factories and functions, which Pydantic cannot check.
    """

    parts: Callable[[Session], _PartFacade]
    listings: Callable[[Session], _ListingFacade]
    listed: Callable[[Parts], Iterable[tuple[str, Part]]]
    """The base sheet's parts of this kind, each with its slot: a
    mount, fit or use, or ``""`` for a kind that has none."""
    listing_key: Callable[[uuid.UUID, str], dict[str, Any]]
    """A listing's part and slot columns, from the part ID and slot."""
    counted: bool
    """Whether the junction stores counts (issue #41 for the rest)."""


PART_KINDS: Final[Mapping[PartKind, _KindSpec]] = {
    "armament": _KindSpec(
        parts=lambda session: ArmamentFacade(db_session=session),
        listings=lambda session: SpecSheetArmamentFacade(db_session=session),
        listed=lambda parts: parts.armaments,
        listing_key=lambda part_id, slot: {
            "armament_id": part_id,
            "mount": ArmamentMount(slot),
        },
        counted=True,
    ),
    "equipment": _KindSpec(
        parts=lambda session: EquipmentFacade(db_session=session),
        listings=lambda session: SpecSheetEquipmentFacade(db_session=session),
        listed=lambda parts: parts.equipment,
        listing_key=lambda part_id, slot: {
            "equipment_id": part_id,
            "fit": EquipmentFit(slot),
        },
        counted=False,
    ),
    "material": _KindSpec(
        parts=lambda session: MaterialFacade(db_session=session),
        listings=lambda session: SpecSheetMaterialFacade(db_session=session),
        listed=lambda parts: parts.materials,
        listing_key=lambda part_id, slot: {
            "material_id": part_id,
            "material_use": MaterialUse(slot),
        },
        counted=False,
    ),
    "powerplant": _KindSpec(
        parts=lambda session: PowerplantFacade(db_session=session),
        listings=lambda session: SpecSheetPowerplantFacade(db_session=session),
        listed=lambda parts: (("", part) for part in parts.powerplants),
        listing_key=lambda part_id, _slot: {"powerplant_id": part_id},
        counted=True,
    ),
}


class PartWriter:
    """Write the load's parts, then each suit page's listings."""

    def __init__(self, context: LoadContext) -> None:
        """Open each kind's facades on the load's session."""
        self.context: LoadContext = context
        self.part_ids: dict[tuple[PartKind, str], uuid.UUID] = {}
        """Each written part's ID, by kind and ``_part_key``."""
        self._parts: dict[PartKind, _PartFacade] = {
            kind: spec.parts(context.session) for kind, spec in PART_KINDS.items()
        }
        self._listings: dict[PartKind, _ListingFacade] = {
            kind: spec.listings(context.session) for kind, spec in PART_KINDS.items()
        }

    def write_parts(self) -> None:
        """Write every part a base sheet lists, once per load.

        A part whose name is, or redirects to, an article is keyed on
        that page (decision 11). Any other part is keyed on its slug,
        and joins a paged part that has the same slug: the same name
        written without a link. Each kind commits on its own.
        """
        for kind in PART_KINDS:
            self._write_kind(kind)
            self.context.session.commit()

    def write_listings(
        self, unit: UnitPage, *, sheet_id: uuid.UUID, items: list[ReviewItem]
    ) -> None:
        """Join a page's parts to its base sheet, merging repeats.

        Parts belong to the base sheet: the infobox lists one set.
        """
        listings: dict[tuple[PartKind, uuid.UUID, str], Part] = {}
        for kind, spec in PART_KINDS.items():
            for slot, part in spec.listed(unit.infobox.parts):
                part_id = self.part_ids.get((kind, self._part_key(part)))
                if part_id is None:
                    items.append(
                        item(
                            IngestReviewReason.UNMAPPED_TITLE,
                            field_name=kind,
                            value=part.name,
                        )
                    )
                    continue
                key = (kind, part_id, slot)
                listings[key] = (
                    _merge(first=listings[key], second=part)
                    if key in listings
                    else part
                )
        for (kind, part_id, slot), part in listings.items():
            note = part.note
            if note is not None and len(note) > NOTE_MAX_LENGTH:
                items.append(
                    item(IngestReviewReason.NOTE_TOO_LONG, field_name=kind, value=note)
                )
                note = None
            spec = PART_KINDS[kind]
            count = part.quantity
            counts = (
                {
                    "quantity_max": count.high if count else None,
                    "quantity_min": count.low if count else None,
                }
                if spec.counted
                else {}
            )
            self._listings[kind].create_or_update(
                payload={
                    **spec.listing_key(part_id, slot),
                    **counts,
                    "note": note,
                    "spec_sheet_id": sheet_id,
                }
            )
            self.context.stats.rows_written += 1

    def _write_kind(self, kind: PartKind) -> None:
        paged: dict[int, PageRef] = {}
        pageless: dict[str, str] = {}
        for unit in self.context.scanned.units:
            for _, part in PART_KINDS[kind].listed(unit.infobox.parts):
                if (ref := self._resolve(part)) is not None:
                    paged[ref.page_id] = ref
                elif (slug := slugify(part.name)) is not None:
                    pageless.setdefault(slug, part.name)
        plan = plan_slugs(
            {ref.page_id: ref.title for ref in paged.values()},
            self._parts[kind].get_all_slug_keys(),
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
            self.context.site_items.append(
                item(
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

    def _write_part(
        self, kind: PartKind, *, payload: Mapping[str, Any]
    ) -> uuid.UUID | None:
        """Upsert a part on its page ID, or on its slug if it has none.

        A savepoint per part: one bad part must not undo the others,
        and committing each of some 9,000 parts would be slow.
        """
        facade = self._parts[kind]
        name = str(payload["name"])
        try:
            with self.context.session.begin_nested():
                if payload.get("fandom_page_id") is None:
                    part_id = facade.create_or_update(payload=payload).id
                else:
                    part_id = facade.create_or_update_by_page_id(payload=payload).id
        except Exception as exc:  # noqa: BLE001 - a batch boundary (PY-23)
            summary = summarize_error(exc)
            logger.warning("Could not write %s name='%s': %s", kind, name, summary)
            self.context.stats.error_count += 1
            # The part's title rides in page_title, so the value is the
            # summary alone, as on a page's own page_failed item.
            self.context.site_items.append(
                {
                    **item(
                        IngestReviewReason.PAGE_FAILED, field_name=kind, value=summary
                    ),
                    "page_title": name,
                }
            )
            return None
        self.context.stats.rows_written += 1
        return part_id

    def _resolve(self, part: Part) -> PageRef | None:
        return self.context.scanned.resolve(part.page or part.name)

    def _part_key(self, part: Part) -> str:
        if (ref := self._resolve(part)) is not None:
            return f"page:{ref.page_id}"
        return f"slug:{slugify(part.name)}"


def _merge(*, first: Part, second: Part) -> Part:
    """Merge a part listed twice in one slot (risk: duplicates).

    Counts add up when both are given; otherwise the count is unknown.
    Distinct notes are joined.
    """
    a, b = first.quantity, second.quantity
    notes = [note for note in (first.note, second.note) if note]
    return Part(
        name=first.name,
        note="; ".join(dict.fromkeys(notes)) or None,
        page=first.page,
        quantity=Quantity(low=a.low + b.low, high=a.high + b.high) if a and b else None,
    )
