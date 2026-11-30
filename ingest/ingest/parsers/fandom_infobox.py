"""Read Gundam Wiki infoboxes into catalog claims; pure (PY-33).

Four templates matter: ``{{Infobox/Mobile Weapon}}`` on unit pages,
``{{Infobox/Gundam/Series}}`` on work pages, and
``{{Infobox/Gundam/Character}}`` and ``{{Infobox/Gundam/Faction}}`` on
character and organization pages. The value grammar is in
``wikitext``; this module knows which field means what, and in which
unit (the wiki's Property pages, ``ingestion-spike.md``).

Nothing here touches the database, so names stay names: resolving them
to rows is the loader's job.
"""

import re
from collections.abc import Callable, Mapping
from datetime import date
from enum import StrEnum
from typing import TYPE_CHECKING, Final, assert_never

from constants.catalog import (
    ArmamentMount,
    EquipmentFit,
    MaterialUse,
    MobileSuitOrganizationRole,
    MobileSuitRelationType,
    UnitType,
    WorkType,
)
from ingest.errors import InfoboxError
from ingest.parsers.wikitext import (
    Entry,
    Quantity,
    entries,
    find_template,
    literal,
    normalize_name,
    plain_text,
    template_fields,
)
from ingest.value_object import ValueObject

if TYPE_CHECKING:
    from mwparserfromhell.wikicode import Wikicode

MOBILE_WEAPON_TEMPLATE: Final = "Infobox/Mobile Weapon"
SERIES_TEMPLATE: Final = "Infobox/Gundam/Series"
CHARACTER_TEMPLATE: Final = "Infobox/Gundam/Character"
FACTION_TEMPLATE: Final = "Infobox/Gundam/Faction"

UNIT_TYPES: Final[Mapping[str, UnitType]] = {
    "Suit": UnitType.SUIT,
    "Armor": UnitType.ARMOR,
    "Fighter": UnitType.FIGHTER,
    "Man-Machine": UnitType.MAN_MACHINE,
    "Worker": UnitType.WORKER,
    "Pod": UnitType.POD,
    "Doll": UnitType.DOLL,
}
"""The in-scope ``type`` values; Ship, Vehicle, Weapon and Bit pages
are left out (``UnitType``)."""

WORK_TYPES: Final[Mapping[str, WorkType]] = {
    "TV Series": WorkType.TV_SERIES,
    "Movie": WorkType.FILM,
    "OVA": WorkType.OVA,
    "Web Drama": WorkType.ONA,
    "Manga": WorkType.MANGA,
    "Novel": WorkType.NOVEL,
    "Game": WorkType.VIDEO_GAME,
}
"""``media`` values; anything else (Variation, Audio Drama, Stage
Play, Documentary) is ``other``."""

NO_ERA: Final = frozenset({"", "not applicable/specified", "unknown"})
"""``era`` values, case-folded, that name no timeline."""

ARMAMENT_FIELDS: Final[Mapping[str, ArmamentMount]] = {
    "fixedArmaments": ArmamentMount.FIXED,
    "handheldArmaments": ArmamentMount.HANDHELD,
    "optionalFixedArmaments": ArmamentMount.OPTIONAL_FIXED,
    "optionalHandheldArmaments": ArmamentMount.OPTIONAL_HANDHELD,
}
EQUIPMENT_FIELDS: Final[Mapping[str, EquipmentFit]] = {
    "standardEquipment": EquipmentFit.STANDARD,
    "optionalEquipment": EquipmentFit.OPTIONAL,
}
MATERIAL_FIELDS: Final[Mapping[str, MaterialUse]] = {
    "armor": MaterialUse.ARMOR,
    "bodyframe": MaterialUse.FRAME,
}
POWERPLANT_FIELD: Final = "powerplant"

