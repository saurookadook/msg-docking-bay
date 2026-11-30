import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from _factories.mobile_suit.db import MobileSuitDBFactory
from _factories.mobile_suit_appearance.db import MobileSuitAppearanceDBFactory
from _factories.mobile_suit_organization.db import MobileSuitOrganizationDBFactory
from _factories.organization.db import OrganizationDBFactory
from _factories.organization_appearance.db import OrganizationAppearanceDBFactory
from _factories.source.db import SourceDBFactory
from _factories.work.db import WorkDBFactory
from constants.catalog import MobileSuitOrganizationRole
from models.mobile_suit_organization.db import MobileSuitOrganizationDB
from models.mobile_suit_organization.facade import MobileSuitOrganizationFacade

MISSING_ID = uuid.UUID("019a1984-0750-7142-aedd-7529c2f000ff")


class TestMobileSuitOrganizationFacadeReads:
    def test_get_for_suit_with_no_organizations(self, test_db_session: Session) -> None:
        """An unknown suit has none; the caller owns the 404."""
        assert (
            MobileSuitOrganizationFacade(db_session=test_db_session).get_for_suit(
                MISSING_ID
            )
            == []
        )

    def test_get_links_for_suits_with_an_empty_page(
        self, test_db_session: Session
    ) -> None:
        """An empty page runs no query and has no links."""
        assert (
            MobileSuitOrganizationFacade(
                db_session=test_db_session
            ).get_links_for_suits([], link_filters=[])
            == {}
        )

    def test_get_links_for_suits_applies_the_filters(
        self, test_db_session: Session
    ) -> None:
        federation = OrganizationDBFactory()
        rx_78_2_gundam = MobileSuitDBFactory()
        source = SourceDBFactory()
        test_db_session.flush()
        for role in (
            MobileSuitOrganizationRole.MANUFACTURER,
            MobileSuitOrganizationRole.OPERATOR,
        ):
            test_db_session.add(
                MobileSuitOrganizationDB(
                    mobile_suit_id=rx_78_2_gundam.id,
                    organization_id=federation.id,
                    role=role,
                    source_id=source.id,
                )
            )
        test_db_session.commit()

        links = MobileSuitOrganizationFacade(
            db_session=test_db_session
        ).get_links_for_suits(
            [rx_78_2_gundam.id],
            link_filters=[
                MobileSuitOrganizationDB.role == MobileSuitOrganizationRole.OPERATOR
            ],
        )

        assert [link.role for link in links[rx_78_2_gundam.id]] == [
            MobileSuitOrganizationRole.OPERATOR
        ]


class TestMobileSuitOrganizationFacadeCreateOrUpdate:
    def test_keys_on_the_role(self, test_db_session: Session) -> None:
        """A rerun finds its link; another role is another link."""
        federation = OrganizationDBFactory()
        rx_78_2_gundam = MobileSuitDBFactory()
        source = SourceDBFactory()
        test_db_session.commit()
        facade = MobileSuitOrganizationFacade(db_session=test_db_session)
        payload = {
            "mobile_suit_id": rx_78_2_gundam.id,
            "organization_id": federation.id,
            "role": MobileSuitOrganizationRole.MANUFACTURER,
            "source_id": source.id,
            "work_id": None,
        }

        first = facade.create_or_update(payload=payload)
        rerun = facade.create_or_update(payload=payload)
        operator = facade.create_or_update(
            payload={**payload, "role": MobileSuitOrganizationRole.OPERATOR}
        )

        assert rerun.id == first.id
        assert operator.id != first.id


