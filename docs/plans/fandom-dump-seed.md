# Plan: PR 4a — seed mobile suits from a Gundam Wiki dump

Branch `feat/add-fandom-dump-ingest`, created from `main` at `762df95`. PR title:
`feat(ingest): seed mobile suits from a Gundam Wiki dump`. It expands
[Phase 3a of `data-ingestion.md`](data-ingestion.md#phase-3-gundam-wiki-ingestion-two-prs)
(PR 4), which grilling split in two: this PR is **4a**, suits and works, and **4b** adds people.

## Context

PR 3 (#18) built the ingest scaffold:

- a CLI with a `status` command;
- the schema guard;
- `run_source_job`, which records each run in `ingest_runs` under an advisory lock.

The catalog read API (PRs B to D) built every catalog entity and facade, with slug-keyed
`create_or_update` methods for its dev seed. Nothing reads the Gundam Wiki dump yet. This PR
parses the local dump and loads suits, spec sheets, parts, lineage, continuities, works and suit
appearances through those facades. After it, the API serves real data instead of the four seeded
suits.

**Facts checked in the repo and the dump:**

- **The fresh dump is on disk.**
  - `ingest/data/dumps/gundam_pages_current-2026-11-15.xml.7z` is 22 MB and holds one 169 MB
    `gundam_pages_current.xml` (MediaWiki 1.43.10, export schema 0.11).
  - It has 149,890 pages: 14,853 in ns 0, including 3,956 ns-0 redirects. The newest revision is
    `2026-11-15T21:12:48Z`.
  - The parent plan's 2022 Wayback fallback and its "4.47 GB" question no longer apply.
- **Mobile Weapon infoboxes:** 3,814 pages open with `{{Infobox/Mobile Weapon`, and 5 of them
  have a stray U+200E. Their `type` values are Suit 2,771, Ship 350, Vehicle 273, Armor 183,
  Fighter 92, Weapon 33, Worker 30, Pod 25, Man-Machine 15, Doll 8, Bit 5, plus one-offs.
  - `UnitType` (`backend/constants/catalog.py`) already holds the in-scope seven, which cover
    3,124 pages.
  - Era values include `Not Applicable/Specified` (151), blank (145) and
    `Universal Century (thunderbolt)`, a lower-case duplicate.
  - 286 in-scope titles have non-ASCII characters: `ν Ζ ΖΖ ∀ ∞ α–θ Ξ`, full-width `［ ］`, and
    `ä ö`.
- **Infobox syntax** (RX-78-2, rev 707889):
  - Lists are separated by commas or newlines, with stray trailing commas.
  - Tags such as `name [MSG]`, `[MSG II SoS]`, or a full series name (`Beam Magnum[Gundam Build
    Divers Re:RISE]`).
  - Notes as `value~note`, and episodes as `series~first~last`, sometimes open-ended (`~6~`).
  - Counts as `N × item` and `1-2 × item`.
  - Several values in one field: `turntime=1.5, 1.1~after magnet coating upgrade`.
  - `tabs=Page;Label, …`, where the first tab is the main version.
  - Character pages put `[ref:…]` markers inside values.
- **Archetype suffixes.** The `Infobox/Mobile Weapon` template reads a suffix on each `archetype`
  value:
  - `~V`/`~v` (970) puts it in the Variants row;
  - `~C`/`~c` (142) puts it under "combines into";
  - no suffix (about 1,000) puts it under "developed into".
- **Works:** there are 737 `{{Infobox/Gundam/Series` pages, 440 with `shortname`, and 7 short
  names repeat. The wiki's `Template:Series/Shortname/Link` resolves tags through the same
  `Short Name` property.
  - The `media` values are Manga 320, Game 137, Novel 96, Movie 57, OVA 45, TV Series 35,
    Variation 32, Audio Drama 6, Stage Play 3, Documentary 2 and Web Drama 1.
  - The fields include `english`, `kanji`, `era`, `japanese start` and `japanese end`.
- **Facades** (`backend/models/base/facade.py`):
  - `_upsert` is D5's `IS DISTINCT FROM` upsert, and `_upsert_slug_redirect` keys on `old_slug`.
  - Every entity's `create_or_update` conflicts on **`slug`**. Sources conflict on
    `(kind, external_id)`, and junctions on their keys.
  - Nothing upserts on `fandom_page_id`. `fandom_page_id` is unique on suits, works, people and
    parts.
- No review-list table exists, and nothing writes `work_short_names`.
- **The dev seed** (`backend/scripts/seed_dev.py`) was read by hand from this dump.
  - Its rows carry `fandom_page_id`, so a load over a seeded database matches them in place.
  - It turns redirect pages into old slugs, so `RX-78-2` becomes `rx-78-2-gundam`.
  - It refuses to run after a succeeded ingest run.
- **Ingest:**
  - `run_source_job(kind, job)` (`ingest/ingest/jobs.py`) gives the job a session on the lock's
    connection, and the job commits its own units.
  - `RunStats` holds `pages_seen`, `rows_written`, `error_count` and `watermark_at`.
  - Commands register in `ingest/ingest/commands/__init__.py`.
  - `summarize_error` (`ingest/ingest/runs.py`) gives a SQLSTATE and constraint without the
    message.
  - `statement_timeout` is 10 s.
- **Standards:**
  - SOUP-1: one module per upstream.
  - SOUP-9 and SOUP-10: a missing value or failed parse returns `None`.
  - SOUP-12: missing required fields raise, naming all of them.
  - SOUP-14: tests use real saved pages, gzipped.
  - `ingest/CLAUDE.md`: the backend owns the schema and the facades.

## Decisions (grilled 2026-11-29)

1. **Split at people.** This PR (4a) covers suits, spec sheets, parts, lineage, continuities,
   works, short names, suit appearances, the review list and `fandom seed`. **PR 4b**,
   `feat(ingest): seed characters, organizations and designers from the dump`, adds characters,
   organizations, designers, their appearances, and the pilot, organization and designer links.
   It keeps the parent plan's PR C rules: appearances first, one NULL-or-specific link per pair,
   and RESTRICT designers.
2. **Works come from the dump's Series pages.**
   - Each `{{Infobox/Gundam/Series}}` page becomes a `works` row keyed on `fandom_page_id`, with
     `title` from `english`, falling back to the page title.
   - The other fields are `title_ja` (`kanji`), `start_date` and `end_date` (`japanese start`
     and `japanese end`, ISO, otherwise `None`), and the continuity from `era`.
   - `media` maps to `work_type`: TV Series → tv_series, Movie → film, OVA → ova, Web Drama →
     ona, Manga → manga, Novel → novel, Game → video_game, anything else → other.
   - `shortname` becomes a `work_short_names` row. A short name on two pages goes to the review
     list, and neither page gets it.
   - Work relations wait for PR 6, which also enriches these rows from Wikidata rather than
     creating them.
3. **The review-list table lands in this PR**, as the first code commit (`feat(backend)`), ahead
   of its writer. `ingest/CLAUDE.md`'s "a backend PR" becomes "a backend commit or PR".
4. **Matching on page ID.** Each loaded entity's facade (suit, work, the four parts) gains
   `create_or_update_by_page_id`, which upserts on `fandom_page_id` with D5's guard. The
   slug-keyed `create_or_update` stays for the seed and for page-less parts.
5. **Slugs** (`ingest/ingest/slugs.py`, pure):
   - Fold with NFKC (full-width forms), then NFKD with combining marks dropped, then the symbol
     map, then lowercase `[a-z0-9]` runs joined by hyphens.
   - A character left outside ASCII sends the title to the review list, and no row is written.
   - **Collisions:** an existing row keeps its slug. A new or renamed row whose slug is another
     row's *current* slug gets `-<fandom_page_id>`. Among new rows in one load, the lowest page
     ID keeps the bare slug.
   - **Renames:** a row whose title changed gets the new slug, and the old one is upserted as
     its redirect.
6. **The symbol map uses English letter names:** `ν` → `nu`, `Ζ` → `zeta` (so `ΖΖ` →
   `zetazeta`), `Ξ` → `xi`, `α` → `alpha`, and on through the Greek alphabet; `∀` → `turn-a`,
   `∞` → `infinite`.
7. **Every ns-0 redirect page to a loaded page becomes an old slug.** A redirect whose slug is a
   current slug, or which two rows would both claim, goes to the review list.
8. **Lineage follows the wiki's own suffixes.**
   - Other tabs are `alternate_version_of` the first tab's page.
   - `archetype~V` gives `variant_of`, and a plain `archetype` gives `developed_from`.
   - `archetype~C` goes to the review list: there is no "component of" relation yet.
   - An unresolved name goes to the review list.
9. **Several values in one spec field.** The first value fills the base sheet. Each further
   `value~note` fills a named sheet whose `configuration` is the note as written.
10. **Units** follow the Property pages:
    - `headheight` and `height` in m;
    - `weight` and `emptyweight` in t, stored as kg;
    - `poweroutput` in kW, `turntime` in s, `maxaccel` in G, `maxspeed` in km/h and
      `sensorrange` in m;
    - `propRocketThrusters` is summed (`N × thrust`) into `total_thrust_kg`.

    An unparseable value becomes `None` (SOUP-10) and is kept in `raw_infobox`.
11. **Parts:**
    - A name that is, or redirects to, an ns-0 article (not a section) gets that page's title
      and ID. Otherwise the part has neither, and is matched by slug.
    - `N ×` and `N-M ×` fill the quantities.
    - A tag on a part is dropped; it stays in `raw_infobox`.
    - Duplicates on one sheet and mount are merged, with their counts summed.
12. **Part notes are capped at 200 characters.** A longer note goes to the review list, and the
    junction is written without a note.
13. **Appearances** come from `series`, resolved by page title through redirects, with
    `~first~last` episodes. `is_debut` is set when the work is the page's `debut`. A series that
    resolves to no work goes to the review list.
14. **Continuities** come from the distinct `era` values of suits and works, merged
    case-insensitively. `Not Applicable/Specified`, blank and `unknown` mean none. A
    `Universal Century (X)` era gets `Universal Century` as its parent.
15. **Each page commits on its own.** Before any page, sources and the review-list replacement
    for site-wide items commit, then continuities. Then each work page commits, then each suit
    page with its sheets, parts, appearances, relations and redirects. The run is marked
    succeeded only after every page.
16. **A failing page is rolled back, and the load goes on.**
    - The failure is counted in `error_count`.
    - It gets a `page_failed` review item holding `summarize_error`'s text (a SQLSTATE and
      constraint, never the message).
    - The run still succeeds, and `ingest status` shows the errors.
    - An `InfoboxError` (SOUP-12, naming every missing field) is handled the same way.
17. **Loads are upsert-only.**
    - No catalog row is ever deleted: no stale children, no gone pages, and no D2 redirect
      deletion.
    - Amend `catalog-read-api.md` D2: a stale redirect may share a slug with a row's current
      slug. That is safe, because `_first_by_slug` ranks current slugs first.
    - **Known limitation**, to revisit in PR 5: when a key changes, the old row stays. For
      example, an edited note leaves a second named sheet, and an archetype that gains `~V`
      keeps both edges.
    - Pages gone from the dump are logged and counted.
    - *Amended by PR 4b* ([`fandom-people-seed.md`](fandom-people-seed.md), decision 10): a
      pilot or organization link's work-unknown row is deleted once the pair has a
      work-specific one.
18. **The review list is replaced per page.** Each page's transaction deletes that page's items
    and writes its current ones. Site-wide items, such as duplicate short names, are replaced in
    their own step. These items are bookkeeping, not catalog data.
19. **Reading the dump** (`ingest/ingest/services/fandom_dump.py`):
    - `py7zr` extracts the single entry into a `TemporaryDirectory`.
    - `xml.etree.ElementTree.iterparse` streams it, clearing each `<page>` element.
    - It yields each page's ID, ns, title, redirect target and newest `<revision>` (ID, timestamp,
      text), so `pages_full` files work too.
    - `retrieved_at` is the 7z entry's modification time.
    - Pages are selected by infobox template and `type`, not by category, which the dump's
      wikitext lacks. This departs from the parent plan.