PILOT_FIELD: Final = "pilot"
DESIGNER_FIELD: Final = "mechdesigner"
ORGANIZATION_FIELDS: Final[Mapping[str, MobileSuitOrganizationRole]] = {
    "manufacturer": MobileSuitOrganizationRole.MANUFACTURER,
    "operator": MobileSuitOrganizationRole.OPERATOR,
    "developer": MobileSuitOrganizationRole.DEVELOPER,
}
"""The unit fields that name organizations, each in its role."""

KNOT_KMH: Final = 1.852

NOT_RAW: Final = frozenset({"english", "image", "kanji", "romaji", "tabs", "top"})
"""Fields kept out of ``raw_infobox``: names, which have columns of
their own, and presentation (images, banners, version tabs)."""

_NUMBER: Final = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?")
_TOTAL_PREFIX: Final = re.compile(r"^total\s*[=:]\s*", re.IGNORECASE)
_MODEL_NUMBER: Final = re.compile(r"^(\S*\d\S*)\s+(\S.*)$")
"""A title whose first word holds a digit: ``MS-06F Zaku II``."""

_JAPANESE: Final = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uff66-\uff9f]")
"""Hiragana, katakana, or a kanji."""

_GLUED_MODEL_NUMBER: Final = re.compile(r"^[A-Za-z0-9-]*\d[A-Za-z0-9-]*(?=\S)")
"""A model number written flush against the name: ``MS-09ドム``. It
needs a digit, so ``Gガンダム`` keeps its G."""


THRUST_FIELD: Final = "propRocketThrusters"
"""Summed into ``total_thrust_kg``; never split into configurations."""


class Lineage(StrEnum):
    """What an ``archetype`` entry says, from its suffix.

    The template sorts entries into rows by it: ``~V`` into variants,
    ``~C`` into "combines into", and the rest into "developed into".
    """

    VARIANT = "variant"
    COMPONENT = "component"
    DEVELOPED = "developed"

    @property
    def relation_type(self) -> MobileSuitRelationType | None:
        """The relation it becomes; ``None`` for a component."""
        match self:
            case Lineage.VARIANT:
                return MobileSuitRelationType.VARIANT_OF
            case Lineage.DEVELOPED:
                return MobileSuitRelationType.DEVELOPED_FROM
            case Lineage.COMPONENT:
                return None
            case _:
                assert_never(self)


class Archetype(ValueObject, frozen=True):
    """A unit this one derives from, and how."""

    lineage: Lineage
    name: str


class Episodes(ValueObject, frozen=True):
    """The episodes a unit appears in: ``~1~43``, or open-ended ``~6~``.

    ``last`` is ``None`` when the page gives none, and also when the
    catalog's checks would refuse it: with no ``first``, or before it.
    """

    first: int | None = None
    last: int | None = None


class Appearance(ValueObject, frozen=True):
    """A ``series`` entry: a work the unit is in, with its episodes."""

    episodes: Episodes
    title: str


class Part(ValueObject, frozen=True):
    """A part a sheet lists, with its count and note."""

    name: str
    note: str | None = None
    page: str | None = None
    """The page a ``Page;Label`` entry links, when it differs."""
    quantity: Quantity | None = None


class Parts(ValueObject, frozen=True):
    """The base sheet's parts, by kind and placement."""

    armaments: tuple[tuple[ArmamentMount, Part], ...] = ()
    equipment: tuple[tuple[EquipmentFit, Part], ...] = ()
    materials: tuple[tuple[MaterialUse, Part], ...] = ()
    powerplants: tuple[Part, ...] = ()


class Claim(ValueObject, frozen=True):
    """A link field's entry: the page it names, and in which works."""

    name: str
    """The page the entry points at, as written."""
    tags: tuple[str, ...] = ()
    """The works it holds in, as series short names; none when the
    page does not say."""


class SheetClaim(ValueObject, frozen=True):
    """One spec sheet: the base one, or a named configuration."""

    configuration: str | None
    """``None`` for the base sheet; otherwise the note as written."""
    raw_infobox: Mapping[str, str]
    values: Mapping[str, float]
    """Spec sheet columns, in SI units."""


