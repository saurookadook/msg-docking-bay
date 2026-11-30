# Plan: PR 4b — seed characters, organizations and designers from the dump

Branch `feat/seed-characters-organizations-designers`, created from `main` at `3bccff7`. PR
title: `feat(ingest): seed characters, organizations and designers from the dump`. It builds
[Phase 3a of `data-ingestion.md`](data-ingestion.md#phase-3-gundam-wiki-ingestion-two-prs)
(PR 4b), the second half of the split that
[`fandom-dump-seed.md`](fandom-dump-seed.md) decision 1 made.

## Context

PR 4 (#42) seeds suits, sheets, parts, lineage, continuities, works and suit appearances from
the local Gundam Wiki dump. The people tables (Phase 1 PR C) and their read routes and pages
exist, but only the dev seed fills them. This PR loads characters, organizations and
designers, their appearances, and the pilot, organization and designer links, under PR C's
rules: appearances first, one NULL-or-specific link per pair, and RESTRICT designers.

**Facts checked in the repo and the dump**
(`ingest/data/dumps/gundam_pages_current-2026-11-15.xml.7z`):

- **Infoboxes:** 2,704 pages use `{{Infobox/Gundam/Character}}` and 484 use
  `{{Infobox/Gundam/Faction}}`. 63 use a legacy `{{Infobox Character}}` (SD Gundam Force,
  capitalised fields, almost no `series`). Designers have **no infobox**; their articles open
  with `{{nihongo|'''Name'''|漢字|…}}`.
- **Character fields:** `series` 2,178 (the units' `title~first~last` grammar; 5,149 of 5,360
  entries resolve to a work), `english` 410, `kanji` 910, `tabs` 191, `unnamed character`
  (`No` 2,537, `Yes` 56, blank 111). 526 pages have no `series`.
- **Faction fields:** `series` 345, `english` 303, `kanji` 293, `parent` 262 (295 of 311
  entries resolve to a faction page), `tabs` 50.
- **Mobile Weapon link fields** (entries, resolved through articles and redirects):

  | Field | Entries | Tagged | Character | Faction | Unresolved | Other |
  | --- | --- | --- | --- | --- | --- | --- |
  | `pilot` | 4,586 | 144 | 3,798 | 2 | 724 | 57 |
  | `operator` | 5,879 | 100 | 81 | 5,136 | 550 | 112 |
  | `manufacturer` | 3,108 | 83 | 301 | 2,343 | 274 | 190 |
  | `developer` | 120 | 8 | 52 | 49 | 19 | 0 |
  | `mechdesigner` | 2,208 | 166 | 0 | 0 | 623 | 1,585 |

  A `[TAG]` names the work (`Amuro Ray [MSG]`). Build Fighters pages name a *character* as
  `manufacturer`; most `developer` entries are people.
- **Parser:** `ingest/ingest/parsers/wikitext.py`'s `entries()` already splits `Page;Label`,
  `[[links]]`, `~notes` and `tags`. `fandom_infobox.py`'s `_appearances`, `_name_ja`, `_tabs`,
  `_squeezed` and `era_name` are reusable.
- **Scan:** `loaders/fandom_pages.py`'s `scan()` keeps `articles` and `redirects`, parses pages
  containing `Infobox`, and sorts them into `units`, `works`, `invalid`. `resolve()` follows up
  to 3 redirect hops and refuses section targets.
- **Loader:** `loaders/fandom/`: `LoadContext` (`suit_ids`, `work_ids`, `slugged`, `fail`,
  `replace_items`), `load.py` (sources → continuities → parts → slug plans → site items →
  works → suits), `suits.py` (`SuitWriter`, two passes), `parts.py` (shared rows, a savepoint
  each).
- **Facades:** `CharacterFacade`, `OrganizationFacade` and `MechanicalDesignerFacade` have
  slug-keyed `create_or_update` and `create_or_update_slug_redirect`; the first two have
  `create_or_update_appearance`. None has `create_or_update_by_page_id` or `get_slug_keys`;
  `BaseFacade._upsert_by_page_id` and `_get_slug_keys` (`backend/models/base/facade.py`) make
  both one-liners. `MobileSuitPilotFacade`, `MobileSuitOrganizationFacade` and
  `MobileSuitDesignerFacade` upsert on their keys; nothing deletes a link.
- **Schema:** `characters` and `mechanical_designers` share `PersonDB`; `organizations` has
  `parent_organization_id` (SET NULL, `not_own_parent`) and no `name_ja`. Appearance tables
  have no episode columns. `mobile_suit_designers` has no work column.
- **Review reasons** (`IngestReviewReason`, `backend/constants/catalog.py`): eight values, none
  for a wrong-kind target or a missing appearance.
- **The dev seed** (`backend/scripts/seed_dev.py`) writes three characters, organizations and
  designers with `fandom_page_id`, so a load over it matches them in place.

## Decisions (grilled 2026-11-30)

1. **Pages in scope:** every `{{Infobox/Gundam/Character}}` page is a character, and every
   `{{Infobox/Gundam/Faction}}` page an organization, keyed on `fandom_page_id`. The legacy
   `{{Infobox Character}}` is left out.
2. **Version pages are characters of their own** (grilled). `Amuro Ray (Origin)` is its own row
   with its own appearances. Characters have no relation table, so versions aren't linked yet.
3. **Unnamed characters are loaded** (grilled): `unnamed character = Yes` changes nothing.
4. **Names** (grilled): `name` is `english`, else the full page title. `name_ja` (characters,
   designers' column stays empty) comes from `kanji` through `_name_ja`. Slugs come from page
   titles through `plan_slugs` over the facades' `get_slug_keys`, with wiki redirects as old
   slugs, exactly as for suits and works.
5. **Appearances** come from each character and faction page's own `series`, resolved to works
   as suits' are. An unresolved series goes to review as `unresolved_name`.
6. **Load order** (grilled, departs from PR 4's note that links belong in a page's first pass):
   sources (now for character and faction pages too) → continuities → parts → **designers** →
   slug plans and site items → works → **organizations** → **characters** → suits' first pass
   (suit row, sheets, listings, appearances, redirects) → suits' second pass (lineage **and
   links**). Every appearance exists before any link is written.
7. **Organization parents, parents first** (grilled): faction pages are written in an order
   where each parent precedes its children. A `parent` that is unresolved, not a faction page,
   or part of a cycle goes to review, and the row is written with no parent.
8. **Links come from unit pages:** `pilot` → characters; `operator`, `manufacturer`,
   `developer` → organizations as `operator`, `manufacturer`, `developer`; `mechdesigner` →
   designers. A pilot that resolves to a non-character page, or an organization entry that
   resolves to a non-faction page, is listed as **`unexpected_kind`** (new reason, grilled).
   A name with no page is listed as `unresolved_name`, and no row is made (grilled).
9. **Tags name works:** a tag resolves through the dump's short names (duplicates excluded, as
   in PR 4). *Default:* a tag that resolves to no work is listed as `unresolved_name`, and its
   entry counts as untagged.
10. **One NULL-or-specific link per pair:** a suit's claims are gathered per pair (per pair and
    role for organizations). A pair with any resolved tag gets one row per work; otherwise one
    NULL-work row. When specific rows are written, the pair's NULL row is **deleted** in the
    same transaction (grilled): a narrow, named exception to PR 4's upsert-only decision 17.