20. **CLI:** `python -m ingest fandom seed <dump.7z>` runs through
    `run_source_job(FANDOM_PAGE, …)`. It sets `watermark_at` to the newest revision timestamp,
    and prints pages seen, rows written, errors and review items by reason.

## Steps (one commit each)

1. **`docs(docs): plan the Gundam Wiki dump seed`.**
   - Save this plan as `docs/plans/fandom-dump-seed.md`.
   - Amend `data-ingestion.md`:
     - add `- [ ] PR 4b` to `## PRs`;
     - in 3a, cover works from Series pages, the split, upsert-only, selection by template, the
       dump's size and the suffix lineage;
     - in Phase 4, enrich works instead of creating them.
   - Amend `catalog-read-api.md` D2 (decision 17) and `ingest/CLAUDE.md` (decision 3).
2. **`feat(backend): add the ingest review list table`.**
   - The model is `models/ingest_review_item/db.py`, with these columns:
     - `id`, `source_kind`;
     - `fandom_page_id`? (NULL for site-wide items), `page_title`?;
     - `field`, `value`, `reason`;
     - `created_at`.
   - `reason` is a native enum, `IngestReviewReason`: `unresolved_name`, `unmapped_title`,
     `duplicate_short_name`, `note_too_long`, `component_archetype`, `ambiguous_redirect`,
     `missing_required` and `page_failed`.
   - It is unique on `(source_kind, fandom_page_id, field, value, reason)` with `NULLS NOT
     DISTINCT`.
   - Add a migration (ALEM-4), an entity, and a facade with `replace_for_page(kind, page_id,
     items)`, plus model and facade tests.
