# Plan: Data ingestion from Gundam Wiki (Fandom) + Wikimedia

## PRs

- [x] PR 1: `docs(docs): add ingestion plan, spike findings and ADR`
- [x] PR 2a: `feat(backend): add catalog foundations, works and provenance tables`
- [x] PR 2b: `feat(backend): add mobile suit, spec sheet and part tables`
- [x] PR 2c: `feat(backend): add character, organization and designer tables`
- [x] PR 3: `feat(ingest): add the ingest service scaffold`
- [x] PR 4: `feat(ingest): seed mobile suits from a Gundam Wiki dump`
- [x] PR 4b: `feat(ingest): seed characters, organizations and designers from the dump`
- [ ] PR 5: `feat(ingest): sync Gundam Wiki changes through the MediaWiki API`
- [ ] PR 6: `feat(ingest): ingest works from Wikimedia`
- [ ] PR 7: `feat(ingest): schedule ingestion and surface attribution`

## Context

`docs/research/notes/crawlable-sites.md` and its synthesis `docs/research/trusted-gundam-data-sources.md`
conclude that Docking Bay's data should come from **dumps and APIs, not HTML crawling**:

- **Gundam Wiki (gundam.fandom.com)**: mobile suits, versions, pilots, appearances. CC BY-SA 3.0 text.
  Seeded from a manually downloaded XML dump. The Fandom Terms of Use require written permission for
  any automated access, so `api.php` delta sync waits for that permission (Phase 0).
  Fandom HTML returned 402 (probably Cloudflare), so HTML scraping is out.
- **Continuities** come from the Gundam Wiki's infobox `era` values. Wikidata has no confirmed
  continuity property.
- **Wikidata + Wikipedia**: works (series, films, OVAs), dates, cross-IDs. Wikidata is CC0
  (still to confirm), Wikipedia is CC BY-SA. Requests need an identified User-Agent (2026 rate limits).

**Scope:** Fandom and Wikimedia only. MAHQ and Gundam Unofficial are left for later (see the end).
Ingestion runs as a **separate service** and does batch work only. The API reads from Postgres and never
calls an upstream for a visitor.

**Caveat from the research:** none of the endpoints, rate limits, robots.txt files or infobox fields were
tested live. That is why Phase 0 is a verification spike.

## Architecture decisions

- **New `ingest/` uv project**, a moon project alongside `backend/`. It depends on the backend package by
  path (`msg-docking-bay-backend = { path = "../backend", editable = true }`), so it reuses `db/`
  (`BaseDB`, `DBSessionManager`), `models/`, `constants/`, `config/` and `utils/logging` instead of
  copying them. Ingest's own code sits under a single `ingest` package (`ingest/ingest/`), because the
  editable install puts the backend's top-level packages on `sys.path` and flat names would clash.
- **Migrations stay in `backend/db/migrations`**, with one Alembic history. The ingest service only
  writes rows.
- **Upstream modules follow the standards:** one module per upstream at `ingest/ingest/services/<upstream>.py`
  (HTTPX-2, SOUP-1), with an explicit User-Agent and timeout (SOUP-3, HTTPX-3), one module error type
  (HTTPX-4) and no live calls in tests (HTTPX-11, using saved fixtures as in SOUP-14).
- **Data model**, detailed in [`phase-1-catalog-schema.md`](phase-1-catalog-schema.md):
  + `mobile_suits` with typed lineage edges (`mobile_suit_relations`).
  + Per-source, per-configuration `spec_sheets`.
  + Part entities: armaments, equipment, materials, powerplants.
  + `characters`, `organizations` and `mechanical_designers`, with appearance junctions.
  + `continuities`, `works` (with `work_relations`), `sources` and `ingest_runs`.

  The tables store facts plus attribution. Copied prose is avoided to limit share-alike obligations, and no images are ingested.
- **Runtime:** a CLI (`python -m ingest <source> <mode>`), run through an `ingest` Compose service under a
  `profiles: [ingest]` profile and a `moon run ingest:<task>` task. Scheduling comes in the last phase.

## Phases, commit checkpoints and PRs

Each phase is **one PR off `main`**. The PR title follows the commit-subject format (GIT-5) and the PR
fills in `.github/pull_request_template.md`. The "Checkpoint" lines mark where a commit belongs. Commits are made by hand, not by an
agent: at each checkpoint the agent stops and reports what changed and how it was verified. The commit messages below are
suggestions.

