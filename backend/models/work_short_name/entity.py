"""Entities for ``work_short_names`` (PYD-2, PYD-3)."""

import uuid

from models.base.entity import BaseEntityModel
from models.mixins.entity import IdEntityMixin, TimestampsEntityMixin


class WorkShortNameEntity(BaseEntityModel, IdEntityMixin, TimestampsEntityMixin):
    """A work's short name, as stored."""

    short_name: str
    work_id: uuid.UUID