3. **`feat(backend): upsert catalog rows on their Gundam Wiki page ID`.**
   - Add `create_or_update_by_page_id` to the suit, work and part facades, plus
     `create_or_update_short_name` on the work facade.
   - Tests check that a no-change re-run leaves `updated_at` alone, and that a rename updates in
     place.
4. **`build(deps): add mwparserfromhell and py7zr to ingest`.** Run `uv add`, then `moon run
   ingest:lock-drift`.
5. **`feat(ingest): read pages from a Gundam Wiki dump`.** Add `services/fandom_dump.py`
   (decision 19). The fixture is a few real pages, saved gzipped, and a test helper packs them
   into a 7z.
6. **`feat(ingest): parse Gundam Wiki infoboxes into spec claims`.**
   - Add `parsers/fandom_infobox.py`, covering:
     - the value grammar, the suffixes, the model number from the title prefix and the units;
     - the Mobile Weapon and Series infoboxes.
   - Saved gzipped pages for tests: RX-78-2, RX-78-02, RX-78F00, MS-06F, MS-09R Rick Dom, MSZ-010
     ΖΖ, RX-93 ν, System-∀99, a Ship, and Mobile Suit Gundam.
7. **`feat(ingest): derive catalog slugs from page titles`.** Add `ingest/ingest/slugs.py`
   (decisions 5 to 7), tested without a database.