### Phase 0: Verification spike (docs only)
>
> **Done** (2026-10-31): see [`ingestion-spike.md`](../research/notes/ingestion-spike.md). The Fandom Terms
> of Use require written permission for automated access. **Every Fandom API step in this plan is gated
> on that permission being on file in `docs/research/notes/fandom/`.** Without it, use only manually
> downloaded dumps.

Branch `docs/add-ingestion-spike-findings`. Run these from a normal network (the research sandbox could not reach any of these hosts).

1. Check gundam.fandom.com `robots.txt` and the Fandom ToS scraping clause. Check `api.php?meta=siteinfo&siprop=rightsinfo` for the license.
2. Run `action=parse&page=RX-78-2_Gundam&prop=wikitext` to get the infobox template name and its parameters. Sample about 10 suits across timelines.
3. Check whether a Special:Statistics dump is available and how fresh it is. If none is available, request one through Special:Contact or the wiki's admins and stop. Make no API requests without written permission.
4. Look up Wikimedia's numeric rate limits for identified clients. Run a Wikidata SPARQL test that counts Gundam works and timelines. Confirm the CC0 license.
5. Save sample responses as test fixtures for later phases.

- **Checkpoint → commit** `docs(docs): record ingestion verification spike findings` (adds `docs/research/notes/ingestion-spike.md`).
- **Checkpoint → commit** `docs(docs): record the data ingestion architecture decision` (adds `docs/decisions/0002-data-ingestion.md`, an ADR covering the separate service, sources, claims model and licensing).
- **PR 1:** `docs(docs): add ingestion spike findings and ADR`.

### Phase 1: Catalog schema (backend)

**Detailed plan: [`phase-1-catalog-schema.md`](phase-1-catalog-schema.md).** Design review replaced the
original `mobile_suit` → `suit_version` → `spec_claim` sketch:

- **Mobile suits** are nodes with typed edges (`variant_of`, `developed_from`, `upgrade_of`,
  `alternate_version_of`). Families come from recursive queries, with no graph extension.
- **Specs** are typed `spec_sheets`, one per suit, source and configuration, in SI units with a
  `raw_infobox` JSONB. `spec_claim` was a generic key-value table, which RDB-5 forbids.
- **Parts and people are entities.** Armaments, equipment, materials, powerplants, characters,
  organizations and mechanical designers each get a table and junctions. Appearance junctions record
  which series each one belongs to.
- **Models live in `backend/models/<entity>/db.py`** (PY-5, SQLA-4), not `backend/db/models/`.
  Each table's migration is committed with its model (ALEM-4).
- **Three PRs**, and entities and facades wait until Phase 3:
  + **PR 2a:** foundations, works and provenance.
  + **PR 2b:** mobile suits, spec sheets and parts.
  + **PR 2c:** characters, organizations and designers.

### Phase 2: Ingest service scaffold

**Detailed plan: [`phase-2-ingest-service.md`](phase-2-ingest-service.md).** Branch
`feat/add-ingest-service`. Design review changed three things from the original sketch:

- **Layout:** ingest code lives in one `ingest` package (`ingest/ingest/`) and imports the backend's
  models, constants, config, DB session and logging. The backend's test fixtures and factories are
  reused too.
- **No HTTP config yet:** `INGEST_USER_AGENT`, the rate limits and the User-Agent builder arrive with
  the first upstream module (Phase 3b or 4), as ENV-1 asks. Phase 2 adds no env vars.
- **A schema guard, not a Compose dependency on migrations:** the CLI refuses to run unless the
  database is at the Alembic head. Run tracking holds an advisory lock so one source kind runs at a
  time, and marks rows left `running` by a crash as abandoned.
- **Checkpoints:** `chore(repo): add the ingest scope to commit conventions` → `build(ingest): scaffold
  the ingest uv project` → `feat(ingest): refuse to run against an unmigrated database` →
  `feat(ingest): record each run in ingest_runs` → `feat(ingest): add the ingest CLI with a status
  command` → `build(docker): add the ingest service to Compose`.
- **PR 3:** `feat(ingest): add the ingest service scaffold`.

### Parallel track: catalog read API

