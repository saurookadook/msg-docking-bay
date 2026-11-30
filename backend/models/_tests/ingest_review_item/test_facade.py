import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from _factories.ingest_review_item.db import IngestReviewItemDBFactory
from constants.catalog import IngestReviewReason, SourceKind
from models.ingest_review_item.db import IngestReviewItemDB
from models.ingest_review_item.facade import IngestReviewItemFacade

FANDOM = SourceKind.FANDOM_PAGE
UNRESOLVED = IngestReviewReason.UNRESOLVED_NAME


def stored(test_db_session: Session) -> list[tuple[int | None, str]]:
    return [
        (page_id, value)
        for page_id, value in test_db_session.execute(
            select(
                IngestReviewItemDB.fandom_page_id, IngestReviewItemDB.value
            ).order_by(
                IngestReviewItemDB.fandom_page_id,
                IngestReviewItemDB.value,
                IngestReviewItemDB.id,
            )
        )
    ]


class TestReplaceForPage:
    def test_replace_for_page_writes_the_items_under_the_page(
        self, test_db_session: Session
    ) -> None:
        items = IngestReviewItemFacade(db_session=test_db_session).replace_for_page(
            source_kind=FANDOM,
            fandom_page_id=2586,
            items=[
                {
                    "field": "pilot",
                    "page_title": "RX-78-2 Gundam",
                    "reason": UNRESOLVED,
                    "value": "Mercury Promenade",
                },
                {
                    "field": "archetype",
                    "page_title": "RX-78-2 Gundam",
                    "reason": IngestReviewReason.COMPONENT_ARCHETYPE,
                    "value": "FF-X7 Core Fighter",
                },
            ],
        )

        assert [(item.field, item.value) for item in items] == [
            ("pilot", "Mercury Promenade"),
            ("archetype", "FF-X7 Core Fighter"),
        ]
        assert {item.fandom_page_id for item in items} == {2586}
        assert {item.source_kind for item in items} == {FANDOM}

    def test_replace_for_page_replaces_only_that_pages_items(
        self, test_db_session: Session
    ) -> None:
        IngestReviewItemDBFactory(fandom_page_id=2586, value="Old pilot")
        IngestReviewItemDBFactory(fandom_page_id=7305, value="Zaku pilot")
        IngestReviewItemDBFactory(fandom_page_id=None, value="MSV-R")
        test_db_session.flush()

        IngestReviewItemFacade(db_session=test_db_session).replace_for_page(
            source_kind=FANDOM,
            fandom_page_id=2586,
            items=[{"field": "pilot", "reason": UNRESOLVED, "value": "New pilot"}],
        )

        assert stored(test_db_session) == [
            (2586, "New pilot"),
            (7305, "Zaku pilot"),
            (None, "MSV-R"),
        ]

    def test_replace_for_page_replaces_the_site_wide_items(
        self, test_db_session: Session
    ) -> None:
        IngestReviewItemDBFactory(fandom_page_id=None, value="MSV-R")
        IngestReviewItemDBFactory(fandom_page_id=2586, value="Old pilot")
        test_db_session.flush()

        IngestReviewItemFacade(db_session=test_db_session).replace_for_page(
            source_kind=FANDOM, fandom_page_id=None, items=[]
        )

        assert stored(test_db_session) == [(2586, "Old pilot")]

    def test_replace_for_page_leaves_other_source_kinds_alone(
        self, test_db_session: Session
    ) -> None:
        IngestReviewItemDBFactory(
            source_kind=SourceKind.WIKIDATA_ITEM, fandom_page_id=None, value="Q1"
        )
        test_db_session.flush()

        IngestReviewItemFacade(db_session=test_db_session).replace_for_page(
            source_kind=FANDOM, fandom_page_id=None, items=[]
        )

        assert stored(test_db_session) == [(None, "Q1")]

    def test_replace_for_page_writes_a_repeated_item_once(
        self, test_db_session: Session
    ) -> None:
        item = {"field": "pilot", "reason": UNRESOLVED, "value": "Mercury Promenade"}

        items = IngestReviewItemFacade(db_session=test_db_session).replace_for_page(
            source_kind=FANDOM, fandom_page_id=2586, items=[item, item]
        )

        assert len(items) == 1
        assert stored(test_db_session) == [(2586, "Mercury Promenade")]

    @pytest.mark.parametrize(
        "key",
        ["note", "fandom_page_id", "source_kind"],
        ids=["unknown", "a key", "kind"],
    )
    def test_replace_for_page_rejects_an_item_key_it_does_not_take(
        self, test_db_session: Session, key: str
    ) -> None:
        """SQLA-26: an item holds only the columns an item may set."""
        IngestReviewItemDBFactory(fandom_page_id=2586)
        test_db_session.flush()
        item = {"field": "series", "reason": UNRESOLVED, "value": "MSG", key: 1}

        with pytest.raises(ValueError, match=f"Not item columns.*: {key}"):
            IngestReviewItemFacade(db_session=test_db_session).replace_for_page(
                source_kind=FANDOM, fandom_page_id=2586, items=[item]
            )

        assert stored(test_db_session) != []
