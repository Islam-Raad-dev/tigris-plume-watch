# Progress
## Resume here
- Task: F4.3 | Status: READY
- Last done step: Completed `F4.2` — built `web/e2e/a11y.spec.ts`, caught and fixed `BUG-02` (`HamrinRainChart.tsx` `<svg role="img">` -> `role="group"` eliminating `nested-interactive` serious axe violation) and `BUG-03` (`tokens.css` typography `px` -> exact `rem` equivalents enabling WCAG 1.4.4 200% text scaling), verified `0` axe violations of any severity across all `17` views + keyboard/focus/200% zoom/reduced-motion (`4/4` passed).
- Next exact step (with command): Capture screenshots at `360`, `390`, and `1440 px` (plus `768`/`1024 px` overflow verification) for every screen and state, visually compare against `design/screens/` & `design/DESIGN.md`, and inspect river corridor polygon alignment on real Sentinel-2 preview images.
- Uncommitted or running: Committing `F4.2` on `develop`.
- Waiting on owner: Nothing; executing Phase F4 (`F4.1`–`F4.6`) on `develop` -> one PR to `main` then stop.

## Frontend Board (`docs/FRONTEND_TASKS.md`, started 2027-01-02)
| Task | Status | Date | Commit | PR |
|---|---|---|---|---|
| F0.1 | DONE | 2027-01-02 | `e834f7f` | F0 (`PR #14`, merged `4f7e1fe`) |
| F0.2 | DONE | 2027-01-02 | `3f370dc` | F0 (`PR #14`, merged `4f7e1fe`) |
| Mono | DONE | 2027-01-02 | `9f6bad8` | Monorepo restructure (`PR #15`, merged `d2170a6`) |
| F1.1 | DONE | 2027-01-02 | `bef7fbd` | F1 (`PR #16`, merged `e60a789`) |
| F1.2 | DONE | 2027-01-02 | `c5015bd` | F1 (`PR #16`, merged `e60a789`) |
| F1.3 | DONE | 2027-01-02 | `9c55d2b` | F1 (`PR #16`, merged `e60a789`) |
| F1.4 | DONE | 2027-01-02 | `8d123c4` | F1 (`PR #16`, merged `e60a789`) |
| F2.1 | DONE | 2027-01-02 | `40a9027` | F2 (`PR #17`, merged `a700dff`) |
| F2.2 | DONE | 2027-01-02 | `259ddb2` | F2 (`PR #17`, merged `a700dff`) |
| F2.3 | DONE | 2027-01-02 | `c31d6f8` (+`0dd5551`) | F2 (`PR #17`, merged `a700dff`) |
| F3.1 | DONE | 2027-01-02 | `7899114` | F3 (`PR #18`, merged `480091b`) |
| F3.2 | DONE | 2027-01-02 | `71e1221` | F3 (`PR #18`, merged `480091b`) |
| F3.3 | DONE | 2027-01-02 | `09a5aa9` | F3 (`PR #18`, merged `480091b`) |
| F3.4 | DONE | 2027-01-02 | `6c36a0d` | F3 (`PR #18`, merged `480091b`) |
| F4.1 | DONE | 2027-01-02 | `ee93479` | F4 |
| F4.2 | DONE | 2027-01-02 | pending | F4 |
| F4.3 | TODO | - | - | F4 |
| F4.4 | TODO | - | - | F4 |
| F4.5 | TODO | - | - | F4 |
| F4.6 | TODO | - | - | F4 |
| F5.1 | TODO | - | - | F5 |
| F5.2 | TODO | - | - | F5 |
| F5.3 | TODO | - | - | F5 |
| F5.4 | TODO | - | - | F5 (Gate FG) |

## Backend Board (Backend & Modeling Closed per `ADR-021`, `PR #13` merged `f0b2b5f`)
| Task | Status | Date | Commit | PR |
|---|---|---|---|---|
| T0.1–T3.2 | DONE | 2026-12-26..28 | `8cc8265`..`c3ca8ef` | PR #1–#8 |
| T3.3 | IN PROGRESS | 2026-12-28 | `acd571b` / `e3c1838` | PR8a (`PR #9`, `#10` merged; public Render deploy postponed to Final Deployment per `ADR-019`) |
| T4.1 | DONE | 2027-01-01 | `2c35742` | PR8b (`PR #11` merged; manual run `53187585411` on `main` succeeded in `2m 18s`) |
| T5.1–T5.3 | DONE | 2027-01-01 | `d53fa9f`..`0ee0574` | PR9 (`PR #12`, merged `3567882`) |
| T5.4 | IN PROGRESS | 2027-01-01 | - | Parallel on `main` (`0/3` unattended scheduled runs so far; first due `2027-01-02 15:17 UTC`) |
| T5.5 | DONE | 2027-01-01 | `a250f4e` / `f0b2b5f` | `PR #13` merged; Gate G3 APPROVED (`ADR-021`); Backend & Modeling formally closed |

## Available tools, skills & MCP servers (F0 verified 2027-01-02)
- **CLI tools verified**: `python3` (3.12.3), `uv`, `node` (`v20.20.2`), `npm` (`10.8.2`), `npx` (`10.8.2`), `git`, `gh` (logged in as `Islam-Raad-dev`, scopes `repo`, `workflow`), `.venv/bin/ruff`, `.venv/bin/pytest`. `rg` is not installed (`grep` available).
- **MCP servers available (relevant)**: `context7_context7` (library docs for React/Vite/Leaflet/FastAPI/Playwright), `parallel_parallel-search` (web docs/free-tier checks), `stitch_StitchMCP` (design reference only; already exported to `DESIGN.md` & `design/screens/`). No GitHub MCP server attached (use `git` + `gh`).
- **Skills & subagents available (relevant)**: `verification-before-completion`, `test-driven-development`, `systematic-debugging`, `a11y-debugging`, `chrome-devtools`, `context7-mcp`, `code-review`, `requesting-code-review`; `research` subagent (read-only audit/review).