8. **`feat(ingest): load a Gundam Wiki dump into the catalog`.**
   - Add `ingest/ingest/loaders/fandom.py` (decisions 2, 8 to 18).
   - Integration tests cover:
     - a no-change re-load and a rename;
     - a collision and a stale redirect;
     - a failing page rolled back while the others commit;
     - review items replaced on re-load.
9. **`feat(ingest): add the fandom seed command`.** Add `commands/fandom.py`, registered as
   `fandom` with a `seed` subcommand, and a CLI test on a fixture dump.

## Risks to check during implementation

- **py7zr's current API** (step 5): check that it extracts this archive's single entry and
  exposes the entry's modification time. The spike found `bsdtar` skipped the 2022 copy's
  unnamed entry.
- **Tags versus refs and links** (step 6): `[ref:…]`, `[[links]]` and `[A]/[B]` chains must not
  be mixed up. Test the tag regex against every saved page.
- **U+200E** and other invisible characters in template and field names: strip them before
  matching.
- **The no-change guard** (steps 3 and 8): payload types must equal the stored types (`float`
  against `double precision`, `dict` against `jsonb`, `date`), or every re-load touches every
  row. Test it by counting rows whose `updated_at` moved.
- **`ON CONFLICT (fandom_page_id)` never matches a NULL**: page-less parts must take the slug
  path, or they duplicate on every load.