**Detailed plan: [`catalog-read-api.md`](catalog-read-api.md).** Read routes for the catalog, plus the
generated API contract, so frontend work can start before a real dump is loaded. It needs no dump.
Four parts touch this plan:

- It creates the entities and facades that 3a's loader writes through.
- It sets the slug rules the loader must follow.
- It adds `fandom_page_id` to four tables.
- It takes over Phase 5's per-record attribution.

The rules are folded into 3a and Phase 5 below.

### Phase 3: Gundam Wiki ingestion (two PRs)

**3a. Seed from the dump.** **Detailed plan for PR 4: [`fandom-dump-seed.md`](fandom-dump-seed.md).**
Grilling (2026-11-29) changed the points below. Where they disagree with the bullets that follow,
they win:

- **Two PRs, split at people.** PR 4 loads suits, spec sheets, parts, lineage, continuities, works,
  short names and suit appearances, along with the review list and the `fandom seed` command.
  PR 4b loads characters, organizations and designers, their appearances, and the pilot,
  organization and designer links. The PR C rules below apply to it.
- **Works come from the dump's `{{Infobox/Gundam/Series}}` pages**, keyed on `fandom_page_id`.
  Their `shortname` values fill `work_short_names`. Phase 4 enriches these rows instead of
  creating them.
- **The fresh dump is 169 MB unpacked**, so the 4.47 GB question is moot. `py7zr` extracts it to
  a temporary directory. Pages are selected by infobox template and `type`, not by category:
  categories come from templates, so they are not in the dump's wikitext.
- **Loads are upsert-only.** No catalog row is deleted: no stale children, no pages that have
  left the dump, and no D2 redirect deletion (`catalog-read-api.md` D2, amended). Each page
  commits on its own. A failing page is rolled back and recorded in the review list, and the
  load carries on.
- **Lineage follows the infobox template's own suffixes.** `archetype~V` is `variant_of`, a
  plain `archetype` is `developed_from`, and `archetype~C` goes to review. Other `tabs` are
  `alternate_version_of` the first tab.

PR 4's review (2026-11-29) changed these as built. Details are in `fandom-dump-seed.md` § As
built, "Review fixes". PR 4b builds on them:

- **The loader is a package**, `ingest/ingest/loaders/fandom/`, with one module per aggregate
  and a `LoadContext` the steps share. PR 4b adds its people as new modules there, run from
  `load.py`. Parsed values are frozen Pydantic models on `ingest/ingest/value_object.py`'s
  `ValueObject` (PYD-10).
- **A page commits whole.** A unit page's first pass writes the suit with everything that
  hangs from it. Only lineage, which can name any suit, waits for a second pass.
- **Review items** are `ReviewItem` TypedDicts whose `value` is the offending text alone. The
  key includes `page_title`, so a site-wide item can name what it is about. The facade refuses
  any other key.
- **Slugs:** non-ASCII punctuation (an en dash, a curly apostrophe, `〈 〉`) is a word break.
  Only a non-ASCII letter with no mapping sends a title to review. A renamed row's old slug
  that a wiki redirect claims for another page is kept by neither, and goes to review.
- **Counts:** `total_thrust_kg` is always the sum of the itemised thrusters. Equipment and
  material listings store no counts until issue #41 adds the columns.
- **Part notes are capped at 200 characters.** Every wiki redirect page to a loaded page becomes
  an old slug. Greek letters fold to their English names.

Branch `feat/add-fandom-dump-ingest`. The Fandom Terms of Use require
written permission for any automated access, `api.php` included (see
[`ingestion-spike.md`](../research/notes/ingestion-spike.md)). So the seed comes from a dump file
**downloaded by hand**, and the service makes no requests to Fandom.

- Before this PR: download `gundam_pages_current.xml.7z` by hand. Email Fandom (<support@fandom.com>) to
  ask for written API permission, and use Special:Contact to request a fresh dump.