class MobileWeaponInfobox(ValueObject, frozen=True):
    """What a unit page's infobox claims."""

    archetypes: tuple[Archetype, ...]
    appearances: tuple[Appearance, ...]
    debut: str | None
    designers: tuple[str, ...]
    """The pages ``mechdesigner`` names; their tags are dropped, since
    a design credit has no work."""
    era: str | None
    """The timeline's name; ``None`` when the page names none."""
    model_number: str | None
    name: str
    name_ja: str | None
    organizations: tuple[tuple[MobileSuitOrganizationRole, Claim], ...]
    parts: Parts
    pilots: tuple[Claim, ...]
    sheets: tuple[SheetClaim, ...]
    """The base sheet first, then named ones in the order written."""
    tabs: tuple[str, ...]
    """The versions' page titles; the first is the main version."""
    unit_type: UnitType | None
    """``None`` for a type the catalog leaves out (a Ship, say)."""


class CharacterInfobox(ValueObject, frozen=True):
    """What a character page's infobox claims."""

    appearances: tuple[Appearance, ...]
    """The works they appear in; the episodes are not stored."""
    name: str
    """``english``, else the page title, qualifier and all."""
    name_ja: str | None


class FactionInfobox(ValueObject, frozen=True):
    """What an organization page's infobox claims."""

    appearances: tuple[Appearance, ...]
    name: str
    """``english``, else the page title, qualifier and all."""
    parent: str | None
    """The page of the organization it belongs to, if any."""


class SeriesInfobox(ValueObject, frozen=True):
    """What a work page's infobox claims."""

    end_date: date | None
    era: str | None
    short_name: str | None
    start_date: date | None
    title: str
    title_ja: str | None
    work_type: WorkType


def parse_mobile_weapon(*, title: str, text: str) -> MobileWeaponInfobox | None:
    """Read a unit page's infobox; ``None`` when the page has none.

    Raises:
        InfoboxError: The infobox has no ``type``.
    """
    template = find_template(text, name=MOBILE_WEAPON_TEMPLATE)
    if template is None:
        return None
    codes = template_fields(template)
    fields = {name: plain_text(code) for name, code in codes.items()}
    raw_type = literal(fields.get("type", ""))
    if not raw_type:
        raise InfoboxError(title, missing=["type"])
    model_number, name = split_model_number(title)
    return MobileWeaponInfobox(
        archetypes=tuple(_archetypes(fields.get("archetype", ""))),
        appearances=tuple(_appearances(fields.get("series", ""))),
        debut=_first_target(fields.get("debut", "")),
        designers=tuple(
            dict.fromkeys(claim.name for claim in _claims(fields, DESIGNER_FIELD))
        ),
        era=era_name(literal(fields.get("era", ""))),
        model_number=model_number,
        name=name,
        name_ja=_name_ja(fields.get("kanji", "")),
        organizations=tuple(
            (role, claim)
            for field_name, role in ORGANIZATION_FIELDS.items()
            for claim in _claims(fields, field_name)
        ),
        parts=_parts(fields),
        pilots=tuple(_claims(fields, PILOT_FIELD)),
        sheets=tuple(_sheets(fields, codes)),
        tabs=tuple(_tabs(fields.get("tabs", ""))),
        unit_type=UNIT_TYPES.get(raw_type),
    )


def parse_series(*, title: str, text: str) -> SeriesInfobox | None:
    """Read a work page's infobox; ``None`` when the page has none."""
    template = find_template(text, name=SERIES_TEMPLATE)
    if template is None:
        return None
    fields = {
        name: literal(plain_text(code))
        for name, code in template_fields(template).items()
    }
    start_date = parse_date(fields.get("japanese start", ""))
    end_date = parse_date(fields.get("japanese end", ""))
    if start_date is not None and end_date is not None and end_date < start_date:
        # A typo on the page, as on Dr. Acguy's: better none than wrong.
        end_date = None
    return SeriesInfobox(
        end_date=end_date,
        era=era_name(fields.get("era", "")),
        short_name=_squeezed(fields, "shortname"),
        start_date=start_date,
        title=_squeezed(fields, "english") or title,
        title_ja=_squeezed(fields, "kanji"),
        work_type=WORK_TYPES.get(fields.get("media", ""), WorkType.OTHER),
    )