- **Duplicates inside one page**: the same part twice, two tabs naming one page, an archetype
  that is also a tab. Merge them before writing, or a key collides within the transaction.
- **Order across pages**: a suit's relation can name a suit whose page has not loaded yet.
  Create every suit row first, then the relations, each relation committed with its from-page.
- **Size and time**: about 3,100 suits, around 100k statements, and about 3,900 commits. Measure
  the load. If it runs past a few minutes, add a batch upsert to the facades (D4), never SQL in
  `ingest/`.
- **The dev seed's hand-made values differ from parsed ones** (`Magnet Coating`, the RX-78-2
  debut). Under upsert-only, a seeded database keeps the seed's `Magnet Coating` sheet *and*
  gains the parsed one. Note it under As built, and verify on a fresh database.
- **`raw_infobox` holds copied CC BY-SA text**: it is never served (D5). Keep it out of logs, and
  keep review `value`s to the single offending field.
- **pyright strict with mwparserfromhell and py7zr**: if either lacks types, wrap it in a small
  typed adapter rather than scattering ignores.

## Verification

Prefix moon with `export PATH="$HOME/.proto/shims:$HOME/.proto/bin:$PATH"`.

- `moon run backend:format backend:lint backend:typecheck ingest:format ingest:lint
  ingest:typecheck`: clean, with no warnings.
- `moon run backend:test ingest:test`: green, with every new line covered or deleted as
  unreachable.
- `moon run ingest:lock-drift`: no drift.
- **End to end on a fresh dev database:**
  - Run `moon run backend:migrate`, then `docker compose --profile ingest run --rm ingest fandom
    seed /app/ingest/data/dumps/gundam_pages_current-2026-11-15.xml.7z`. It exits 0 and prints
    its counts.
  - `docker compose --profile ingest run --rm ingest status` shows `succeeded` with watermark
    `2026-11-15T21:12:48+00:00`.
  - Check in `psql`:
    - RX-78-2, RX-78-02 and RX-78F00 are separate suits, each with sheets and a source revision;
    - RX-78-02 is `alternate_version_of` RX-78-2;
    - the Rick Dom is `variant_of` the Dom;
    - *Witch from Mercury* and *GQuuuuuuX* suits load;
    - the `Ad Stella` and `Universal Century (GQ)` continuities exist;
    - suits appear in *Mobile Suit Gundam*.
  - Run the seed again: no new rows, and no `updated_at` later than the first run's finish.
  - `GET /api/mobile-suits/rx-78-2-gundam` and `GET /api/mobile-suits/rx-78-2` both return the
    RX-78-2.
  - Count review items by reason, and spot-check ten.

