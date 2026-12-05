# Plan: F7 — hangar mode scene

- **Branch:** `feat/add-hangar-mode-scene`, from `main` at `d5ec350`
- **PR title:** `feat(frontend): add hangar mode scene`
- **Parent plan:** [`frontend.md` § Hangar mode](frontend.md#hangar-mode-threejs), PR **F7** in
  [`## PRs`](frontend.md#prs-in-order)

## Context

F1–F4 built wiki mode. F7 is the first of three PRs that layer hangar mode on top: a three.js
scene, loaded only on demand, that a visitor switches to from the status bar. F7 delivers the
plumbing and the first deck: the lazy R3F chunk, the WebGL gate, the mode preference and
toggle, the deck, cages, catwalks, crane and lighting, and a placeholder box per suit at its
real height. F8 replaces the boxes with procedural mechs; F9 adds navigation.

### Facts checked in the repo

- **No 3D code or dependencies exist.** `frontend/package.json` has no `three`,
  `@react-three/fiber` or `@react-three/drei`; nothing uses `React.lazy` or `Suspense`.
  `vite.config.ts` has no `build` section. `frontend/pnpm-workspace.yaml` allows builds only for
  `esbuild` (NODE-3).
- **The store is a custom `useReducer` + context store.** The `preferences` slice
  (`src/store/preferences/`) holds only `shift`; `PreferencesAction` is a single object type, not
  a union (`reducer.types.ts:10-13`); `reducer.test.ts` asserts the exact initial state.
  `SET_SHIFT` is in `src/store/actionTypes.ts:65`.
- **Preferences hydrate after mount (F1 As built).** `Root` (`src/layouts/Root/index.tsx:21-23`)
  dispatches `hydrateShift`; `setShift` applies and stores (`store/preferences/actions.ts`).
  Storage helpers live in `src/utils/shiftStorage.ts` so the slice stays at three files.
  `SHIFT_LS_KEY = 'msgdb.shift'` and `SHIFTS` are in `src/constants/index.ts:45,51`.
- **`ShiftToggle`** (`src/components/ShiftToggle/`) is a `fieldset` of visually hidden radios
  styled as a breaker switch: the model for the mode toggle.
- **The status bar** is `header.deck-status-bar` in `Root` (h1, `StatusLamp`, `ShiftToggle`).
  `main` is capped at `min(100%, 64rem)` in `src/app/App.css:38-43`.
- **The home route** is `Home` (`src/pages/Home/`), a welcome panel and bay directory.
  Routes are flat children of `/` in `src/app/router.tsx`.
- **Suit list cards have no height**; heights sit on detail spec sheets.
  `useCatalogList` (`src/store/hooks.ts:72`) and `useCatalogDetail` (`:105`) load lists and one
  detail; `fetchMobileSuits` / `fetchMobileSuit` are in `src/store/mobile-suits/actions.ts:60,124`.
  `lineupHeight(sheet)` and `REFERENCE_HEIGHT_M` live page-locally in
  `src/pages/MobileSuitDetails/utils/lineup.ts`.
- **jsdom has no WebGL and no `matchMedia`**, and no test stubs them. `setupTests.ts` clears
  `localStorage` and `data-shift` after each test.
- **Reduced motion** is CSS-only today (CSS-18); there is no JS reduced-motion hook.
- **No toast component exists.** REACT-10 forbids `alert`; status components are allowed.
- **Bundle baseline** after F4: 419 kB JS (129 kB gzip) in one chunk.
- **CI runs no frontend checks**; local verification is the only gate.
- **REACT-1** lists `components/`, `pages/`, `store/`, `utils/`, `constants/`; **REACT-3**
  forbids default exports except `App`, so `React.lazy` maps a named export.

## Decisions (grilled 2026-12-05)

1. **Scope:** the scene renders on `/` only, **replacing** the welcome panel and bay directory
   (`Home` picks `WikiHome` or the lazy hangar deck). On every other route, hangar mode shows the
   wiki page under a notice rendered by `Root` above `<Outlet>`: a `StatusLamp` and "Hangar view
   for this bay is offline — showing wiki view" (`role="status"`). F8/F9 narrow the condition.
2. **Mode preference:** `'wiki' | 'hangar'`; `MODES`, `MODE_LS_KEY = 'msgdb.mode'` in
   `constants`, `Mode` in `types`. The slice gains `mode` (initial `'wiki'`), `SET_MODE`,
   `setMode` (stores, then dispatches) and `hydrateMode` (reads storage after mount, from
   `Root`). Helpers in `src/utils/modeStorage.ts`. No `index.html` pre-paint script.
3. **`?view=hangar|wiki` overrides and is stored:** landing with a valid `?view` calls `setMode`
   and removes the param (`replace`). Subject to the gate (4).
4. **Gate:** hangar runs only with WebGL2 **and** no reduced-motion preference. When it is shut,
   hangar is **refused**: nothing hangar is stored, the mode is (or becomes) `wiki`, and a
   Toast explains the reason. This holds at every entry — the toggle, a stored `hangar`, `?view`
   — and **mid-visit**: if reduced motion turns on or the WebGL context is lost while in hangar,
   the mode drops to `wiki`, is stored, and the Toast shows. The reduced-motion check subscribes
   to `matchMedia` and cleans up (REACT-22).
5. **Toast:** a **stand-in** `components/Toast`, controlled
   (`<Toast isOpen onDismiss autoDismissMs tone>`), `role="status"`, bottom-right, dismiss
   button, 8 s auto-dismiss. Open state in `Root`'s `useState` (REACT-19). Its props mirror the
   common component-library shape so a later library swap touches one call site. A follow-up PR
   (added to `frontend.md`) researches a component library, installs it and refactors existing
   components onto it.
6. **Folder:** the kit lives in `src/hangar/` (the lazy chunk; `index.ts` is the boundary), and
   REACT-1 gains feature folders for a lazily loaded kit (GIT-7: a `docs(standards)` commit).
   Nothing outside `src/hangar/` imports from it except the one `lazy()` call (types excepted).
7. **Data:** a DOM-side `HangarDeck` (inside the chunk) loads the first 24 suits with
   `useCatalogList`, then their details with a new **`useCatalogDetails`** hook, and passes plain
   `cages: {slug, name, modelNumber, status, heightM?}[]` props into `<Canvas>`. Scene
   components take props only.
8. **Fetch fan-out:** `useCatalogDetails` fetches the slugs not already loaded or in flight
   through **`runWithConcurrency`** (`src/utils/`), **4 at a time**. On unmount it aborts via an
   `AbortSignal`: no new requests start; in-flight ones finish into `detailsBySlug`.
9. **Cage states:** loading → empty cage, lamp `pending`; fetch failed → empty cage, lamp
   `offline`; loaded with no height → empty cage, lamp `no data`; height known → a box at
   `lineupHeight(sheet)`. `lineup.ts` moves to `src/utils/` (a `refactor` commit first).
10. **drei now:** `three`, `@react-three/fiber`, `@react-three/drei`, plus `@types/three` and
    `@react-three/test-renderer` as dev dependencies. drei's `OrbitControls` (no damping, polar
    angle capped so the camera stays above the deck).
11. **Scene tests:** `@react-three/test-renderer` asserts the scene graph (cage count, box
    heights, lamp states, lights, crane). Layout maths are pure `.ts` tests.
12. **Palette follows the shift:** `useDeckPalette()` reads computed token colours and re-reads
    when `data-shift` or the OS colour scheme changes, then `invalidate()`s.
13. **Accessibility:** `<figure id="hangar-deck">` with the canvas as `role="img"` and an
    `aria-label`, and a `figcaption` holding an `<ol>` of cages (suit name, model number,
    height or status, linked to the suit page).
14. **Canvas size:** full-bleed, `block-size: min(80vh, 48rem)`, breaking out of `main`'s cap.
15. **Scene settings:** `<Canvas frameloop="demand" dpr={[1, 2]}>`; shared geometry and
    materials; cages and catwalks instanced; R3F disposes on unmount. Static in F7: no beacons,
    dust or bloom.
16. **Lazy boundary:** `lazy(() => import('@/hangar').then((m) => ({ default: m.HangarDeck })))`
    inside `Suspense` with a `PendingPanel`-style fallback.

**Defaults** (not asked; overturn freely):

- The mode toggle is `ModeToggle`, a `fieldset` legend "View" with Wiki / Hangar radios, styled
  like `ShiftToggle`, beside it in the status bar.
- The cage list in the `figcaption` is **visually hidden until focus enters it**
  (`:focus-within` reveals it), so keyboard users never focus invisible links.
- The deck shows 24 cages in rows of 6.

## Steps (one commit each)

1. `docs(docs): plan the hangar mode scene` — save this plan to `docs/plans/hangar-mode-scene.md`;
   in `frontend.md`, link it from F7, amend § Hangar mode (gate refuses + stand-in Toast,
   `?view` stored, other routes show the notice), and add the component-library follow-up PR.
2. `docs(standards): allow feature folders for lazily loaded kits` — REACT-1 in
   `docs/standards/react.md`.
3. `build(frontend): add three.js, react three fiber and drei` — the five packages, lockfile.
4. `refactor(frontend): move the height lineup maths to utils` — `lineup.ts` (+ test) to
   `src/utils/`, imports updated.
5. `feat(frontend): store the wiki or hangar mode preference` — constants, `Mode`, `modeStorage`,
   slice, actions, tests, `setupTests` cleanup.
6. `feat(frontend): gate hangar mode on webgl2 and reduced motion` — `utils/hangarGate.ts`
   (`isWebGL2Supported`, the reasons), `useHangarGate()` in `store/hooks.ts`, tests.
7. `feat(frontend): add a stand-in toast` — `components/Toast`, story, tests.
8. `feat(frontend): fetch catalog details in a capped queue` — `runWithConcurrency`,
   `useCatalogDetails`, tests.
9. `feat(frontend): add the hangar scene kit` — `src/hangar/`: `HangarScene`, deck, cages,
   catwalks, crane, lighting, placeholders, lamps, layout maths, `useDeckPalette`, tests, story.
10. `feat(frontend): load the hangar deck's suits and heights` — `HangarDeck` (data, figure, cage
    list, full-bleed CSS), tests with Mirage, story.
11. `feat(frontend): switch between wiki and hangar mode` — `ModeToggle`, `?view` handling, gate
    enforcement and the Toast in `Root`, `hydrateMode`, the bay notice, `Home`'s lazy switch,
    tests, stories.
12. `docs(docs): record the hangar mode scene as built` — **As built**, tick F7 in `frontend.md`.

## Risks to check during implementation

- **R3F / React 19.3:** pick the fiber, drei and test-renderer majors that support the installed
  React; a peer-dependency warning counts as a failure.
- **Install scripts:** if a package needs one, NODE-3 review in `pnpm-workspace.yaml`.
- **Chunk leak:** a value import from `@/hangar` outside the `lazy()` call pulls three.js into
  the main bundle. Check `pnpm build`: a separate chunk, main JS near 419 kB.
- **`reducer.test.ts`** exact-initial-state assertion breaks when `mode` is added.
- **`PreferencesAction` becomes a union**; every `switch` keeps its `default` (TS-27).
- **jsdom has no `matchMedia` or WebGL**: stub them per test; nothing may crash on import.
- **Gate vs hydrate ordering:** `hydrateMode` and `?view` must not mount the scene for one
  render before the gate refuses (check the gate before dispatching `hangar`).
- **Late responses** (F4's recurring bug class): the queue must not start requests after
  abort; a slug list that changes mid-queue must not double-fetch.
- **Context into `<Canvas>`:** scene components must not need the store or router; R3F's
  bridge exists but the decision is props only.
- **Token reads:** `getComputedStyle` returns `light-dark()` resolved only on elements; read
  from a probe element, and parse to a `THREE.Color`. jsdom returns empty strings — fall back.
- **Full-bleed breakout** must not cause a horizontal scrollbar (`100vw` includes the scrollbar).
- **Disposal:** leaving and returning to `/` must not grow GPU memory; never dispose shared
  module-scope geometry per mount.
- **`react/only-export-components`:** maths and hooks in `.ts` files.
- **Storybook preview starts Mirage**: the `HangarDeck` story needs suit fixtures with heights;
  the `HangarScene` story takes props.
- **Flaky F2 roster tests** under `test:cov` (F3 As built): rerun before blaming F7.

## Verification

Run in `frontend/` (moon is not on PATH):

- `pnpm format:check && pnpm exec oxlint --type-aware --deny-warnings && pnpm typecheck` —
  clean, no warnings.
- `pnpm test` and `pnpm test:cov` — all pass; every new file covered or the gap explained.
- `pnpm build` — a separate hangar chunk; main JS within a few kB of 419 kB.
- `pnpm build-storybook` — builds; Toast, ModeToggle, HangarScene and HangarDeck stories render.
- `pnpm dlx markdownlint-cli2 docs/plans/hangar-mode-scene.md docs/plans/frontend.md
  docs/standards/react.md` from the repo root.
- Browser walk with `MOCK_API=true pnpm start:dev`: toggle Wiki ⇄ Hangar on `/` in Day and
  Night (palette follows); reload keeps the mode; `?view=hangar` stores and clears; other routes
  show the bay notice; with reduced motion on (DevTools rendering emulation) hangar is refused
  with the Toast, and turning it on mid-visit drops to wiki; cages fill 4 at a time with the
  right lamp states; tab into the cage list; leave and return to `/` several times with no GPU
  memory growth; frame rate on the 24-cage deck.