11. **A missing appearance falls back** (grilled): a tagged claim whose character (or
    organization) or suit has no appearance in the work is listed as **`missing_appearance`**
    (new reason, value = the tag), and counts as untagged for decision 10.
12. **Designers** (grilled) are shared rows written once per load, like parts, a savepoint
    each. A name that resolves to an article that is not a character, faction, unit or work
    page gets that article's page ID and title; one that resolves to such a page is
    `unexpected_kind`; one with no page is a page-less designer matched by slug. A page-less
    name whose slug is a paged designer's joins it. `name_ja` is left empty. Tags on
    `mechdesigner` are dropped (grilled); they stay in `raw_infobox`. Designers are never
    deleted (RESTRICT).
13. **Upsert-only otherwise:** no character, organization, designer, appearance or link is
    deleted except decision 10's NULL row. Gone pages are counted in `LoadReport`
    (`gone_characters`, `gone_organizations`) and logged.
14. **Failures** follow PR 4 decision 16: a character or organization page that fails is
    rolled back and listed as `page_failed`; a suit's second pass failing rolls back its
    lineage and links alone.

## Steps (one commit each)

1. **`docs(docs): plan the people seed from the Gundam Wiki dump`.**
   - Save this plan as `docs/plans/fandom-people-seed.md`.
   - Amend `data-ingestion.md` 3a: the load order (links in the second pass, decision 6), the
     NULL-row exception (decision 10), and point PR 4b at this plan.
   - Amend `fandom-dump-seed.md` decision 17 with a pointer to the exception.
