import uuid
from datetime import datetime
from typing import Any

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from _factories.ingest_review_item.db import IngestReviewItemDBFactory
from constants.catalog import IngestReviewReason, SourceKind
from models._tests.integrity import violated_constraint
from models.ingest_review_item.db import IngestReviewItemDB

ITEM_ID = uuid.UUID("019ad0b1-5c00-7a1e-9d3a-1f2e3d4c5b01")


class TestIngestReviewItemDB:
    def test_round_trips_every_column(
        self, test_db_session: Session, mock_utcnow: datetime
    ) -> None:
        IngestReviewItemDBFactory(
            id=ITEM_ID,
            fandom_page_id=2586,
            field="archetype",
            page_title="RX-78-2 Gundam",
            reason=IngestReviewReason.COMPONENT_ARCHETYPE,
            source_kind=SourceKind.FANDOM_PAGE,
            value="FF-X7 Core Fighter",
        )
        test_db_session.commit()
        test_db_session.expunge_all()

        item = test_db_session.execute(
            select(IngestReviewItemDB).where(IngestReviewItemDB.id == ITEM_ID)
        ).scalar_one()

        assert item.created_at == mock_utcnow
        assert item.updated_at == mock_utcnow
        assert item.fandom_page_id == 2586
        assert item.field == "archetype"
        assert item.page_title == "RX-78-2 Gundam"
        assert item.reason is IngestReviewReason.COMPONENT_ARCHETYPE
        assert item.source_kind is SourceKind.FANDOM_PAGE
        assert item.value == "FF-X7 Core Fighter"

    def test_allows_a_site_wide_item_with_no_page(
        self, test_db_session: Session
    ) -> None:
        IngestReviewItemDBFactory(
            fandom_page_id=None,
            field="shortname",
            page_title=None,
            reason=IngestReviewReason.DUPLICATE_SHORT_NAME,
            value="MSV-R",
        )

        test_db_session.flush()

    @pytest.mark.parametrize(
        "fandom_page_id", [2586, None], ids=["on a page", "site-wide"]
    )
    def test_rejects_a_repeated_item(
        self, test_db_session: Session, fandom_page_id: int | None
    ) -> None:
        """NULLS NOT DISTINCT: a site-wide item cannot repeat either."""
        IngestReviewItemDBFactory(fandom_page_id=fandom_page_id)
        test_db_session.flush()
        IngestReviewItemDBFactory(fandom_page_id=fandom_page_id)

        with pytest.raises(IntegrityError) as exc_info:
            test_db_session.flush()

        assert violated_constraint(exc_info.value) == (
            "23505",
            "ingest_review_items_item_key",
        )

    def test_allows_one_site_wide_item_for_two_titles(
        self, test_db_session: Session
    ) -> None:
        """Two parts failing with the same error are two items."""
        for title in ("Beam Saber", "Beam Rifle"):
            IngestReviewItemDBFactory(
                fandom_page_id=None,
                field="armament",
                page_title=title,
                reason=IngestReviewReason.PAGE_FAILED,
                value="23514 ck_armaments_name_not_empty",
            )

        test_db_session.flush()

    def test_the_reason_type_holds_every_reason(self, test_db_session: Session) -> None:
        labels = test_db_session.scalars(
            text("SELECT unnest(enum_range(NULL::ingest_review_reason))::text")
        ).all()

        assert labels == [reason.value for reason in IngestReviewReason]

    @pytest.mark.parametrize(
        "reason",
        [
            IngestReviewReason.UNEXPECTED_KIND,
            IngestReviewReason.MISSING_APPEARANCE,
            IngestReviewReason.PARENT_CYCLE,
        ],
    )
    def test_stores_a_people_link_reason(
        self, test_db_session: Session, reason: IngestReviewReason
    ) -> None:
        IngestReviewItemDBFactory(reason=reason)
        test_db_session.flush()

        stored = test_db_session.scalars(select(IngestReviewItemDB.reason)).one()

        assert stored is reason

    def test_allows_one_value_for_two_reasons(self, test_db_session: Session) -> None:
        IngestReviewItemDBFactory(reason=IngestReviewReason.UNRESOLVED_NAME)
        IngestReviewItemDBFactory(reason=IngestReviewReason.NOTE_TOO_LONG)

        test_db_session.flush()

    @pytest.mark.parametrize(
        ("overrides", "constraint"),
        [
            ({"field": ""}, "ck_ingest_review_items_field_not_empty"),
            ({"page_title": ""}, "ck_ingest_review_items_page_title_not_empty"),
            ({"value": ""}, "ck_ingest_review_items_value_not_empty"),
            ({"fandom_page_id": 0}, "ck_ingest_review_items_fandom_page_id_positive"),
        ],
    )
    def test_rejects_invalid_values(
        self, test_db_session: Session, overrides: dict[str, Any], constraint: str
    ) -> None:
        IngestReviewItemDBFactory(**overrides)

        with pytest.raises(IntegrityError) as exc_info:
            test_db_session.flush()

        assert violated_constraint(exc_info.value) == ("23514", constraint)