## Log (newest first, max 6 lines per task)
### F4.2 Accessibility Verification (`axe`, Keyboard, Focus Order, `200%` Zoom, Reduced Motion; `BUG-02` & `BUG-03`) (2027-01-02)
- Done: Added `web/e2e/a11y.spec.ts` scanning `17` screen/state views with `@axe-core/playwright` (WCAG 2.2 AA), keyboard-only navigation/skip link/focus order/visible outlines/no traps/mobile Escape focus return, `720px` (200% zoom) + `200%` root text scaling across all `5` routes, and `prefers-reduced-motion: reduce`; caught and fixed `BUG-02` (`HamrinRainChart.tsx` `role="img"` -> `role="group"` for `nested-interactive`) and `BUG-03` (`tokens.css` typography `px` -> exact `rem` for WCAG 1.4.4 Resize Text), and updated `reports/frontend_qa.md`.
- Files: `web/e2e/{a11y.spec.ts,fixtures.ts}`, `web/src/components/HamrinRainChart.tsx`, `web/src/styles/tokens.css`, `reports/frontend_qa.md`, `docs/{FRONTEND_TASKS,journal}.md`, `progress.md`
- Verified by: Pre-fix `a11y.spec.ts` -> `2 failed` (proving `BUG-02` `nested-interactive` & `BUG-03` `bodyFontPx=15`); post-fix `npm run lint` clean, `npm run typecheck` clean, `npm run test` -> `14 passed (14)`, `65 passed (65)`, `npm run build` exit `0`, `a11y.spec.ts` -> **`4 passed (32.8s)`** (`0` critical/serious/moderate/minor axe violations across all `17` views).
- Problems / open: None open; both `F4.2` accessibility bugs fixed with zero design change (`rem` tokens are pixel-identical at `16px` default root). Proceeding to `F4.3`.

### F4.1 Playwright End-to-End Suite & Leaflet Unmount Fix (`BUG-01`) (2027-01-02)
- Done: Installed `@playwright/test@1.66.1` (`Apache-2.0`) + `@axe-core/playwright@4.13.0` (`MPL-2.0`) (`ADR-025`, `0` audit vulnerabilities), configured `web/playwright.config.ts` (`chromium`/`firefox`/`webkit` against `vite preview`), wrote `9` role/name E2E tests (`web/e2e/e2e.spec.ts`) covering navigation (`1440px`/`390px`), map controls, all operational states, API down, preview `503` retry, slow-wake & offline, full Apr 1–30 replay, Evidence view-only previews & missing rain days, direct URL refreshes, and `404`; caught and fixed `BUG-01` (`RiverMap.tsx` Leaflet `_leaflet_pos` unmount crash), and initialized `reports/frontend_qa.md`.
- Files: `web/playwright.config.ts`, `web/e2e/{e2e.spec.ts,fixtures.ts}`, `web/src/components/RiverMap.tsx`, `web/{package.json,package-lock.json,vite.config.ts,tsconfig.node.json,eslint.config.js}`, `.gitignore`, `reports/frontend_qa.md`, `docs/{decisions,FRONTEND_TASKS,journal}.md`, `progress.md`
- Verified by: `npm run lint` -> clean; `npm run typecheck` -> clean; `npm run test` -> `14 passed (14)`, `65 passed (65)`; `npm run build` -> exit `0`; Chromium E2E against live local `uvicorn` (`data/tpw.db`) -> pre-fix failed on `BUG-01` (`_leaflet_pos`), post-fix **`9 passed (25.5s)`** (`0` console/page errors).
- Problems / open: Sandbox `HTTP_PROXY` intercepted `127.0.0.1` -> unset proxy vars + `NO_PROXY="127.0.0.1,localhost"` and set `reuseExistingServer: false`; isolated preview `503` test into its own test to avoid Chromium HTTP cache reuse; `npx playwright install` warned host lacks `libavif16` (to be tested honestly on Firefox/WebKit in `F4.4`). Proceeding to `F4.2`.

### F3.4 Arrival Time (Hours Only), About, Live Verification, & Phase F3 PR (`PR #18`) (2027-01-02)
- Done: Implemented `EtaPage.tsx` (hours-only `GET /api/v1/eta` table `الصويرة`–`الكوت`, verbatim `disclaimer_ar`, zero arrival dates, loading/error retry) and `AboutPage.tsx` (method, sources, optional non-blocking `/api/v1/health` live counts, mandatory AI-label/single-event/replay/no-alerts disclosures, verified `T5.3`/`labels_summary` metrics with exact dataset & period, zero `"false alarm"`/`"إنذار كاذب"` wording, scientific limits), added `5` unit tests (`etaAndAbout.test.tsx`), verified all F3 screens live against local `uvicorn` (`data/tpw.db`), captured/inspected `20` screenshots (`390px` & `1440px`, `phase_f3_screenshots.md`), and polished mobile About table stacking, ETA row header shading, rain threshold label pill, and Replay date label.
- Files: `web/src/pages/{EtaPage,AboutPage,ReplayPage}.tsx`, `web/src/components/{HamrinRainChart,SceneDateAge}.tsx`, `web/src/styles/global.css`, `web/src/__tests__/{etaAndAbout,navigation}.test.tsx`, `docs/{FRONTEND_TASKS,journal}.md`, `progress.md`
- Verified by: `npm run check:api-types` -> in sync; `npm run lint` (`--max-warnings=0`) -> clean; `npm run typecheck` -> clean; `npm run test` -> `14 passed (14)`, `65 passed (65)`; `npm run build` -> exit `0`; real Chrome CDP live verification across `20` captures (`14` live local API + `6` test fixture) -> `ALL_F3_LIVE_AND_FIXTURE_VERIFICATIONS=PASSED` (`0` overflow, `0` console errors, view-only previews confirmed); backend `ruff check` -> `All checks passed!`; `git diff --stat origin/main..HEAD -- backend/ docs/openapi.json` -> empty.
- Problems / open: First `390px`/`1440px` screenshot review caught `About` 3-column table clipping on mobile, `.data-table th` tinting `EtaPage` row headers, `عتبة 100 ملم` touching hatched missing rain bars, and duplicate `SceneDateAge` label on Replay -> fixed all four cleanly and re-verified full suite + all `20` screenshots. `WAITING FOR MERGE: PR #18`.