def parse_character(*, title: str, text: str) -> CharacterInfobox | None:
    """Read a character page's infobox; ``None`` when it has none.

    Every such page is a character, an unnamed one or a version page
    (``Amuro Ray (Origin)``) too.
    """
    template = find_template(text, name=CHARACTER_TEMPLATE)
    if template is None:
        return None
    fields = _plain_fields(template)
    return CharacterInfobox(
        appearances=tuple(_appearances(fields.get("series", ""))),
        name=_english_name(fields, title=title),
        name_ja=_name_ja(fields.get("kanji", "")),
    )


def parse_faction(*, title: str, text: str) -> FactionInfobox | None:
    """Read a faction page's infobox; ``None`` when it has none."""
    template = find_template(text, name=FACTION_TEMPLATE)
    if template is None:
        return None
    fields = _plain_fields(template)
    return FactionInfobox(
        appearances=tuple(_appearances(fields.get("series", ""))),
        name=_english_name(fields, title=title),
        parent=_first_target(fields.get("parent", "")),
    )


def split_model_number(title: str) -> tuple[str | None, str]:
    """Split ``MS-06F Zaku II`` into ``("MS-06F", "Zaku II")``.

    The infobox has no model-number field; the title's first word is
    one when it holds a digit. Otherwise the whole title is the name.
    """
    if match := _MODEL_NUMBER.match(title):
        return match.group(1), match.group(2)
    return None, title


def era_name(value: str) -> str | None:
    """Return the timeline an ``era`` value names, or ``None``.

    Underscores are spaces, as in a title: one page writes
    ``Universal_Century_(Thunderbolt)``.
    """
    era = normalize_name(value)
    return None if era.casefold() in NO_ERA else era


def parent_era(era: str) -> str | None:
    """Return the timeline an era branches from: GQ's from UC.

    ``Universal Century (GQ)`` and ``Universal Century (Thunderbolt)``
    are alternate Universal Centuries; every other era stands alone.
    """
    base, paren, _ = era.partition(" (")
    return base if paren and base == "Universal Century" else None


def parse_number(value: str) -> float | None:
    """Return a whole value as a number, or ``None`` (SOUP-10).

    ``3,200`` is 3200. Anything else in the value (``Unknown``, a
    range such as ``4.03-4.84``, a unit word) is not a number.
    """
    text = value.strip()
    if not _NUMBER.fullmatch(text):
        return None
    number = float(text.replace(",", ""))
    # Every spec column is CHECKed positive, and 0 is never a real spec.
    return number if number > 0 else None


def parse_date(value: str) -> date | None:
    """Return an ISO ``YYYY-MM-DD`` date, or ``None`` for anything else.

    The Series infobox writes full dates as ISO; a year alone, or a
    date not yet announced, is not one.
    """
    try:
        return date.fromisoformat(value.strip())
    except ValueError:
        return None


def total_thrust(value: str) -> float | None:
    """Sum the ``N x thrust`` entries; the page's own total is not read.

    ``2 x 24000, 4 x 1870`` is 55480 (the wiki writes a multiplication
    sign or a letter x). An entry the page marks as its total
    (``Total=54000``, ``111200~total thrust``) is left out of the sum:
    the system computes the total itself (SOUP-13), and the page's
    copy stays in ``raw_infobox``. A value that is only a total, with
    nothing itemised (``580000~Total``), is that one number. One entry
    that is not a number (a range, say) makes the total unknown.
    """
    itemised: list[float] = []
    stated: list[float] = []
    for entry in entries(value):
        name = _TOTAL_PREFIX.sub("", entry.name)
        number = parse_number(name)
        count = entry.quantity
        if number is None or (count is not None and count.low != count.high):
            return None
        if name != entry.name or (entry.note and "total" in entry.note.lower()):
            stated.append(number)
        else:
            itemised.append(number * (count.low if count else 1))
    total = sum(itemised) if itemised else sum(stated)
    return total or None