## As built (2026-11-29)

### Commits that differ from the plan

- **`build(docker): add gcc to the ingest build stages`** is an extra commit, ahead of the
  dependency commit. mwparserfromhell 0.7.2 has no cp314 wheels, so it builds from its sdist.
  `ingest-base` installs gcc and libc6-dev. `ingest-prod` copies the built venv, so it carries
  the C tokenizer without a compiler.
- **Step 3 also added** `get_slug_keys()` (a `SlugKey` per row: ID, page ID and slug; first
  named `get_all_slug_keys`, renamed in review) on the suit, work and part facades, and
  `WorkShortNameEntity`. The slug planner reads every row's slug through them.
- **Five follow-up commits**, each fixing what the real-dump run found:
  - `fix(ingest): drop a model number written flush against a Japanese name`: `MS-09ドム`
    becomes `ドム`.
  - `fix(ingest): find an infobox the wikitext parser reads as text`. On five pages, the Turn A
    and Epsy Gundams among them, mwparserfromhell reads the whole page as text. A page that
    opens with a template is retried on its balanced `{{...}}` span.
  - `fix(ingest): merge eras that differ only in spelling`. `Universal_Century_(Thunderbolt)`
    was written twice per load, so a no-change re-load moved its `updated_at`. Eras now merge on
    their slug.
  - `feat(backend): allow a zero quantity to start a range` (decided 2026-11-29). The wiki
    writes `0-2 x` for "up to two". `quantity_min_positive` becomes
    `quantity_min_positive_unless_range` on both armament and powerplant listings:
    `quantity_min > 0 OR (quantity_min = 0 AND COALESCE(quantity_max, 0) > 0)`. A bare `0` and
    `0-0` are still refused.
  - `fix(ingest): drop counts and dates the catalog would refuse`. A bare `0 x`, `0-0 x` or a
    backwards range is read as no count. An end date before the start (Dr. Acguy) is dropped.

### Departures in the code

- **The loader is a scan and a package.** `loaders/fandom_pages.py` is a pure scan: titles,
  redirects and parsed infoboxes, page text dropped. `loaders/fandom/` writes through the
  facades, one module per aggregate (`context`, `shared`, `parts`, `works`, `suits`, and
  `load`, which runs them). `fandom seed` scans before it takes the run lock.
- **Order within decision 15:** sources, continuities, then parts, each committed. Then the
  site-wide review list is replaced, once, after every slug and redirect plan is made. Parts
  are written once per load, with a savepoint per part; a part that fails becomes a site-wide
  `page_failed` item.
- **Parts:** a paged part is named after its page title. A part with no page, whose slug is a
  paged part's, joins that part. Part slugs collide and suffix like suits, but parts have no
  redirect table, so a renamed part's old slug is not kept. Parts listed twice in one slot add
  their counts only when both are given, and join distinct notes with a semicolon.
- **Parser details:**
  - `remoteArmaments` has no mount, so it is not loaded.
  - `bodyframe` maps to `MaterialUse.FRAME`.
  - `maxspeed` noted `knots` is converted, and converted values are rounded to 6 places.
  - The base sheet's `raw_infobox` holds every field except names and presentation
    (`NOT_RAW`). A named sheet's holds only its own entries.
  - `name_ja` is the first comma- or line-separated part of `kanji` written in Japanese,
    without the model number before it.
  - Title keys fold NFKC, so a full-width comma matches.
- **Review values:** `missing_required` holds the page title, since the table refuses an empty
  value. `rows_written` counts upserts issued, including ones the guard left unchanged.
- **The fixture** is 23 real pages trimmed to their infoboxes, for licensing. The dump-reader
  test patches the entry time. `bound_connection()` in `ingest/runs.py` lets the CLI run on a
  test's connection.

### Review fixes (2026-11-29)

The comprehensive review kept 110 findings, and every one chosen was fixed. These change what
the decisions above say:

- **Decision 15:** a unit page's first pass writes it whole: the suit row with its sheets,
  listings, appearances and redirects, in one commit. Only lineage waits for the second pass,
  so a page that fails leaves no bare suit row. A lineage failure rolls back that page's
  relations alone.
- **Decision 7:** a renamed row's old slug that a wiki redirect claims for another page is
  kept by neither. It goes to the review list as `ambiguous_redirect`.
- **Decision 5, refined:** non-ASCII punctuation and separators (an en dash, a curly
  apostrophe, `〈 〉`, a katakana middle dot) are word breaks, not a reason to send the title to
  review. Punctuation is never a letter, so a break guesses nothing. This keeps about 20 real
  suits and works in the catalog.
- **Decision 10:** `total_thrust_kg` is always the sum of the itemised thrusters (SOUP-13).
  A page's own `Total=` or `~total` entry is left out, and stays in `raw_infobox`. A value
  that is only a total is that one number. The re-seed changed 3 sheets.
- **Decision 11:** equipment and material listings drop their counts, because
  `spec_sheet_equipment` and `spec_sheet_materials` have no quantity columns. Armament and
  powerplant listings keep them. Issue #41 tracks adding them.
- **Decisions 12 and 16, review values:** `note_too_long` holds the note itself. A failed
  part's site-wide `page_failed` holds the error summary, with the part's name in
  `page_title`. The item key now includes `page_title`, so two parts failing alike are two
  items. The table gains `updated_at` (RDB-17), and the facade refuses an item key that isn't
  an item column (SQLA-26).
- **Dump reader:** an entry name that is absolute or holds `..` is refused before
  extraction. Revision times are normalised to UTC. A `<redirect>` with no title fails.
  `FandomDumpError` lives in `ingest/errors.py`.
- **Types:** the parsed values (dump pages, infobox claims, the scan, slug plans) are frozen
  Pydantic models on a shared `ValueObject` base (PYD-2, PYD-10). Pairs became their own
  values: `Quantity`, `Episodes`, `Redirect`. `InvalidPage` holds the missing field names.
  Two classes stay dataclasses: `LoadReport`, a counter like `RunStats`, and the loader's
  per-kind `_KindSpec`, a table of functions. `positive_unless_range` is built from Core
  constructs (SQLA-24).
- **Episodes:** a last episode with no first, or before it, is dropped by the parser, not the
  loader.

### Verified on the 2026-11-15 dump (dev database, over the dev seed)

The end-to-end run used the dev database as it stood, with the dev seed's four suits and five
works, rather than a fresh one. All of the seed's rows matched on page ID; none was
duplicated.

- **First and second load:** 149,890 pages seen and 19 errors, the pages whose infobox has no
  `type`. The second load wrote no new row and moved no `updated_at`. After the review fixes,
  the first re-seed changed only the 3 sheets whose stated thrust total differed from the sum.
  Every suit has a sheet. The next re-seed again moved nothing.
- **Catalog:** 3,185 suits, 752 works, 3,290 sheets and 25 continuities. Ad Stella holds 46
  suits, and `Universal Century (GQ)` holds 25 under its parent.
- **API:** `/api/mobile-suits/rx-78-2` serves the RX-78-2, and the Turn A and Epsy Gundams load.
- **Review list:** 716 items:

  | Reason | Items |
  | --- | --- |
  | `unresolved_name` | 511 |
  | `component_archetype` | 127 |
  | `unmapped_title` | 45 |
  | `missing_required` | 19 |
  | `duplicate_short_name` | 7 |
  | `ambiguous_redirect` | 7 |

- **Known, as planned:** the RX-78-2 keeps the seed's own `Magnet Coating` sheet beside the
  parsed `after magnet coating upgrade` one (decision 17). Its `debut`, `Gundam Rising`, is an
  episode page, so it resolves to no work.