### F3.3 April 2026 Replay (Step, Keyboard, Rejected & Missing Days) (2027-01-02)
- Done: Built `replayCalendar.ts` and `ReplayPage.tsx` backed by `/api/v1/replay/april-2026`: prominent historical replay banner, manual clamped Prev/Next stepping (`C-10`, no autoplay), full RTL keyboard navigation (`ArrowLeft`/`ArrowRight`/`ArrowUp`/`ArrowDown`/`Home`/`End`), unified solid/dashed cell borders across desktop & mobile (`C-09`), carried `CHECK_NOW` preserved alongside rejected-image corner icon & reason (`Apr 12`/`Apr 30`, `C-08`), distinct `STALE` vs missing calendar day rendering (`Q-06`), arrival windows (`CHECK_NOW` only), unchanged farmer advisory under `"الإرشاد الموجه للمربي"`, lazy opt-in `RiverMap` preview toggle (zero prefetching while stepping), and `5` unit tests (`replay.test.tsx`).
- Files: `web/src/utils/{replayCalendar,arrivalWindows}.ts`, `web/src/components/{HomeArrivalWindows,StateBadge}.tsx`, `web/src/pages/ReplayPage.tsx`, `web/src/styles/global.css`, `web/src/__tests__/replay.test.tsx`, `docs/{FRONTEND_TASKS,journal}.md`, `progress.md`
- Verified by: `npm run check:api-types` -> in sync; `npm run lint` (`--max-warnings=0`) -> clean; `npm run typecheck` -> clean; `npm run test` -> `13 passed (13)`, `60 passed (60)`; `npm run build` -> exit `0`.
- Problems / open: Extended `StateBadgeProps.headingLevel` to allow `'h3'` for clean `h1 -> h2 -> h3` hierarchy on Replay detail, and matched test label to `statePresentation.ts`'s `'وضع اعتيادي'`. Proceeding to `F3.4`.

### F3.2 Hamrin Rain Chart (Units, Period, Visibly Missing Days) (2027-01-02)
- Done: Audited `backend/src/tpw/api/services.py` (`compute_rain_history`) confirming `/api/v1/rain` never fills missing `days[].mm` with `0` (omits absent dates & returns `null` for null rows; `Q-01` handled in `web/`). Built `rainSeries.ts` + `HamrinRainChart.tsx` integrated into `EvidencePage.tsx`: full UTC calendar axis (`from_date..max(to_date, summary.as_of_date)` live or 30d scene window), explicit `ملم` units, period, Hamrin coordinates, `100 ملم` threshold line, full-height hatched missing-day columns (`data-rain-status="missing"`) distinct from dry `0.0 ملم` markers, segmented 17d rolling curve breaking on `null`, rain-unavailable & sticky-active notices (`FE-03`), keyboard day inspector, lazy collapsible data table, and `5` unit tests (`rainChart.test.tsx`).
- Files: `web/src/utils/rainSeries.ts`, `web/src/components/HamrinRainChart.tsx`, `web/src/pages/EvidencePage.tsx`, `web/src/styles/global.css`, `web/src/test/setup.ts`, `web/src/__tests__/{rainChart,evidence,navigation}.test.tsx`, `docs/{FRONTEND_TASKS,journal}.md`, `progress.md`
- Verified by: `npm run check:api-types` -> in sync; `npm run lint` (`--max-warnings=0`) -> clean; `npm run typecheck` -> clean; `npm run test` -> `12 passed (12)`, `55 passed (55)`; `npm run build` -> exit `0`.
- Problems / open: Initial `HamrinRainChart` set `selectedDayIndex` via `useEffect` (1-frame delay) and rendered closed `<details>` table rows eagerly -> derived `selectedDayIndex` synchronously on first render, rendered table rows lazily on open, and raised `@testing-library/react` `asyncUtilTimeout` to `3000ms` in `setup.ts` to prevent parallel-worker cold-start flakes. Proceeding to `F3.3`.

### F3.1 Evidence Screen: Latest Scene, Date List, & Quality Reasons (2027-01-02)
- Done: Implemented `EvidencePage` (`/evidence` & `/evidence/:sceneId`) and `EvidenceSceneDetail` backed by `/api/v1/observations` and `/api/v1/observations/{scene_id}` with embedded `RiverMap` fetching a preview ONLY for the currently viewed scene, honest optical plume-width gauge (never styled as `CHECK_NOW` red per `Q-02`), optical metrics (`dn_over_up`, `darkening_pct`, `ndti_shift`, `b1_rain_alert`), validity/date filters + inclusive-`to` deduplicated pagination (`ADR-023` `Q-03`), recent rejected scenes table, empty archive state, Arabic `404` unknown-scene view (`FE-12`), and loading/error retry states; added `8` unit tests (`evidence.test.tsx`).
- Files: `web/src/pages/EvidencePage.tsx`, `web/src/components/{EvidenceSceneDetail,RiverMap,Icon}.tsx`, `web/src/utils/evidence.ts`, `web/src/styles/global.css`, `web/src/__tests__/{evidence,navigation}.test.tsx`, `docs/{FRONTEND_TASKS,journal}.md`, `progress.md`
- Verified by: `npm run check:api-types` -> in sync; `npm run lint` (`--max-warnings=0`) -> clean; `npm run typecheck` -> clean; `npm run test` -> `11 passed (11)`, `50 passed (50)`; `npm run build` -> exit `0`.
- Problems / open: First `evidence.test.tsx` run flagged `0%` from another valid scene row in the archive list when asserting null-width handling on a rejected scene -> scoped assertion to the optical detail section (`within(widthSection)`), confirming `0%` absent and `غير متوفرة` rendered. Proceeding to `F3.2`.

