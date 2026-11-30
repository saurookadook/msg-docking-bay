"""Load a scanned Gundam Wiki dump into the catalog, through facades.

The order follows fandom-dump-seed.md decision 15, as
fandom-people-seed.md decision 6 extends it. First the shared rows,
each step committed: sources, continuities, parts, designers, then the
site-wide review items. Then each work page commits on its own, then
each organization page (parents first), each character page, and each
unit page twice: first whole (its suit row, sheets, listings,
appearances and redirects), then its lineage, once every suit exists
for it to name. A page that fails is rolled back alone and listed for
review, and the load goes on (decision 16).

Loads only upsert (decision 17): no row is ever deleted, so a page
gone from the dump keeps its rows, and is only counted. The one
exception is a pilot or organization link's "work unknown" row, which
goes once its work is known (fandom-people-seed.md decision 10).

One module per aggregate: ``context`` holds what every step shares,
``shared`` writes sources and continuities, ``parts`` the parts and
their listings, ``designers`` the designers, ``works`` the works,
``organizations`` and ``characters`` the people, ``suits`` the suits,
``links`` a suit's pilots, organizations and designers, and ``load``
runs them in order.
"""

from ingest.loaders.fandom.context import LoadReport, PageKind
from ingest.loaders.fandom.load import load_dump
from ingest.loaders.fandom.parts import NOTE_MAX_LENGTH

__all__ = ["NOTE_MAX_LENGTH", "LoadReport", "PageKind", "load_dump"]