def _sheets(
    fields: Mapping[str, str], codes: Mapping[str, Wikicode]
) -> list[SheetClaim]:
    base_values: dict[str, float] = {}
    # Each named configuration's values and raw fields, by its note.
    named: dict[str, tuple[dict[str, float], dict[str, str]]] = {}
    for name, spec in _SPECS.items():
        for index, entry in enumerate(entries(fields.get(name, ""))):
            number = parse_number(entry.name)
            if number is None:
                continue
            converted = spec.convert(number, entry.note)
            if index == 0:
                base_values[spec.column] = converted
            elif entry.note is not None:
                values, raw_fields = named.setdefault(entry.note, ({}, {}))
                values[spec.column] = converted
                raw_fields[name] = f"{entry.name}~{entry.note}"
    thrust = total_thrust(fields.get(THRUST_FIELD, ""))
    if thrust is not None:
        base_values["total_thrust_kg"] = thrust
    raw = {
        name: str(code).strip()
        for name, code in codes.items()
        if name not in NOT_RAW and str(code).strip()
    }
    return [
        SheetClaim(configuration=None, raw_infobox=raw, values=base_values),
        *(
            SheetClaim(configuration=note, raw_infobox=raw_fields, values=values)
            for note, (values, raw_fields) in named.items()
        ),
    ]


def _parts(fields: Mapping[str, str]) -> Parts:
    def listed(name: str) -> list[Part]:
        return [_part(entry) for entry in entries(fields.get(name, "")) if entry.name]

    def placed[S](slots: Mapping[str, S]) -> tuple[tuple[S, Part], ...]:
        """Return each part in ``slots``' fields, with its slot."""
        return tuple(
            (slot, part) for name, slot in slots.items() for part in listed(name)
        )

    return Parts(
        armaments=placed(ARMAMENT_FIELDS),
        equipment=placed(EQUIPMENT_FIELDS),
        materials=placed(MATERIAL_FIELDS),
        powerplants=tuple(listed(POWERPLANT_FIELD)),
    )


def _part(entry: Entry) -> Part:
    return Part(
        name=entry.name,
        note=entry.note,
        page=entry.page if entry.page != entry.name else None,
        quantity=entry.quantity,
    )


def _archetypes(value: str) -> list[Archetype]:
    found: list[Archetype] = []
    for entry in entries(value):
        if not entry.name:
            continue
        suffix = (entry.note or "").strip().upper()
        lineage = {"V": Lineage.VARIANT, "C": Lineage.COMPONENT}.get(
            suffix, Lineage.DEVELOPED
        )
        found.append(Archetype(lineage=lineage, name=normalize_name(entry.target)))
    return found


def _appearances(value: str) -> list[Appearance]:
    found: list[Appearance] = []
    for entry in entries(value):
        if not entry.name:
            continue
        first_text, _, last_text = (entry.note or "").partition("~")
        first, last = _episode(first_text), _episode(last_text)
        if first is None or (last is not None and last < first):
            last = None
        found.append(
            Appearance(
                episodes=Episodes(first=first, last=last),
                title=normalize_name(entry.target),
            )
        )
    return found


def _episode(value: str) -> int | None:
    text = value.strip()
    # isdecimal, not isdigit: isdigit accepts "²", which int() refuses.
    return int(text) if text.isdecimal() and int(text) > 0 else None