### PR #17 Review Fix — RiverMap Preview PNG Retry Request (`F2.3`) (2027-01-02)
- Done: Fixed owner-reported bug where clicking Retry after an `HTTP 503` preview PNG failure remounted `L.imageOverlay` with the identical URL and sent no fresh request: added optional `retryAttempt` query param (`?retry=1`, `?retry=2`, ...) to `apiClient.getPreviewImageUrl`, scoped retry state per `sceneId` in `RiverMap.tsx`, removed failed overlay on `error`, decoupled image overlay effect from `riverGeometry`, and added TDD regression tests (`riverMap.test.tsx`, `client.contract.test.ts`).
- Files: `web/src/api/client.ts`, `web/src/components/RiverMap.tsx`, `web/src/__tests__/{riverMap.test.tsx,client.contract.test.ts}`, `docs/journal.md`, `progress.md`
- Verified by: Pre-fix `npx vitest run src/__tests__/riverMap.test.tsx` -> `1 failed` (`expected ?retry=1, received identical URL`); post-fix `check:api-types` OK, `lint` clean, `typecheck` clean, `npm run test` -> `10 passed (10)`, `42 passed (42)`, `npm run build` OK; real Chrome CDP test (`HTTP 503` -> click Retry -> `GET /preview?retry=1` -> `HTTP 200 image/png` `929,133 B`, `609×718`, alert cleared) -> `PASSED`; `git diff --stat origin/main..HEAD -- backend/` -> empty.
- Problems / open: `WAITING FOR MERGE: PR #17`.

### F2.3 Interactive Leaflet River Map, Failure State, All-State Screenshots, & Phase F2 PR (`PR #17`) (2027-01-02)
- Done: Built interactive `RiverMap` component (`web/src/components/RiverMap.tsx`) over backend native 10 m true-color preview PNGs + static `/api/v1/geometry/river` polygons (`zoom`, `pan`, `reset`, corridor toggle, full keyboard arrows/`+`/`-`/`0`, scene date pill, lazy view-only fetch, zero third-party tiles, zero plume outline, zero rain layer toggle, retryable metadata & image failure states), wired into `HomePage`, added `5` unit tests (`riverMap.test.tsx`), and captured/inspected `390px` & `1440px` screenshots across all `10` states.
- Files: `web/src/components/{RiverMap,Icon}.tsx`, `web/src/pages/HomePage.tsx`, `web/src/main.tsx`, `web/src/styles/global.css`, `web/src/__tests__/{riverMap,app.smoke,navigation,homeStatus}.test.tsx`, `docs/{FRONTEND_TASKS,journal}.md`, `progress.md`
- Verified by: `npm run check:api-types` -> in sync; `npm run lint` (`--max-warnings=0`) -> clean; `npm run typecheck` -> clean; `npm run test` -> `10 passed (10)`, `41 passed (41)`; `npm run build` -> exit `0`; `0` third-party tiles; backend `ruff check` -> `All checks passed!`; `git diff --stat -- backend/` -> empty; `20` screenshots (`10` states × `390px`/`1440px`) visually inspected.
- Problems / open: Fixed `@types/leaflet` `LatLngBoundsTuple` -> `LatLngBoundsLiteral`; screenshot inspection caught tall desktop status columns stretching the map below 900px and integer `zoomSnap: 1` leaving large margins -> set desktop `.home-map-col` sticky `100vh` and `zoomSnap: 0.25, zoomDelta: 0.5`, then re-verified tests/build/screenshots. `WAITING FOR MERGE: PR #17`.

### F2.2 Home Arrival Window Logic (`CHECK_NOW` Non-Expired Only) (2027-01-02)
- Done: Added pure `resolveHomeArrivalWindows` & `isArrivalStationExpired` (`web/src/utils/arrivalWindows.ts`), `HomeArrivalWindows` component (`web/src/components/HomeArrivalWindows.tsx`), flat border-separated arrival list CSS, wired into `HomePage`, and added `4` unit tests (`homeArrivalWindows.test.tsx`) proving arrival windows appear ONLY in `CHECK_NOW` and ONLY while not expired (hiding stations with `expired_notice_ar` once expired and returning empty in `WATCH`/`NORMAL`/`STALE` even with an attached `eta`).
- Files: `web/src/utils/arrivalWindows.ts`, `web/src/components/HomeArrivalWindows.tsx`, `web/src/pages/HomePage.tsx`, `web/src/styles/global.css`, `web/src/__tests__/homeArrivalWindows.test.tsx`, `docs/{FRONTEND_TASKS,journal}.md`, `progress.md`
- Verified by: `npm run lint` (`--max-warnings=0`) -> clean; `npm run typecheck` -> clean; `npm run test` -> `9 passed (9)`, `36 passed (36)`; `npm run build` -> exit `0`.
- Problems / open: None. Proceeding to `F2.3`.

### F2.1 Home Status Column (All 4 States, Old Image, Rain Unavailable, Offline) (2027-01-02)
- Done: Synced `develop` to `origin/main` (`e60a789`, `PR #16` merged); implemented `HomeStatusColumn` + `formatRainUnavailableReasonAr` handling `CHECK_NOW`, `WATCH`, `NORMAL` (mandatory `"هذا لا يعني أن الماء آمن."`), `STALE` (last valid date + `NO_VALID_IMAGE_EVER`), combined `WATCH + STALE` old-image warning (`FE-04`), rain unavailable non-active (`غير متوفرة`, never `0.0 ملم`) & sticky-active with caveat (`FE-03`), rejected latest pass, operational freshness (`as_of_date`, `last_updated_at`), and offline cached-timestamp note (`FE-11`); added `statusFixtures.ts` and `homeStatus.test.tsx`.
- Files: `web/src/components/HomeStatusColumn.tsx`, `web/src/pages/HomePage.tsx`, `web/src/utils/format.ts`, `web/src/styles/global.css`, `web/src/test/fixtures/statusFixtures.ts`, `web/src/__tests__/homeStatus.test.tsx`, `docs/{FRONTEND_TASKS,journal}.md`, `progress.md`
- Verified by: `npm run lint` (`--max-warnings=0`) -> clean; `npm run typecheck` -> clean; `npm run test` -> `8 passed (8)`, `32 passed (32)`; `npm run build` -> exit `0`.
- Problems / open: First `homeStatus.test.tsx` run hit `getMultipleElementsFoundError` on `<bdi>2026-12-23 11:00</bdi>` because both `SceneDateAge` and `AdvisoryBlock` isolate ISO timestamps in `<bdi dir="ltr">` -> updated assertions to `getAllByText` and re-ran cleanly. Proceeding to `F2.2`.