2. **`feat(backend): add review reasons for people links`.** Add `unexpected_kind` and
   `missing_appearance` to `IngestReviewReason`, with an `ALTER TYPE … ADD VALUE` migration
   (ALEM-4) and a test that the enum round-trips.
3. **`feat(backend): upsert people and organizations on their page ID`.** Add
   `create_or_update_by_page_id` and `get_slug_keys` to the character, organization and
   designer facades. Tests: a no-change re-run leaves `updated_at` alone; a rename updates in
   place.
4. **`feat(backend): drop a link's unknown-work row once its work is known`.** Add
   `delete_unknown_work(...)` to the pilot facade (character, suit) and organization link facade
   (organization, suit, role). Tests: specific-before-unknown and unknown-before-specific each
   leave only the specific rows.
5. **`feat(ingest): parse character and faction infoboxes`.** Add `parse_character` and
   `parse_faction` to `parsers/fandom_infobox.py`, and the link fields (`pilots`,
   `organizations` by role, `designers`) to `MobileWeaponInfobox`. Saved gzipped fixture pages
   (SOUP-14): Amuro Ray, Amuro Ray (Origin), Char Aznable, an unnamed character, Earth
   Federation Forces, Anaheim Electronics, a Build Fighters unit, plus the existing RX-78-2.
6. **`feat(ingest): load characters, organizations and designers`.** Scan sorts
   `characters` and `organizations`; new modules `loaders/fandom/designers.py`,
   `organizations.py`, `characters.py`; `load.py` runs them in decision 6's order; sources
   cover their pages. Integration tests: a no-change re-load, a rename, a parent cycle, a
   failing page.
7. **`feat(ingest): link suits to their pilots, organizations and designers`.**
   `loaders/fandom/links.py`, run from `SuitWriter`'s second pass. Integration tests: a tagged
   and an untagged claim (both orders, and a re-load), a missing appearance, a wrong-kind
   manufacturer, a designer with and without a page.

## Risks to check during implementation

