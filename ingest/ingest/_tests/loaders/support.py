"""What the Gundam Wiki loader's tests share: pages, reads, checks.

The fixtures that load a dump are in this folder's ``conftest.py``.
"""

import re
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Final

from sqlalchemy import func, inspect, select

from constants.catalog import IngestReviewReason, MobileSuitRelationType
from ingest._tests.dumps import page_xml, saved_pages_xml
from ingest.loaders.fandom import LoadReport
from ingest.runs import RunStats
from models.armament.db import ArmamentDB
from models.character.db import CharacterDB
from models.character_appearance.db import CharacterAppearanceDB
from models.character_slug_redirect.db import CharacterSlugRedirectDB
from models.continuity.db import ContinuityDB
from models.ingest_review_item.db import IngestReviewItemDB
from models.mechanical_designer.db import MechanicalDesignerDB
from models.mobile_suit.db import MobileSuitDB
from models.mobile_suit_appearance.db import MobileSuitAppearanceDB
from models.mobile_suit_designer.db import MobileSuitDesignerDB
from models.mobile_suit_organization.db import MobileSuitOrganizationDB
from models.mobile_suit_pilot.db import MobileSuitPilotDB
from models.mobile_suit_relation.db import MobileSuitRelationDB
from models.mobile_suit_slug_redirect.db import MobileSuitSlugRedirectDB
from models.organization.db import OrganizationDB
from models.organization_appearance.db import OrganizationAppearanceDB
from models.powerplant.db import PowerplantDB
from models.source.db import SourceDB
from models.spec_sheet.db import SpecSheetDB
from models.spec_sheet_armament.db import SpecSheetArmamentDB
from models.work.db import WorkDB
from models.work_short_name.db import WorkShortNameDB
from models.work_slug_redirect.db import WorkSlugRedirectDB

if TYPE_CHECKING:
    from pytest_mock import MockerFixture
    from sqlalchemy.orm import Session

    from db.base_db import RootDB

MADE_AT = datetime(2026, 11, 15, 23, 31, 33, tzinfo=UTC)
NEWEST_SAVED_REVISION = datetime(2026, 11, 11, 9, 38, 35, tzinfo=UTC)
NU = "\N{GREEK SMALL LETTER NU}"

type Load = Callable[[str], tuple[RunStats, LoadReport]]


def with_pages(*pages: str, xml: str | None = None) -> str:
    """Return the saved pages with more pages appended."""
    base = saved_pages_xml() if xml is None else xml
    return base.replace("</mediawiki>", "".join(pages) + "</mediawiki>")


def without_page(title: str) -> str:
    pattern = rf"<page>\s*<title>{re.escape(title)}</title>.*?</page>"
    xml, removed = re.subn(pattern, "", saved_pages_xml(), flags=re.DOTALL)
    assert removed == 1
    return xml


def renamed(*, old: str, new: str) -> str:
    return saved_pages_xml().replace(f"<title>{old}</title>", f"<title>{new}</title>")


def infobox_page(page_id: int, *, title: str, infobox: str, fields: str) -> str:
    """A page that is only an infobox, ``{{Infobox/<infobox>}}``."""
    text = f"{{{{Infobox/{infobox}\n{fields}\n}}}}"
    return page_xml(
        page_id=page_id,
        title=title,
        revisions=[(page_id, "2026-01-01T00:00:00Z", text)],
    )


def unit_page(page_id: int, *, title: str, fields: str) -> str:
    return infobox_page(
        page_id, title=title, infobox="Mobile Weapon", fields=f"|type=Suit\n{fields}"
    )


def series_page(page_id: int, *, title: str, fields: str) -> str:
    return infobox_page(page_id, title=title, infobox="Gundam/Series", fields=fields)


def redirect_page(page_id: int, *, title: str, target: str) -> str:
    return page_xml(
        page_id=page_id,
        title=title,
        redirect_to=target,
        revisions=[(page_id, "2026-01-01T00:00:00Z", f"#REDIRECT [[{target}]]")],
    )


def fail_for(
    mocker: MockerFixture,
    facade: type[object],
    method: str,
    *,
    when: Callable[[Mapping[str, Any]], bool],
) -> None:
    """Make a facade method raise for the payloads ``when`` picks.

    Every other payload is written as usual. The message stands in
    for page text, which the review list must never hold. The patch is
    autospecced, so a call the real method would refuse fails here.
    """
    real = getattr(facade, method)

    def failing(self: object, *, payload: Mapping[str, Any]) -> object:
        if when(payload):
            raise RuntimeError("the page's text")
        return real(self, payload=payload)

    mocker.patch.object(facade, method, autospec=True, side_effect=failing)


def fresh(session: Session) -> Session:
    """Drop cached rows, so reads see what the loads wrote."""
    session.expire_all()
    return session


def by_slug[T: RootDB](session: Session, model: type[T], slug: str) -> T:
    """Read the one row with a slug, as the loads left it."""
    return (
        fresh(session)
        .scalars(select(model).where(model.__table__.c.slug == slug))
        .one()
    )


def suit(session: Session, slug: str) -> MobileSuitDB:
    return by_slug(session, MobileSuitDB, slug)


def count(session: Session, model: type[RootDB]) -> int:
    return fresh(session).scalar(select(func.count()).select_from(model)) or 0


def review_items(
    session: Session,
) -> set[tuple[int | None, str, IngestReviewReason, str]]:
    return {
        (item.fandom_page_id, item.field, item.reason, item.value)
        for item in fresh(session).scalars(select(IngestReviewItemDB))
    }


def relations(session: Session) -> set[tuple[str, MobileSuitRelationType, str]]:
    slugs = {row.id: row.slug for row in fresh(session).scalars(select(MobileSuitDB))}
    return {
        (
            slugs[row.from_mobile_suit_id],
            row.relation_type,
            slugs[row.to_mobile_suit_id],
        )
        for row in session.scalars(select(MobileSuitRelationDB))
    }


TIMESTAMPED: Final = (
    ArmamentDB,
    CharacterDB,
    ContinuityDB,
    MechanicalDesignerDB,
    MobileSuitDB,
    OrganizationDB,
    SourceDB,
    SpecSheetDB,
    WorkDB,
)
"""The tables a snapshot counts and reads ``updated_at`` from."""
_UNSTAMPED: Final = (
    CharacterAppearanceDB,
    CharacterSlugRedirectDB,
    IngestReviewItemDB,
    MobileSuitAppearanceDB,
    MobileSuitRelationDB,
    MobileSuitSlugRedirectDB,
    OrganizationAppearanceDB,
    PowerplantDB,
    SpecSheetArmamentDB,
    WorkShortNameDB,
    WorkSlugRedirectDB,
)
"""The tables a snapshot only counts."""


def snapshot(session: Session) -> dict[str, object]:
    """Every count, and when each timestamped table last changed."""
    fresh(session)
    state: dict[str, object] = {
        model.__tablename__: count(session, model)
        for model in (*TIMESTAMPED, *_UNSTAMPED)
    }
    for model in TIMESTAMPED:
        state[f"{model.__tablename__}.updated_at"] = session.scalar(
            select(func.max(model.updated_at))
        )
    # NOTE: links have no updated_at, and the test's now() never
    # moves: a link deleted and written again shows only as a new ID.
    for link in (MobileSuitDesignerDB, MobileSuitOrganizationDB, MobileSuitPilotDB):
        keys = select(*inspect(link).primary_key)
        state[f"{link.__tablename__}.keys"] = frozenset(
            tuple(row) for row in session.execute(keys)
        )
    return state