### F1.4 Shared Components, Formatters, Live Screenshots (`390px`/`1440px`), & Phase F1 PR (`PR #16`) (2027-01-02)
- Done: Added `utils/format.ts` (Asia/Baghdad UTC+3 formatting, Western digits `0-9`, backend-matched Arabic age rules, null-safe percent/rainfall never formatting `null` as `0.0`), `utils/statePresentation.ts`, `StateBadge` (icon+text for all 4 states), `AdvisoryBlock` (unchanged backend text under `"الإرشاد الموجه للمربي"`, `<bdi dir="ltr">` BiDi ISO date isolation, mandatory `"هذا لا يعني أن الماء آمن."` on `NORMAL`), `SceneDateAge`, wired live `/api/v1/status` preview on `HomePage`, tightened ESLint to `--max-warnings=0`, verified all 4 states in unit tests, and captured/inspected live `390px` & `1440px` screenshots against local `uvicorn` (`data/tpw.db`).
- Files: `web/src/utils/{format,statePresentation}.ts`, `web/src/components/{StateBadge,AdvisoryBlock,SceneDateAge}.tsx`, `web/src/pages/HomePage.tsx`, `web/src/styles/global.css`, `web/package.json`, `web/src/__tests__/{format.test.ts,sharedComponents.test.tsx,app.smoke.test.tsx,navigation.test.tsx}`, `docs/{FRONTEND_TASKS,journal}.md`, `progress.md`
- Verified by: `npm run check:api-types` -> in sync; `npm run lint` (`--max-warnings=0`) -> clean; `npm run typecheck` -> clean; `npm run test` -> `7 passed (7)`, `24 passed (24)`; `npm run build` -> exit `0` (`8` self-hosted `.woff2` fonts); live local `uvicorn` + `vite preview` proxy `/api/v1/status` -> `200 STALE` + `390px`/`1440px` Home & `404` screenshots visually verified; backend `ruff check` -> `All checks passed!`; `git diff --stat -- backend/` -> empty.
- Problems / open: Caught `react-refresh/only-export-components` warning on `StateBadge.tsx` (moved constants to `utils/statePresentation.ts` and enabled `--max-warnings=0`) and caught RTL BiDi reversal of embedded ISO dates inside `advisory.last_valid_image_ar` (`23-12-2026` -> fixed cleanly via `<bdi dir="ltr">` isolation while preserving 100% verbatim `textContent`). `WAITING FOR MERGE: PR #16`.

### F1.3 Typed OpenAPI Client, Loading/Error/Slow-Wake/Offline Handling, & Real Fixtures (2027-01-02)
- Done: Generated `web/src/api/openapi.generated.ts` from `docs/openapi.json` and added `npm run check:api-types` CI step; implemented typed `apiClient` (`client.ts`/`types.ts`) covering all `9` `/api/v1` endpoints with strictly zero custom request headers (`Q-04`), `ApiClientError` parsing, and `Q-03` inclusive `to` + `scene_id` deduplication; added `useApiResource` (loading, `4000ms` slow-wake, error/retry, never `NORMAL`), `useOnlineStatus` + `OfflineBanner` (`FE-11`, no service worker caching), `13` verbatim real local API fixtures (`data/tpw.db`, marked test data), and contract/state tests.
- Files: `web/src/api/{openapi.generated,types,client}.ts`, `web/src/hooks/{useApiResource,useOnlineStatus}.ts`, `web/src/components/ApiStatePanels.tsx`, `web/src/App.tsx`, `web/src/test/fixtures/{README.md,realApiResponses.json,apiFixtures.ts}`, `web/src/__tests__/{openapi.contract,client.contract,apiStates}.test.{ts,tsx}`, `web/{package.json,tsconfig.app.json}`, `.github/workflows/ci.yml`, `docs/{FRONTEND_TASKS,journal}.md`, `progress.md`
- Verified by: `npm run check:api-types` -> in sync; `npm run lint` -> clean; `npm run typecheck` -> clean; `npm run test` -> `5 passed (5)`, `16 passed (16)`; `npm run build` -> exit `0`; `docs/openapi.json` SHA-256 unchanged (`73e2b2f0...89bc0`); `git diff --stat -- backend/` -> empty.
- Problems / open: None. Proceeding to `F1.4`.

### F1.2 Design Tokens, Self-Hosted Arabic Font, RTL Layout, Navigation, & 404 (2027-01-02)
- Done: Implemented `design/DESIGN.md` `:root` CSS custom properties (`tokens.css`), flat border-separated RTL layout (`global.css`, zero shadows/gradients/cards, `prefers-reduced-motion`, `focus-visible`), self-hosted `@fontsource/ibm-plex-sans-arabic` (`arabic`+`latin` `400–700`, zero external CDN), inline accessible SVGs (`Icon.tsx`), desktop right-rail + mobile collapsible menu (`AppShell.tsx`, `FE-10` with `Escape` & route-change dismissal), React Router routes, Arabic `404` page (`FE-12`), and navigation/404 unit tests.
- Files: `web/src/styles/{tokens,global}.css`, `web/src/components/{Icon,AppShell}.tsx`, `web/src/pages/{Home,Evidence,Replay,Eta,About,NotFound}Page.tsx`, `web/src/{App,main}.tsx`, `web/src/__tests__/{app.smoke,navigation}.test.tsx`, `docs/{FRONTEND_TASKS,journal}.md`, `progress.md`
- Verified by: `npm run lint` -> clean; `npm run typecheck` -> clean; `npm run test` -> `2 passed (2)`, `6 passed (6)`; `npm run build` -> exit `0` (`8` self-hosted `.woff2` files, `0` external CDN strings); headless Chrome screenshots at `390px` & `1440px` inspected visually.
- Problems / open: Visual inspection caught desktop rail link `إعادة نيسان 2026` wrapping, `404` code badge stretching full width, and `.ltr-inline` breaking `10 m` across lines -> widened rail to `208px`, added `align-self: flex-start` and `white-space: nowrap`, and re-verified build/tests cleanly. Proceeding to `F1.3`.