class TestMobileSuitOrganizationFacadeDeleteUnknownWork:
    def test_delete_unknown_work_deletes_only_the_links_row(
        self, test_db_session: Session
    ) -> None:
        """Another role's, or another work's, row is not this link's."""
        federation = OrganizationDBFactory()
        rx_78_2_gundam = MobileSuitDBFactory()
        source = SourceDBFactory()
        gundam = WorkDBFactory()
        test_db_session.flush()
        OrganizationAppearanceDBFactory(
            organization_id=federation.id, source_id=source.id, work_id=gundam.id
        )
        MobileSuitAppearanceDBFactory(
            mobile_suit_id=rx_78_2_gundam.id, source_id=source.id, work_id=gundam.id
        )
        test_db_session.flush()
        link = {
            "mobile_suit_id": rx_78_2_gundam.id,
            "organization_id": federation.id,
            "source_id": source.id,
        }
        MobileSuitOrganizationDBFactory(
            role=MobileSuitOrganizationRole.OPERATOR, **link
        )
        specific = MobileSuitOrganizationDBFactory(
            role=MobileSuitOrganizationRole.OPERATOR, work_id=gundam.id, **link
        )
        manufacturer = MobileSuitOrganizationDBFactory(
            role=MobileSuitOrganizationRole.MANUFACTURER, **link
        )
        test_db_session.flush()

        deleted = MobileSuitOrganizationFacade(
            db_session=test_db_session
        ).delete_unknown_work(
            mobile_suit_id=rx_78_2_gundam.id,
            organization_id=federation.id,
            role=MobileSuitOrganizationRole.OPERATOR,
        )

        left = test_db_session.scalars(select(MobileSuitOrganizationDB.id)).all()
        assert deleted == 1
        assert sorted(left) == sorted([specific.id, manufacturer.id])

    def test_delete_unknown_work_deletes_nothing_without_one(
        self, test_db_session: Session
    ) -> None:
        federation = OrganizationDBFactory()
        rx_78_2_gundam = MobileSuitDBFactory()
        source = SourceDBFactory()
        gundam = WorkDBFactory()
        test_db_session.flush()
        OrganizationAppearanceDBFactory(
            organization_id=federation.id, source_id=source.id, work_id=gundam.id
        )
        MobileSuitAppearanceDBFactory(
            mobile_suit_id=rx_78_2_gundam.id, source_id=source.id, work_id=gundam.id
        )
        test_db_session.flush()
        specific = MobileSuitOrganizationDBFactory(
            mobile_suit_id=rx_78_2_gundam.id,
            organization_id=federation.id,
            role=MobileSuitOrganizationRole.OPERATOR,
            source_id=source.id,
            work_id=gundam.id,
        )
        test_db_session.flush()

        deleted = MobileSuitOrganizationFacade(
            db_session=test_db_session
        ).delete_unknown_work(
            mobile_suit_id=rx_78_2_gundam.id,
            organization_id=federation.id,
            role=MobileSuitOrganizationRole.OPERATOR,
        )

        left = test_db_session.scalars(select(MobileSuitOrganizationDB.id)).all()
        assert deleted == 0
        assert left == [specific.id]


class TestMobileSuitOrganizationFacadeCreateOrUpdateUnknownWork:
    def test_create_or_update_unknown_work_when_the_role_has_a_work(
        self, test_db_session: Session
    ) -> None:
        """Another role's known work does not count."""
        federation = OrganizationDBFactory()
        rx_78_2_gundam = MobileSuitDBFactory()
        source = SourceDBFactory()
        gundam = WorkDBFactory()
        test_db_session.flush()
        OrganizationAppearanceDBFactory(
            organization_id=federation.id, source_id=source.id, work_id=gundam.id
        )
        MobileSuitAppearanceDBFactory(
            mobile_suit_id=rx_78_2_gundam.id, source_id=source.id, work_id=gundam.id
        )
        test_db_session.flush()
        link = {
            "mobile_suit_id": rx_78_2_gundam.id,
            "organization_id": federation.id,
            "source_id": source.id,
        }
        MobileSuitOrganizationDBFactory(
            role=MobileSuitOrganizationRole.OPERATOR, work_id=gundam.id, **link
        )
        test_db_session.flush()
        facade = MobileSuitOrganizationFacade(db_session=test_db_session)

        operator = facade.create_or_update_unknown_work(
            payload={**link, "role": MobileSuitOrganizationRole.OPERATOR}
        )
        manufacturer = facade.create_or_update_unknown_work(
            payload={**link, "role": MobileSuitOrganizationRole.MANUFACTURER}
        )

        assert operator is None
        assert manufacturer is not None
        assert manufacturer.work_id is None