def _claims(fields: Mapping[str, str], name: str) -> list[Claim]:
    """Return a link field's entries, each page once, tags merged.

    A page named twice (``Amuro Ray [MSG], Amuro Ray [MSG II SoS]``)
    is one claim holding both tags; once untagged, it still holds the
    others, since an untagged entry says nothing about works.
    """
    tags: dict[str, dict[str, None]] = {}
    for entry in entries(fields.get(name, "")):
        if not entry.name:
            continue
        target = normalize_name(entry.target)
        tags.setdefault(target, {}).update(dict.fromkeys(entry.tags))
    return [Claim(name=target, tags=tuple(found)) for target, found in tags.items()]


def _english_name(fields: Mapping[str, str], *, title: str) -> str:
    """Return ``english``, or else the page's own title."""
    return literal(_squeezed(fields, "english") or "") or title


def _plain_fields(template: Wikicode) -> dict[str, str]:
    return {name: plain_text(code) for name, code in template_fields(template).items()}


def _tabs(value: str) -> list[str]:
    pages = (entry.split(";", 1)[0] for entry in value.split(","))
    return [normalize_name(literal(page)) for page in pages if page.strip()]


def _squeezed(fields: Mapping[str, str], name: str) -> str | None:
    """Return a field's text with its runs of space made single."""
    return " ".join(fields.get(name, "").split()) or None


def _first_target(value: str) -> str | None:
    """Return the page the first entry points at.

    ``debut`` names one work, so only its first entry counts.
    """
    found = entries(value)
    return normalize_name(found[0].target) if found and found[0].name else None


def _name_ja(kanji: str) -> str | None:
    """Return the Japanese name, without the model numbers before it.

    ``kanji`` is a list of model numbers and names, written several
    ways: ``RX-78-2 ガンダム``, ``SCV-70, LMSD-71, MSC-02
    ホワイトベース``, ``ZGMF-2000~Production グフイグナイテッド``.
    The name is the first comma- or line-separated part written in
    Japanese, less the words before it that have none and a model
    number written flush against it (``MS-09ドム``), as ``name`` drops
    the model number. Parts rather than ``entries``: the Japanese can
    follow a ``~`` note.
    """
    for part in re.split(r"[,\n]", literal(kanji)):
        words = part.split()
        while words and not _JAPANESE.search(words[0]):
            words.pop(0)
        if words:
            words[0] = _GLUED_MODEL_NUMBER.sub("", words[0])
            return " ".join(words)
    return None


# ----- the spec fields' table
# Last, after the helpers it is built from: a table of functions has to
# follow them, so it cannot sit with the constants above (PY-17).


def _as_written(value: float, note: str | None) -> float:
    return value


class _Spec(ValueObject, frozen=True):
    column: str
    convert: Callable[[float, str | None], float] = _as_written


def _tonnes(value: float, note: str | None) -> float:
    # NOTE: rounded, since as a binary float 32.7 * 1000 is
    # 32700.000000000004.
    return round(value * 1000, 6)


def _speed(value: float, note: str | None) -> float:
    # NOTE: four pages give a speed in knots by writing the unit as
    # the note.
    if note is not None and note.lower() == "knots":
        return round(value * KNOT_KMH, 6)
    return value


_SPECS: Final[Mapping[str, _Spec]] = {
    "emptyweight": _Spec(column="empty_weight_kg", convert=_tonnes),
    "headheight": _Spec(column="head_height_m"),
    "height": _Spec(column="overall_height_m"),
    "maxaccel": _Spec(column="max_acceleration_g"),
    "maxspeed": _Spec(column="max_speed_kmh", convert=_speed),
    "poweroutput": _Spec(column="generator_output_kw"),
    "sensorrange": _Spec(column="sensor_range_m"),
    "turntime": _Spec(column="turn_time_s"),
    "weight": _Spec(column="gross_weight_kg", convert=_tonnes),
}
"""Each spec field's column and unit: t for weights (stored as kg),
then m, G, km/h, kW, m and s, as the Property pages define them."""