### F1.1 Scaffold `web/` Application, Tooling, & Web CI Job (2027-01-02)
- Done: Synced `develop` to `origin/main` (`d2170a6`, `PR #15` merged); scaffolded `web/` (React 19, Vite 6, strict TypeScript 5.9, React Router 7, Leaflet 1.9, self-hosted `@fontsource/ibm-plex-sans-arabic`, ESLint 9, Vitest 4, `jsdom` 29, Testing Library, `openapi-typescript`), configured Vite `/api` dev/preview proxy, `web/.env.example`, `.gitignore`, separate `web-lint-and-test` CI job in `.github/workflows/ci.yml` (backend Python jobs untouched), and recorded `ADR-024` dependency licences.
- Files: `web/{package.json,package-lock.json,tsconfig*.json,vite.config.ts,eslint.config.js,.env.example,index.html,src/*}`, `.github/workflows/ci.yml`, `.gitignore`, `docs/{FRONTEND_TASKS,decisions,journal}.md`, `progress.md`
- Verified by: `npm audit` -> `found 0 vulnerabilities` (`291` packages); `npm run lint` -> clean; `npm run typecheck` -> clean; `npm run test` -> `1 passed (1)`; `npm run build` -> exit `0`; `.venv/bin/ruff check --config backend/pyproject.toml backend` -> `All checks passed!`; `git diff --stat -- backend/` -> empty.
- Problems / open: Upgraded initial `vitest@3.2.7`/`jsdom@26.1.0` to `vitest@4.1.12`/`jsdom@29.1.1` to eliminate `5` dev-only audit advisories. Remote CI green status will be verified on Phase F1 PR (`PR #16`). Proceeding to `F1.2`.

### Pre-F1 Monorepo Restructure & `ADR-023` Owner Audit Decisions (`PR #15`) (2027-01-02)
- Done: Synced `develop` to `origin/main` (`4f7e1fe`, `PR #14` merged); moved backend (`src`, `tests`, `scripts`, `pyproject.toml`, `alembic.ini`, `Dockerfile`, `.dockerignore`) to `backend/` + added `backend/README.md`, moved `PRD.md`/`tasks.md`/`FRONTEND_PRD.md`/`FRONTEND_TASKS.md` to `docs/`, moved `DESIGN.md` to `design/` via `git mv` (root `data/` untouched; `web/` and `mobile/` not created); updated CI, `daily-pipeline.yml`, `render.yaml`, `backend/alembic.ini`, `backend/pyproject.toml` (`known-first-party`), `backend/scripts/*` defaults, `backend/tests/*`, `AGENTS.md` (`frontend` phase), `README.md`, and docs links (`web/` replaces `frontend/`); recorded `ADR-023` (`Q-01`–`Q-03` in `web/` with inclusive `to` + `scene_id` dedupe, offline banner without SW caching, self-hosted Arabic font) and opened `PR #15`.
- Files: `backend/*`, `docs/{PRD,tasks,FRONTEND_PRD,FRONTEND_TASKS,decisions,journal}.md`, `design/DESIGN.md`, `.github/workflows/{ci,daily-pipeline}.yml`, `render.yaml`, `AGENTS.md`, `README.md`, `reports/frontend_audit.md`, `progress.md`
- Verified by: Fresh venv `pip install -e "./backend[dev]"` -> OK; `ruff check --config backend/pyproject.toml backend` & `(cd backend && ruff check .)` -> `All checks passed!`; fresh venv `(cd backend && pytest --no-header --tb=short)` -> `174 passed, 47 warnings in 290.95s` + root path tests `8 passed`; `docs/openapi.json` SHA-256 `73e2b2f0...89bc0` unchanged & live-identical; local `uvicorn` `/api/v1/health` -> `200` (`1001` scenes/`861` valid); Alembic on temp DB (root + `backend/`) -> `0005_add_job_run_table (head)` (`10` tables); `docker build -f backend/Dockerfile backend` -> `13/13` exit `0` + container FastAPI import OK; `git diff --stat -- backend/src` -> empty; `0` broken markdown links.
- Problems / open: Caught Ruff `I001` when invoked from repo root with `--config backend/pyproject.toml` (fixed via `known-first-party = ["tpw"]`) and `E501` in `copy_sqlite_to_postgres.py` docstring (wrapped cleanly). `WAITING FOR MERGE: PR #15`; F1 not started.

### F0.2 Frontend Audit Report (`reports/frontend_audit.md`) & Phase F0 PR (`PR #14`) (2027-01-02)
- Done: Wrote `reports/frontend_audit.md` covering backend/G3 repo verification (honestly reporting `T3.3` postponed & `T5.4` `0/3`), all `9` verified `/api/v1` endpoints, complete data-source mapping for all `6` screens and `15` required states, `0` blocking API gaps + `6` non-blocking quirks (`Q-01`–`Q-06`), `13` Stitch-vs-PRD conflicts (`C-01`–`C-13`), missing states inventory, full `FE-01`..`FE-13` (`FE-09` removed) to `F0`–`F5` mapping, and `F4.6` reference API snapshot; marked `F0.2` done and opened `PR #14` (`develop -> main`).
- Files: `reports/frontend_audit.md`, `FRONTEND_TASKS.md`, `progress.md`, `docs/journal.md`
- Verified by: `.venv/bin/ruff check .` -> `All checks passed!`; `git diff --stat origin/main..HEAD` -> docs/reports only (`0` backend code/model/rule/OpenAPI/frontend changes); `F0.1` backend `.venv/bin/pytest -q` -> `174` passed (`0` Python files changed since); live `uvicorn` verified all `9` endpoints + CORS + errors.
- Problems / open: `WAITING FOR MERGE: PR #14` and owner confirmation on `reports/frontend_audit.md` §9 (zero backend edits for `Q-01`–`Q-03`, `FE-11` offline banner scope, `AGENTS.md` line 3 wording). No frontend code started until `PR #14` merges.