- **`ALTER TYPE … ADD VALUE` in a transaction** (step 2): PostgreSQL refuses to use a new value
  in the same transaction; check the migration and the downgrade (enum values cannot be
  dropped — follow the repo's existing pattern for enum downgrades).
- **The no-change guard:** `parent_organization_id`, `name_ja` and `fandom_page_title` must be
  written identically every load, or `updated_at` moves. Count rows whose `updated_at` moved on
  a re-load.
- **Parent ordering:** a parent that fails to load leaves its children without one that run.
  The ID map must fall back to the existing row's ID from `get_slug_keys`.
- **Composite FK surprises:** a link to a work whose appearance exists only from a seeded row
  with another source. Test against the dev seed's links.
- **Duplicate claims in one page:** a pilot listed twice, or with two tags for one work; merge
  before writing, or a key collides in the transaction.
- **Deleting the NULL row inside the second pass:** it must run before the specific rows are
  upserted in the same transaction, and never touch another suit's rows.
- **Designer slug collisions** with page-less designers from the dev seed (`page` null).
- **Slug collisions across kinds** don't exist (one table per kind), but a character and a
  suit sharing a title is fine; check that `title_key` resolution never sends a pilot to a
  unit page silently (it is `unexpected_kind`).
- **Run time:** about 3,200 more pages and roughly 15k more link statements. Measure the load
  against PR 4's.
- **CC BY-SA text:** review values stay the single offending entry; no infobox text in logs.

## Verification

Prefix moon with `export PATH="$HOME/.proto/shims:$HOME/.proto/bin:$PATH"`.

- `moon run backend:format backend:lint backend:typecheck ingest:format ingest:lint
  ingest:typecheck`: clean, no warnings.
- `moon run backend:test ingest:test`: green, every new line covered or deleted as unreachable.
- `pnpm dlx markdownlint-cli2` on the plan docs touched.
- **End to end on the dev database:**
  - `moon run backend:migrate`, then `docker compose --profile ingest run --rm ingest fandom
    seed /app/ingest/data/dumps/gundam_pages_current-2026-11-15.xml.7z`: exits 0, prints counts.
  - `ingest status` shows `succeeded` with watermark `2026-11-15T21:12:48+00:00`.
  - `psql`: Amuro Ray pilots the RX-78-2 in *Mobile Suit Gundam*, with no NULL row for the
    pair; Earth Federation Forces' parent is Earth Federation; Zeonic manufactures the Zaku II;
    Kunio Okawara is credited on the RX-78-2; Amuro Ray (Origin) is its own character.
  - Re-run the seed: no new rows, no `updated_at` later than the first run's finish.
  - `GET /api/characters/amuro-ray`, `/api/organizations/earth-federation-forces` and
    `/api/mechanical-designers/kunio-okawara` serve their rows; the RX-78-2's detail lists its
    pilots, organizations and designers.
  - Count review items by reason, and spot-check ten of each new reason.

## As built (2026-11-30)

### Commits that differ from the plan

- **`feat(backend): add a review reason for organization parent cycles`** is an extra commit,
  after step 5. Decision 7 sent a looping parent to review without naming a reason; the user
  chose a new `parent_cycle` reason over reusing one. It is a second migration
  (`d6f98a8fb615`), since the first had already been committed.
- **`test(ingest): share the fandom loader test helpers`** is an extra commit before step 6.
  It moves the load fixtures to `_tests/loaders/conftest.py` and the page builders, reads and
  snapshot to `_tests/loaders/support.py`, so the people and link tests have modules of their
  own (`test_fandom_people.py`, `test_fandom_links.py`) instead of growing a 1,000-line file.
- **`feat(backend): write a link's unknown-work row only when no work is known`** is an extra
  commit before step 7. Loads are upsert-only, so a pair keeps a work-specific link from an
  earlier load after its page drops the tag. `create_or_update_unknown_work` on the pilot and
  organization link facades writes the NULL row only when no specific row exists, so the
  NULL-or-specific rule holds across loads, not only within one (decision 10).
- **Step 2** also added `add_pg_enum_values` and `replace_pg_enum` to
  `db/migrations/alembic_utilities.py`, as ALEM-11 describes. The downgrade deletes review
  items holding a removed reason before it narrows the type.
- **Step 5** grew the fixture from 23 to 39 pages and moved PR 4's loader, dump and CLI
  expectations with it (a Build Fighters unit and its series join the units and works).

### Departures in the code

- **Appearances are tracked per load.** `LoadContext.committed_appearances` holds each
  appearance a page committed in this load. A tag holds only when both sides are there. An
  appearance row left by an earlier load, whose page no longer lists that series, does not
  count: the claim falls back to work unknown and is listed as `missing_appearance`.
- **A tag resolves by short name, then by work title**, since the wiki now and then tags with a
  full series name (`[Mobile Suit Gundam: The Origin]`).
- **A failed parent keeps its children's link when it already has a row**: the ID map starts
  from the table's slug keys, as for suits. A new parent that fails leaves its children with no
  parent until the next load. A failed page also keeps its stored parent, which this dump's
  parents never show, so before writing a parent the loader walks the stored lineage
  (`OrganizationFacade.get_lineage_ids`) and lists a parent that would close a loop through
  that row as `parent_cycle`.
- **Every Mobile Weapon page is a unit's.** The scan keeps the IDs of out-of-scope (ships) and
  invalid unit pages too, so a `mechdesigner` entry naming one is `unexpected_kind`, never a
  designer.
- **Designers keep no old slugs**, as parts keep none: a renamed designer page changes the slug
  in place. `name_ja` stays empty (decision 12).
- **Piped links name their label.** `plain_text` turns `[[Page|Label]]` into its label, as it
  did for PR 4's parts, so about 30 link entries written as piped links resolve by the label
  (`Earth Federation (Advanced Generation)|Earth Federation Forces` resolves to the Universal
  Century's forces). A known limitation, not a regression.
- **More character pages than counted.** The plan's 2,704 counted pages that open with the
  infobox; `find_template` also finds it after another template, so 2,789 load.

### Verified on the 2026-11-15 dump (dev database, over PR 4's load and the dev seed)

- **First load:** 149,890 pages seen, 72,642 upserts issued, and the same 19 errors as PR 4
  (infoboxes with no `type`), in about 3.5 minutes. PR 4's suits, sheets and works kept their
  `updated_at`.
- **Second load:** no new row, no `updated_at` moved, and no link written again.
- **Catalog:** 2,789 characters, 486 organizations and 181 designers (the dev seed's rows
  matched in place), with 5,269 character and 727 organization appearances, 3,592 pilot links
  (3,558 with no work), 6,186 organization links and 1,985 design credits. No pair holds both
  a work-unknown and a work-specific row.
- **Spot checks:** Amuro Ray and Sayla Mass pilot the RX-78-2 in *Mobile Suit Gundam*, with no
  NULL row; the Earth Federation Forces' parent is the Earth Federation; Zeonic manufactures
  the Zaku II; Kunio Okawara (page 2701) is credited on the RX-78-2; Amuro Ray (Origin) is a
  character of its own.
- **API:** `/api/characters/amuro-ray`, `/api/organizations/earth-federation-forces`,
  `/api/mechanical-designers/kunio-okawara` and the RX-78-2's detail serve the new rows.
- **Review list:** 3,025 items:

  | Reason | Items |
  | --- | --- |
  | `unresolved_name` | 2,093 |
  | `unexpected_kind` | 715 |
  | `component_archetype` | 127 |
  | `unmapped_title` | 48 |
  | `missing_required` | 19 |
  | `missing_appearance` | 9 |
  | `duplicate_short_name` | 7 |
  | `ambiguous_redirect` | 7 |

  `unexpected_kind` is mostly characters named as manufacturers (473, Build Fighters builders)
  and operators (165); `parent_cycle` has no item on this dump.

### Review fixes (2026-11-30)

The comprehensive review (`reviews/comprehensive-review-main-3d8e79e4`) kept 37 findings. 32
were fixed in commits after the docs commit above, one concern each:

- **Fixed:** the HIGH spec finding (out-of-scope unit pages taken for designers), ALEM-11
  (`replace_pg_enum` now drops and restores a column's default), RDB-14 (the stored-lineage
  parent check), the missing zero-row facade test, autospecced `fail_for`, the test names and
  docstrings, and the smells: one kind-aware resolver (`LoadContext.page_of_kind`), BaseFacade
  helpers for the unknown-work check and delete, one designer key and the parser's field
  names, `KindSlugs`, gone counts as a `Counter[PageKind]`, one `write_paged_row` for
  character and organization pages, one `_write_rows` for link rows, and shared test helpers.
- **Declined:** PYD-5 (every value object in the parser is required-nullable; two fields alone
  would break that), and GIT-3 (one commit subject is 73 characters; rewording it needs a
  rebase, and the squash merge drops it).
- **No change needed:** the three smells carried from PR 4's review (`EpisodeRange`,
  `Quantity`, `_single_name`) were already fixed before PR 4 merged: `Episodes`,
  `Part.quantity` and `_first_target`.
- **Re-verified:** a third load over the same dump issued the same 72,642 upserts and 19 errors
  and wrote the same review list, with no `updated_at` moved and no link written again, in
  about 4.75 minutes (Compose build included).
