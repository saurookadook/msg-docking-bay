# pyright: reportIncompatibleVariableOverride=false
"""The ``IngestReviewItemDB`` factory (PYTEST-11)."""

from uuid import uuid7

from factory.alchemy import SQLAlchemyModelFactory
from factory.declarations import LazyFunction

from _factories.base_meta import BaseMetaFactory
from _factories.mixins.timestamps import TimestampsDBMixinFactory
from constants.catalog import IngestReviewReason, SourceKind
from db.db_session_manager import DBSessionManager
from models.ingest_review_item.db import IngestReviewItemDB


class IngestReviewItemDBFactory(
    TimestampsDBMixinFactory,
    SQLAlchemyModelFactory,
    metaclass=BaseMetaFactory[IngestReviewItemDB],
):
    """Build a pilot name on the RX-78-2's page that matched nothing."""

    class Meta:
        model = IngestReviewItemDB
        sqlalchemy_session = DBSessionManager().scoped_session

    id = LazyFunction(uuid7)
    fandom_page_id = 2586
    field = "pilot"
    page_title = "RX-78-2 Gundam"
    reason = IngestReviewReason.UNRESOLVED_NAME
    source_kind = SourceKind.FANDOM_PAGE
    value = "Mercury Promenade"