### F0.1 Read All PRD §0 Sources, Run Backend Tests, & Verify Local API (2027-01-02)
- Done: Read all `FRONTEND_PRD.md` §0 sources (`docs/decisions.md`, `FRONTEND_PRD.md`, `src/tpw/api/{app,schemas,services,preview}.py`, `src/tpw/rules/*`, `src/tpw/config.py`, `docs/openapi.json`, `DESIGN.md`, `design/tailwind.config.js`, all `22` `design/screens/` HTML exports, `docs/frontend_api_needs.md`, `tasks.md` `FE-01`..`FE-13`), ran full backend lint/tests, verified OpenAPI schema parity, and exercised all `9` `/api/v1` endpoints + CORS + error responses against local `uvicorn` on `data/tpw.db` (zero DB/cache writes).
- Files: `FRONTEND_TASKS.md`, `progress.md`, `docs/journal.md`
- Verified by: `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest -q` -> `174` passed (`18` files, `[100%]`, `47` upstream warnings, exit `0`); `docs/openapi.json` (`60,509` B, `2,313` lines, SHA-256 `73e2b2f0...89bc0`, `9` paths, `22` schemas) -> `openapi_identical_to_live_app=True`; live local `uvicorn` (`TPW_CORS_ORIGINS=http://localhost:5173`, isolated temp preview dir) -> `HTTP 200` on all `9` endpoints (`/health`, `/status`=`STALE`, `/observations`, `/observations/{id}`, `/preview?format=json`, `/preview` PNG `892,106` B `PRECOMPUTED` + `X-TPW-*` headers, `/geometry/river`, `/rain`, `/replay/april-2026`, `/eta`) + `404 OBSERVATION_NOT_FOUND`, `422 INVALID_DATE_RANGE`, `404 PREVIEW_UNAVAILABLE`.
- Problems / open: First local `uvicorn` smoke script timed out after `10 s` under parallel `pytest` load (resolved with longer startup wait) and queried a guessed `S2A` scene ID for `2026-04-05` before reading the real `S2C_38SMB_20260405_0_L2A` ID from `/observations`. Proceeding to `F0.2` (`reports/frontend_audit.md`).

### F0 Start — Sync `develop`, Commit Frontend PRD/Tasks, & Record `ADR-022` (2027-01-02)
- Done: Verified `PR #13` (`T5.5` / Gate G3) merged on GitHub (`f0b2b5f`), fast-forwarded `develop` to `origin/main`, verified backend state (reporting `T3.3` postponed public deploy & `T5.4` `0/3` scheduled runs honestly as `IN PROGRESS` per `ADR-019`/`ADR-021`), added `FRONTEND_PRD.md` and `FRONTEND_TASKS.md`, linked both from `PRD.md` and `tasks.md`, recorded `ADR-022` (Frontend phase start + `FRONTEND_PRD.md` §9 stack: React + Vite + TypeScript + React Router + Leaflet + plain CSS variables), archived `T2.5`–`T3.2` logs to `docs/progress-archive.md`, and logged `ADR-022` in `docs/journal.md`.
- Files: `FRONTEND_PRD.md`, `FRONTEND_TASKS.md`, `PRD.md`, `tasks.md`, `docs/{decisions,journal,progress-archive}.md`, `progress.md`
- Verified by: `gh pr view 13` -> `MERGED` (`2027-01-01T20:23:58Z`), `gh pr list --state open` -> `0`; `git merge --ff-only origin/main` -> `a250f4e..f0b2b5f`; `gh run list --workflow daily-pipeline.yml` -> `1` manual run (`53187585411`), `0/3` scheduled; `node --version` -> `v20.20.2`, `npm --version` -> `10.8.2`.
- Problems / open: Local `origin/main` lagged until `git fetch origin`; `AGENTS.md` line 3 still reads `Current phase: backend, data, AI` (flagged in audit, not modified without owner direction). Proceeding to `F0.1`.

### T5.5 Gate G3 Owner Approval & Formal Closure of Backend & Modeling Phase (`PR #13`) (2027-01-01)
- Done: Fast-forwarded `develop` to `origin/main` (`3567882`, `PR #12` merged with green CI), audited all Backend & Modeling deliverables (`T0.1`–`T5.3`, `T5.5`, `src/tpw/*`, `scripts/*`, `tests/*`, `reports/*`, `docs/openapi.json`, `.github/workflows/*`) with zero missing items, recorded owner's explicit **Gate G3 (`T5.5`)** approval and formal Backend & Modeling closure (`ADR-021`), archived `T2.1`–`T2.4` log entries to `docs/progress-archive.md`, and opened docs-only `PR #13` (`develop -> main`, merged `f0b2b5f`). Zero code or frontend files touched.
- Files: `docs/decisions.md`, `tasks.md`, `progress.md`, `docs/progress-archive.md`, `docs/journal.md`
- Verified by: `git merge --ff-only origin/main` -> `3567882`; `gh run list --workflow daily-pipeline.yml` -> live manual run `53187585411` `success` (`2m 18s`), `0/3` scheduled runs yet; `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest -q` -> `174` passed (`[100%]`, `47` upstream warnings, exit `0`); `git diff --stat 3567882..HEAD` -> docs-only (`5` files, `0` code/frontend changes).
- Problems / open: Merged as `PR #13` (`f0b2b5f`). Replaced by Frontend phase (`ADR-022`).

### T5.3 Arabic Final Evaluation Report & Independent Pre-G3 Review (`PR9` / `PR #12`) (2027-01-01)
- Done: Verified live exact script parity (`run_eval.py`, `run_g1_eval.py`, `run_g2_rules_eval.py` against temp copy of `data/tpw.db` -> `EXACT`), wrote Arabic final evaluation & limitations report `reports/final_evaluation_ar.md`, ran fresh independent Pre-G3 leakage & claims reviewer (`0 CRITICAL`, `3 MAJOR`, `8 MINOR`, core causality/leakage/metrics/scope `VERIFIED_OK`), addressed all findings (UTC date normalization, `/api/v1/rain` default `today_utc` cap, `math.isfinite` rain guard, qualified `NORMAL`/preview boundaries in report/`README.md`/`ADR-020`, + 2 regression tests), and opened `PR #12` (`develop -> main`).
- Files: `reports/final_evaluation_ar.md`, `src/tpw/api/services.py`, `src/tpw/pipeline/daily.py`, `tests/test_failure_modes.py`, `README.md`, `docs/{decisions,journal}.md`, `progress.md`
- Verified by: Live eval script diff -> `EVAL_PARITY=EXACT`, `G1_PARITY=EXACT`, `G2_PARITY=EXACT`; `.venv/bin/ruff check .` -> `All checks passed!`; OpenAPI parity -> `openapi_identical: True`; `0` changes to locked `src/tpw/model/`, `src/tpw/process/`, `src/tpw/rules/`; `.venv/bin/pytest --no-header -rA --tb=short` -> `174 passed, 47 warnings in 135.89s`.
- Problems / open: Merged (`3567882`).