- **The 2025-08-26 dumps cannot be downloaded** (S3 Deep Archive; see
  [`ingestion-spike.md`](../research/notes/ingestion-spike.md#dumps-and-delta-sync)). Until a fresh dump
  arrives, build and test this PR against the **2022-05-04 full-history dump** from the Wayback Machine.
  It is fine for building the parser and loader, but too old to be the real seed: it has no _Witch from
  Mercury_ or _GQuuuuuuX_ pages. That changes three things here:
  + The dump reader takes the newest `<revision>` of each page, so it works with both `pages_full` and
    `pages_current` files.
  + The dump is 4.47 GB uncompressed. Decide here whether to extract it to disk first or stream it out
    of `py7zr`.
  + The real seed, and the GQuuuuuuX and Witch from Mercury checks under Verification, wait for the
    fresh dump or for API permission.
- `ingest/ingest/services/fandom_dump.py` streams a **local** 7z XML file (`py7zr` with
  `xml.etree.iterparse`). It selects ns-0 pages in the `Mobile Weapons` categories that use
  `{{Infobox/Mobile Weapon}}`.
- `ingest/ingest/parsers/fandom_infobox.py` uses `mwparserfromhell`. It handles `[SERIES]` tags, `value~note`,
  `tabs` (for version grouping) and the model number from the title prefix. A per-field unit map
  follows the Property pages (`headheight` in m, `weight` in t, `poweroutput` in kW, `turntime` in s).
  Unit helpers return `None` for unparseable values (SOUP-9 and SOUP-10). Missing required fields raise
  an error (SOUP-12).
- A loader does idempotent upserts into the Phase 1 tables (`continuities`, `mobile_suits`,
  `mobile_suit_relations`, `spec_sheets` and the part junctions, appearances, `sources`), using the
  dump's revision ID as the attribution anchor.
  + _From the catalog read API ([`catalog-read-api.md`](catalog-read-api.md), D2, D4, D5):_
    - **Write through the existing facades.** The read API's PR B and PR C create the entities and
      facades. PR B also gives its tables `create_or_update`, for its dev seed script. Each is
      guarded by D5's `IS DISTINCT FROM`, so an unchanged row keeps its `updated_at` (SQLA-25).
      This PR extends those methods, adds them where none exist, and adds a batch upsert method if
      loading needs one, never as SQL in `ingest/`. It creates entities only for
      tables no route reads yet, such as the review list. The dependency and parser checkpoints can
      run before PR B merges; the loader checkpoint starts from PR B's facades.
    - **The fresh dump is local:** `ingest/data/dumps/gundam_pages_current-2026-11-15.xml.7z`,
      gitignored and kept out of the ingest image. The ingest container sees it through its
      `./ingest` mount, so `fandom seed /app/ingest/data/dumps/<file>` needs no Compose change.
    - **The dev seed script refuses after a completed `ingest_runs` row**, so a load is never
      overwritten by it. Record the run as completed only once the load has committed.
    - **Match rows on `fandom_page_id`.** `works`, `characters`, `organizations` and
      `mechanical_designers` gain the column in the read API's PRs, as `mobile_suits` already has it.
      A renamed page updates its row in place.
    - **Slugs follow titles.** On a rename, write the new slug and record the old one in the entity's
      `<entity>_slug_redirects` table. If a row takes a slug listed as another row's old one, delete
      that redirect in the same transaction.
    - **Slug collisions.** An existing row keeps its slug. A new or renamed row whose slug is taken
      gets `-<fandom_page_id>`, or `-<qid>` for a work with no Fandom page.
    - **Non-ASCII titles.** Titles are ASCII-folded, with a hand-kept symbol map (`∀` → `turn-a`).
      A title that still has an unmapped character goes to the review list, with no guessed slug.
      _As built in PR 4:_ non-ASCII punctuation counts as a word break, not an unmapped
      character.
    - **`updated_at` changes only with the data.** The upsert's `DO UPDATE` has a `WHERE` that skips
      rows whose values are unchanged. Test it with a no-change re-load.
    - **Cap part notes.** A `note` on a part junction longer than the cap goes to the review list,
      not into the table.
  + It also reads **character and organization pages**, to fill `characters`, `organizations`, their
    appearances, and the pilot and organization links. Their infobox fields are unverified: confirm
    them from the dump.
  + _From PR C ([`phase-1c-people-and-organization-schema.md`](phase-1c-people-and-organization-schema.md)):_
    - **Appearances come first.** A pilot or organization link for a work needs both sides'
      appearance rows in that work, because of the composite foreign keys. Write the appearances,
      then the links.
    - **A pair is "work unknown" or work-specific, never both.** When the dump doesn't say which
      work, write `work_id` NULL. The `NULLS NOT DISTINCT` keys allow one such row per pair, or per
      pair and role for organizations, but they also allow it next to work-specific rows, so the
      loader keeps the invariant itself:
      + It gathers all of a pair's links from the dump before writing any of them.
      + It writes the NULL row only when the pair has no work-specific row. Otherwise it deletes any
        existing NULL row for the pair, in the same transaction as the specific rows.
      + Tests: a specific claim loaded before the unknown one, and after it, each leaves only the
        specific row. A no-change re-load leaves the rows as they were.
      + The read API's "work not recorded" group relies on this
        ([`catalog-read-api.md`](catalog-read-api.md), Risks).
    - **Upserts target the unique keys.** `ON CONFLICT` on `mobile_suit_pilots_character_id_mobile_suit_id_work_id_key`
      and on `mobile_suit_organizations_link_key`, which is named by hand (SQLA-3).
    - **Map infobox fields onto the three roles** (`manufacturer`, `operator`, `developer`); a field
      that fits none goes to the review list.
    - **Designers are RESTRICT.** A re-load cannot delete a designer that a suit still cites.
  + It resolves `[SERIES]` tags through `work_short_names` and names through the dump's redirect
    pages. Anything it cannot resolve goes to a review list, whose table is added in this PR.
  + It creates `continuity` rows from the distinct `era` values, such as `Universal Century`,
    `Universal Century (GQ)` and `Ad Stella`.
  + It is scoped by unit `type`. The in-scope list is decided in this PR.
  + It records the newest revision timestamp in the dump as the Fandom **sync watermark**, for 3b.
- Checkpoints: `build(deps): add mwparserfromhell and py7zr to ingest` → `feat(ingest): parse Gundam
  Wiki infoboxes into spec claims` → `feat(ingest): load a Gundam Wiki dump into the catalog`.
- **PR 4:** `feat(ingest): seed mobile suits from a Gundam Wiki dump`.
- **PR 4b:** `feat(ingest): seed characters, organizations and designers from the dump`.
  **Detailed plan: [`fandom-people-seed.md`](fandom-people-seed.md).** Grilling (2026-11-30)
  changed two things above:
  + **Links wait for the second pass.** Organizations and characters, each with its
    appearances, commit before any suit. Pilot, organization and designer links are written
    in a suit's second pass, beside its lineage, so every appearance they need exists.
  + **The one deletion.** When a pair (and role) gains a work-specific link, its work-unknown
    row is deleted in the same transaction. It is the only exception to upsert-only.

**3b. API delta sync. Only after Fandom's written permission is on file.** Branch
`feat/add-fandom-api-sync`.

- Record the permission in `docs/research/notes/fandom/`, and record any conditions it sets.
- `ingest/ingest/services/fandom_api.py` uses one httpx client (HTTPX-8), serial at about 1 req/s. It reuses
  the 3a parser and loader, and can add SMW `action=ask` for normalized values.
- **Watermark:** the cursor is the newest _upstream_ revision timestamp seen. It is stored per source,
  separately from local run times. A dump load sets it; it is never set to "now".
- **Baseline:** run this once when API access is enabled. Compare the current revision IDs of every
  in-scope page against the stored ones (batched `prop=info|revisions`, about 80 calls). Re-fetch pages
  that differ, and add new pages in `Category:Mobile Weapons`. The baseline is needed because the dump
  is 14 months old.
- **Delta:** after the baseline, read `list=recentchanges` from the watermark and re-fetch the changed
  pages in batches with `prop=revisions`.
- **Re-baseline:** if the watermark is older than the wiki's recent-changes retention
  (`$wgRCMaxAge`, 90 days by default; check it at the start of this PR), run the baseline again
  instead of the delta.
- _From PR 4 (as built):_ the sync reuses `scan`'s page types and `loaders/fandom/`, a page at
  a time. A re-fetched page then commits whole, as a dump page does, and the guarded upserts
  leave unchanged rows' `updated_at` alone. A page's review items are replaced with its rows.
- Without permission, this phase becomes "re-run 3a on each fresh dump" and needs no new code.
- Checkpoints: `feat(ingest): add the Gundam Wiki API client` → `feat(ingest): baseline Gundam Wiki
  pages against current revisions` → `feat(ingest): sync Gundam Wiki changes since the watermark`.
- **PR 5:** `feat(ingest): sync Gundam Wiki changes through the MediaWiki API`.

### Phase 4: Wikimedia ingestion

Branch `feat/add-wikimedia-ingest`.

- `ingest/ingest/services/wikidata.py` runs SPARQL against query.wikidata.org to get works and cross-IDs (type, dates, QIDs, ANN/AniList IDs, Fandom article ID `P6262`) into `work`. Continuities come from Phase 3a, not from Wikidata.
  + _Amended 2026-11-29 (PR 4):_ PR 4 already creates works from the Gundam Wiki's Series
    pages. This phase matches them on `P6262` = `fandom_page_id` and enriches them with QIDs,
    cross-IDs and work relations. It creates only the works that have no Fandom page, with
    slugs suffixed `-<qid>` on a collision.
  + _From PR 4's review:_ plan the slugs with `ingest/ingest/slugs.py`'s `plan_slugs`, over
    `WorkFacade.get_slug_keys()`, which was named `get_all_slug_keys` before the review.
- `ingest/ingest/services/wikipedia.py` uses the Action API (EN and JA) for series-level facts and page links only, with no copied prose.
- A linker matches Fandom suits to works and creates `mobile_suit_appearances` rows from the infobox "first appearance" and "appearances" fields. Matches it cannot resolve go to a review list and are not guessed. It also sets each work's continuity from the `era` of the Fandom suits that appear in it. Works whose suits span several eras go to the review list.
- Checkpoints: `feat(ingest): load works and cross-IDs from Wikidata` → `feat(ingest): enrich works from Wikipedia` → `feat(ingest): link mobile suits to their works`.
- **PR 6:** `feat(ingest): ingest works from Wikimedia`.

### Phase 5: Operations and attribution

Branch `feat/add-ingest-scheduling`.

- `ingest run-all` runs the steps in order (Wikidata → Fandom dump or delta → link). A schedule is set (e.g. weekly, via a cron Compose service). Each run records counts and errors in `ingest_run`.
- Attribution: **site-wide only.** Per-record source, license and revision links ship with the catalog read API ([`catalog-read-api.md`](catalog-read-api.md), D6). This phase adds the footer and a license page, with "Gundam Wiki contributors" wording linking to page history, and the copyleft notice for derived text.
- A runbook, `docs/ingestion.md`, covers how to run it, how to download and request a dump, how to re-seed and how to review conflicts.
- Checkpoints: `feat(ingest): add the run-all pipeline and schedule` → `feat(frontend): add site-wide content attribution` → `docs(docs): add the ingestion runbook`.
- **PR 7:** `feat(ingest): schedule ingestion and surface attribution`. This can be split into ingest and frontend PRs if it grows.

### Later (out of scope now)

- **MAHQ:** ask Accidental Pilot for permission first. Check `wp-sitemap.xml` and `/wp-json/`. Write `ingest/ingest/services/mahq.py` as a polite crawler that adds a second `spec_sheets` row per suit (MAHQ as its own source) and flags disagreements for review. The schema already supports a second source.
- **Gundam Unofficial:** manual spot checks only, unless Mark Simmons gives permission.

## Verification

- **Each PR:** `moon run backend:test` and an `ingest:test` task (pytest in Compose against a fresh Postgres), ruff and pyright strict, and fixture-based parser tests with no network calls (HTTPX-11).
- **Phase 1:** run `moon run backend:migrate` on a clean database, then confirm in `psql` that the migration upgrades and downgrades cleanly.
- **Phase 3a:** load the real dump locally (`docker compose --profile ingest run --rm ingest fandom seed <path>`). Spot-check RX-78-2, RX-78-02 and RX-78F00 as separate versions, each with its spec claims and source revision. Re-run the load and confirm no duplicate rows (idempotency). Then, on the fresh dump only (the 2022-05-04 copy predates both series), confirm that _Witch from Mercury_ and _GQuuuuuuX_ suits load with their spec sheets, and that the `Ad Stella` and `Universal Century (GQ)` continuities exist.
- **Phase 3b/4:** run the delta sync twice and confirm the second run is a no-op. Confirm that works such as GQuuuuuuX and Witch from Mercury exist with QIDs and are linked to their suits.
- **Phase 5:** run `run-all` end to end, then inspect `ingest_run`. Confirm the footer and license page render, and that the per-record source fields from the read API still match the loaded revisions.
