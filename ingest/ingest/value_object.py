"""The base of the ingest's value objects (pydantic.md PYD-2, PYD-10).

Parsed pages, infobox claims and slug plans are built once and only
read after: frozen, so pyright refuses an assignment to a field, and
validated, so a parse that builds a wrong type fails where it builds
it. Collection fields are tuples or read-only ``Mapping``s, since
frozen is shallow.
"""

from pydantic import BaseModel, ConfigDict


class ValueObject(BaseModel, frozen=True):
    """A frozen, validated value; subclasses repeat ``frozen=True``.

    pyright reads ``frozen`` only from the class keyword, so every
    subclass names it again (PYD-10).
    """

    model_config = ConfigDict(validate_default=True)