### T5.2 Clean-Clone Reproduction of Data Sample, Evaluation, & API (`PR9`) (2027-01-01)
- Done: Updated `README.md` with explicit step-by-step clean-clone setup, real April 2026 sample reproduction (`ingest_rain.py` -> `reproduce_baseline.py` -> `ingest_sentinel2.py` -> `build_features.py` -> `run_eval.py` -> `precompute_cache.py` -> `uvicorn`), and full-archive note; executed the entire workflow end-to-end inside a fresh `git clone` at `/tmp/tpw_clean_clone_t52` (zero local data/caches/env) and cleaned up `/tmp/tpw_clean_clone_t52`.
- Files: `README.md`, `progress.md`, `docs/journal.md`
- Verified by: Clean clone `/tmp/tpw_clean_clone_t52` -> `pip install -e ".[dev]"`, `alembic upgrade head` (`0001`..`0005`), `ruff check .` clean, `pytest -v tests/test_config.py tests/test_db.py` (`23 passed in 8.82s`), `ingest_rain.py` (`41/41` ERA5 days, `0` gaps), `reproduce_baseline.py` (`5/5` scenes, `3` valid, `2` B0 alerts), `ingest_sentinel2.py` (`5/5` updated, transient S3 502 recovered via GDAL retries), `build_features.py` (`5` `f3_v1`, `3` valid, `3` `b0_prep`), `run_eval.py` (`B0` `2026-04-05`, `B1` `2026-04-01`), `precompute_cache.py`, live `uvicorn` `HTTP 200` on `/health`, `/status` (`STALE`), `/observations`, `/rain`, `/eta`, `/geometry/river`, `/replay/april-2026`.
- Problems / open: Bypassed sandbox HTTP proxy for localhost (`--noproxy '*'` / `trust_env=False`).

### T5.1 End-to-End Failure Tests (`PR9`, zero false `NORMAL`) (2027-01-01)
- Done: Added dedicated 18-test failure suite `tests/test_failure_modes.py` verifying all 5 `tasks.md` T5.1 failure modes across HTTP ingestion, screening, F3, locked M1, F6–F9 rules, `run_daily_pipeline`, DB tables, precomputed snapshots, and `/api/v1` API. Hardened `src/tpw/pipeline/daily.py` so all-`None` Open-Meteo payloads raise `rain_*_empty` instead of passing silently.
- Files: `src/tpw/pipeline/daily.py`, `tests/test_failure_modes.py`, `progress.md`, `docs/journal.md`
- Verified by: `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest -v tests/test_failure_modes.py` -> `18 passed`; full `.venv/bin/pytest --no-header -rA --tb=short` -> `172 passed, 46 warnings in 168.42s`. Zero false `NORMAL` in any failure scenario.
- Problems / open: Closed.

### T4.1 Closure — Live Manual Run Verification on `main` & Branch Sync (2027-01-01)
- Done: Synced `develop` via `git merge --ff-only origin/main` (`2c35742`, PR #11 merged), verified GitHub Actions live manual run `53187585411` (`Daily Monitoring Pipeline` on `main`, `2m 18s`, `conclusion=success`) against live Neon PostgreSQL, marked `T4.1` `DONE`, and recorded `T5.4` as `IN PROGRESS` (`0/3` scheduled runs yet).
- Files: `progress.md`, `docs/journal.md`
- Verified by: `gh run view 53187585411 --log` -> Alembic `0004 -> 0005` applied on Neon, `rain_range=2026-12-03..2027-01-01` `30/30` (`total_gaps=0`), `scenes_found=8` (`new=6`, `valid=1`, `invalid_screened=5`, `failed=0`), `assessment_written=1` (`state=NORMAL`), `previews_written=1`/`pruned=1`, password redacted (`***`).
- Problems / open: `T5.4` needs 3 consecutive unattended scheduled runs on `main`.

*Older entries (`T0.1`–`T3.3`) archived in `docs/progress-archive.md` per `AGENTS.md` §8.*

## Gates
| Gate | Decision | Date |
|---|---|---|
| G1 | ADOPTED `M1` by owner (`ADR-011`): meets all `ADR-009` criteria and yields fewer non-event episodes than plain darkness thresholds at the same alert count on `2018-2025` (design set); does not detect more `wide` scenes or show clearly better precision; identical to plain thresholds on `2026` | 2026-12-27 |
| G2 | ADOPTED Option A by owner (`ADR-013`) & PRD F8 Arabic templates + `>=80% / <=2d` rain-availability rule APPROVED by owner (`ADR-014`): ungated image alerts (`M1 + pw>=0.50`) with independent rain `WATCH`; `7` alert periods outside Apr 2026, `5` valid Apr 2026 `CHECK_NOW`, `15/19` `wide`, `0/21` invalid | 2026-12-27 |
| G3 | APPROVED by owner (`T5.5`, `ADR-021`, `PR #13` merged `f0b2b5f`): `reports/final_evaluation_ar.md` reviewed, Backend & Modeling phase formally closed; Frontend phase started `2027-01-02` (`ADR-022`, `FRONTEND_PRD.md`, `FRONTEND_TASKS.md`); Final Deployment (`T3.3`) remains postponed to last step (`ADR-019`) and `T5.4` accumulates in parallel on `main` | 2027-01-01 |
| FG | PENDING (owner approval after `F5.4` and `reports/frontend_qa.md`) | - |
