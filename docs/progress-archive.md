# Progress Log Archive

Older task log entries moved from `progress.md` per `AGENTS.md` §8.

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

### F1.3 Typed API Client, Loading/Error/Slow-Wake, Offline Banner, & Real Fixtures (2027-01-02)
- Done: Generated `web/src/api/openapi.generated.ts` from `docs/openapi.json` and added `npm run check:api-types` CI step; implemented typed `apiClient` (`client.ts`/`types.ts`) covering all `9` `/api/v1` endpoints with strictly zero custom request headers (`Q-04`), `ApiClientError` parsing, and `Q-03` inclusive `to` + `scene_id` deduplication; added `useApiResource` (loading, `4000ms` slow-wake, error/retry, never `NORMAL`), `useOnlineStatus` + `OfflineBanner` (`FE-11`, no service worker caching), `13` verbatim real local API fixtures (`data/tpw.db`, marked test data), and contract/state tests.
- Files: `web/src/api/{openapi.generated,types,client}.ts`, `web/src/hooks/{useApiResource,useOnlineStatus}.ts`, `web/src/components/ApiStatePanels.tsx`, `web/src/App.tsx`, `web/src/test/fixtures/{README.md,realApiResponses.json,apiFixtures.ts}`, `web/src/__tests__/{openapi.contract,client.contract,apiStates}.test.{ts,tsx}`, `web/{package.json,tsconfig.app.json}`, `.github/workflows/ci.yml`, `docs/{FRONTEND_TASKS,journal}.md`, `progress.md`
- Verified by: `npm run check:api-types` -> in sync; `npm run lint` -> clean; `npm run typecheck` -> clean; `npm run test` -> `5 passed (5)`, `16 passed (16)`; `npm run build` -> exit `0`; `docs/openapi.json` SHA-256 unchanged (`73e2b2f0...89bc0`); `git diff --stat -- backend/` -> empty.
- Problems / open: None.

### F1.2 Design Tokens, Self-Hosted Arabic Font, RTL Layout, Navigation, & 404 (2027-01-02)
- Done: Implemented `design/DESIGN.md` `:root` CSS custom properties (`tokens.css`), flat border-separated RTL layout (`global.css`, zero shadows/gradients/cards, `prefers-reduced-motion`, `focus-visible`), self-hosted `@fontsource/ibm-plex-sans-arabic` (`arabic`+`latin` `400–700`, zero external CDN), inline accessible SVGs (`Icon.tsx`), desktop right-rail + mobile collapsible menu (`AppShell.tsx`, `FE-10` with `Escape` & route-change dismissal), React Router routes, Arabic `404` page (`FE-12`), and navigation/404 unit tests.
- Files: `web/src/styles/{tokens,global}.css`, `web/src/components/{Icon,AppShell}.tsx`, `web/src/pages/{Home,Evidence,Replay,Eta,About,NotFound}Page.tsx`, `web/src/{App,main}.tsx`, `web/src/__tests__/{app.smoke,navigation}.test.tsx`, `docs/{FRONTEND_TASKS,journal}.md`, `progress.md`
- Verified by: `npm run lint` -> clean; `npm run typecheck` -> clean; `npm run test` -> `2 passed (2)`, `6 passed (6)`; `npm run build` -> exit `0` (`8` self-hosted `.woff2` files, `0` external CDN strings); headless Chrome screenshots at `390px` & `1440px` inspected visually.
- Problems / open: Fixed desktop rail wrap, 404 badge width, and `.ltr-inline` nowrap cleanly.

### F1.1 Scaffold `web/` Application, Tooling, & Web CI Job (2027-01-02)
- Done: Synced `develop` to `origin/main` (`d2170a6`, `PR #15` merged); scaffolded `web/` (React 19, Vite 6, strict TypeScript 5.9, React Router 7, Leaflet 1.9, self-hosted `@fontsource/ibm-plex-sans-arabic`, ESLint 9, Vitest 4, `jsdom` 29, Testing Library, `openapi-typescript`), configured Vite `/api` dev/preview proxy, `web/.env.example`, `.gitignore`, separate `web-lint-and-test` CI job in `.github/workflows/ci.yml` (backend Python jobs untouched), and recorded `ADR-024` dependency licences.
- Files: `web/{package.json,package-lock.json,tsconfig*.json,vite.config.ts,eslint.config.js,.env.example,index.html,src/*}`, `.github/workflows/ci.yml`, `.gitignore`, `docs/{FRONTEND_TASKS,decisions,journal}.md`, `progress.md`
- Verified by: `npm audit` -> `found 0 vulnerabilities` (`291` packages); `npm run lint` -> clean; `npm run typecheck` -> clean; `npm run test` -> `1 passed (1)`; `npm run build` -> exit `0`; `.venv/bin/ruff check --config backend/pyproject.toml backend` -> `All checks passed!`; `git diff --stat -- backend/` -> empty.
- Problems / open: Upgraded `vitest@4.1.12`/`jsdom@29.1.1` for 0 audit advisories.

### Pre-F1 Monorepo Restructure & `ADR-023` Owner Audit Decisions (`PR #15`) (2027-01-02)
- Done: Synced `develop` to `origin/main` (`4f7e1fe`, `PR #14` merged); moved backend to `backend/`, docs to `docs/`, `DESIGN.md` to `design/` via `git mv`; updated CI, `daily-pipeline.yml`, `render.yaml`, Alembic, Ruff, tests, `AGENTS.md` (`frontend` phase), `README.md`, and docs links; recorded `ADR-023` and merged via `PR #15`.
- Verified by: Fresh venv install, Ruff clean, `174 passed`, OpenAPI identical, local API `200`, Alembic temp DB `0005`, Docker build `13/13` exit `0`.

### F0.2 Frontend Audit Report (`reports/frontend_audit.md`) & Phase F0 PR (`PR #14`) (2027-01-02)
- Done: Wrote `reports/frontend_audit.md` (`9` `/api/v1` endpoints, `6` screens, `15` states, `0` blocking gaps, `Q-01`–`Q-06`, `C-01`–`C-13`, `FE-01`–`FE-13` mapping, `F4.6` baseline); merged via `PR #14`.

### F0.1 Read All PRD §0 Sources, Run Backend Tests, & Verify Local API (2027-01-02)
- Done: Read all `FRONTEND_PRD.md` §0 sources, verified backend `174 passed`, `docs/openapi.json` identical, and live `uvicorn` `HTTP 200` on all `9` endpoints.

### F0 Start — Sync `develop`, Commit Frontend PRD/Tasks, & Record `ADR-022` (2027-01-02)
- Done: Synced `develop` to `f0b2b5f`, added `FRONTEND_PRD.md`/`FRONTEND_TASKS.md`, linked from `PRD.md`/`tasks.md`, recorded `ADR-022`.

### T5.5 Gate G3 Owner Approval & Formal Closure of Backend & Modeling Phase (`PR #13`) (2027-01-01)
- Done: Recorded owner's explicit Gate G3 approval (`ADR-021`) and closed Backend & Modeling phase via `PR #13` (`f0b2b5f`).

### T5.3 Arabic Final Evaluation Report & Independent Pre-G3 Review (`PR9` / `PR #12`) (2027-01-01)
- Done: Verified live exact eval parity, wrote `reports/final_evaluation_ar.md`, resolved independent Pre-G3 review findings, merged `PR #12` (`3567882`).

### T5.2 Clean-Clone Reproduction of Data Sample, Evaluation, & API (`PR9`) (2027-01-01)
- Done: Verified clean-clone reproduction in `/tmp/tpw_clean_clone_t52` across April 1–10, 2026 sample and live `uvicorn` endpoints.

### T5.1 End-to-End Failure Tests (`PR9`, zero false `NORMAL`) (2027-01-01)
- Done: Added `18` offline failure tests (`tests/test_failure_modes.py`) and hardened all-`None` Open-Meteo guard (`0` false `NORMAL`).

### T4.1 Closure — Live Manual Run Verification on `main` & Branch Sync (2027-01-01)
- Done: Verified manual GitHub Actions run `53187585411` (`2m 18s`, `success`) against live Neon PostgreSQL, marked `T4.1` `DONE`, tracked `T5.4` in parallel.

### T3.2 Follow-up Fixes & T3.3 Hosting/Persistence Research Only (2026-12-28)
- Done: Fixed preview temp-file race with unique `tempfile.NamedTemporaryFile` (`preview.py`) and enforced `ADR-013`/`ADR-014` availability rule (`>=14/17` valid & `<=2d` fresh, sticky `>=100 mm`) on `rolling_17d_mm` (`services.py`, `schemas.py`, `docs/openapi.json`) with 2 TDD tests; completed T3.3 research-only report (`reports/t33_hosting_research.md`) comparing verified free hosts, DB persistence, `100 MB` LRU preview cache cap, same-origin vs CORS, and real API memory/latency benchmarks (zero deploy, zero accounts, no PR yet).
- Files: `src/tpw/api/{preview,schemas,services}.py`, `docs/{openapi.json,journal.md}`, `tests/test_api.py`, `reports/t33_hosting_research.md`, `progress.md`
- Verified by: `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest` -> `128 passed`; local benchmark on real `data/tpw.db` -> import `230.3 MB` (`4.47 s`), `/status` `1,253 ms`, cold `/replay` `7,307 ms` (`297 ms` cached), cold 10 m `/preview` `22.5 s` / `305.0 MB` peak RSS (`14.0 ms` `HIT`), `.venv` `583.4 MB`.
- Problems / open: Waiting on owner decision for T3.3 hosting (recommend Koyeb Free or Railway Free), DB persistence (recommend Neon Free Postgres + `pg8000`), `100 MB` LRU cache cap + `--workers 1` + `GDAL_CACHEMAX=32`, and `GET`-only `TPW_CORS_ORIGINS` (Cloudflare Pages PWA).

### T3.2 Read-Only `/api/v1` API, April 2026 Replay (`F10`), & Native 10 m Previews (`ADR-017`) (2026-12-28)
- Done: Recorded `ADR-017` (native 10 m true-color `red`/`green`/`blue` previews for viewed scenes only in separate `data/preview_cache/`), fixed `pyproject.toml` description, implemented all `9` read-only `/api/v1` endpoints (`/health`, `/status`, `/observations`, `/observations/{id}`, `/observations/{id}/preview`, `/geometry/river`, `/rain`, `/replay/april-2026`, `/eta`), exported `docs/openapi.json`, added `11` contract/anti-leakage/preview-isolation tests, and opened PR #8 (`PR7b`).
- Files: `src/tpw/config.py`, `src/tpw/api/{__init__,schemas,preview,services,app}.py`, `scripts/export_openapi.py`, `docs/{openapi.json,decisions.md,frontend_api_needs.md,journal.md}`, `PRD.md`, `README.md`, `.env.example`, `pyproject.toml`, `tests/test_{api,config}.py`, `progress.md`
- Verified by: `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest` -> `126 passed`; real-DB April 2026 replay -> `30` days, `5` valid `CHECK_NOW` (`Apr 4, 5, 7, 22, 24`), carried `Apr 12`/`Apr 30` with rejected metadata; prod native 10 m `609x718` PNG (`n=6`) -> `854.6–946.3 KiB` (mean `891.9 KiB` / `0.913 MB`).
- Problems / open: Waiting on owner to merge PR #8 (`PR7b`). Uncached 10 m preview fetch takes ~10 s live; ephemeral hosting wipes `data/preview_cache/` on restart (re-rendered on first view; core endpoints & model cache untouched); `2/1,001` 2018 `.jp2` scenes return `404 PREVIEW_UNAVAILABLE`; plume outline not approved.

### Pre-T3.2 Decisions (`ADR-016`), Wording Alignment, & `PR7a` Opening (2026-12-28)
- Done: Recorded `ADR-016` (no-alerts v1 website, no app now, later farmer app with human-approved Firebase push notifications and zero Firebase added now, true-color on-demand `blue` preview cached separately from `data/sentinel2_cache/` with measured storage & non-persistent hosting impact, `AGENTS.md`/`README.md` wording alignment, and `PR7` split into `PR7a`/`PR7b`), updated `PRD.md`, `tasks.md`, `docs/frontend_api_needs.md`, `AGENTS.md`, `README.md`, and `docs/journal.md`, and opened PR #7 (`develop` -> `main`).
- Files: `docs/{decisions,frontend_api_needs,journal}.md`, `PRD.md`, `tasks.md`, `AGENTS.md`, `README.md`, `progress.md`
- Verified by: `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest -q` -> `115 passed`; read-only cache measurement -> `300x300` PNG mean `189.7 KiB` (`~19.4 MB`/100, `~194.0 MB`/999), WebP q85 `31.4 KiB`, `data/tpw.db` `4.80 MB`, `data/sentinel2_cache` `623.32 MB` untouched.
- Problems / open: Waiting on owner to merge PR #7 (`PR7a`) before syncing `develop` and starting `T3.2` (`PR7b`). Non-persistent hosting wipes `data/preview_cache/` on restart (re-rendered on first view; core endpoints & model cache unaffected).

### Pre-T3.2 Decisions (`ADR-015`) & Complete Telegram Removal (2026-12-27)
- Done: Recorded all 11 owner product/API decisions (`ADR-015`) across `docs/decisions.md`, `PRD.md`, `tasks.md`, and `docs/frontend_api_needs.md` (specialist website, unchanged farmer advisory under `"الإرشاد الموجه للمربي"`, 10 m preview+bounds & river GeoJSON endpoints, plume outline proposal-only, no rain map toggle, Evidence rain chart + date list, Travel Time hours-only & Home `CHECK_NOW` non-expired windows, Replay carried alert + small rejected icon + distinct `STALE`, Home current-only, `"هذا لا يعني أن الماء آمن."` on `NORMAL`, `GAP-01/02/03/05/08/09/10/11/12/14` approved) and removed Telegram completely (`PRD` F11, `tasks.md` T4.2/`FE-09` without renumbering, `src/tpw/bot/`, config/env, ORM `Subscriber`/`Alert`, new migration `0003_drop_telegram_tables` leaving `0001` untouched).
- Files: `docs/{decisions,frontend_api_needs,journal}.md`, `PRD.md`, `tasks.md`, `progress.md`, `.env.example`, `src/tpw/config.py`, `src/tpw/db/{__init__,models}.py`, `src/tpw/db/migrations/versions/0003_drop_telegram_tables.py`, `tests/test_{config,db}.py`, deleted `src/tpw/bot/__init__.py`
- Verified by: `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest -q` -> `115 passed`; `alembic upgrade head` -> `0003_drop_telegram_tables (head)` on empty DB & existing `0002` `data/tpw.db` (`6` tables, `1,001` scenes / `5,005` features / `220` labels / `3,282` rain_day / `6` model_run intact, `0` subscriber/alert).
- Problems / open: Conflicts reported to owner (e.g., `AGENTS.md`/`README.md` still mention fish-farmer website wording; Stitch mockups in `design/screens/` predate ADR-015; `blue` band cached only for 200 scenes for 10 m RGB previews; F12 non-Telegram failure notice channel for T4.1; `advisory.py` `NORMAL` lacks standalone `"هذا لا يعني أن الماء آمن."`). Ready for T3.2 when owner says go.

### Pre-T3.2 Documentation Audit — Frontend API Needs & Missing Screens/States (2026-12-27)
- Done: Audited all `22` Stitch screens (`design/screens/`, HTML + PNG) against `PRD.md` P6–P8, `src/tpw/rules/`, `models.py`, and `config.py`; created `docs/frontend_api_needs.md` (element-by-element source mapping, 9 state/edge/replay API specs, flagged no-data UI items, `14` gap proposals `GAP-01`..`GAP-14`, `9` open owner decisions incl. primary reader); added separate `"Frontend: missing screens and states"` (`FE-01`–`FE-13`) to `tasks.md` without modifying existing tasks/gates; logged in `docs/journal.md`.
- Files: `docs/frontend_api_needs.md`, `tasks.md`, `docs/journal.md`, `progress.md`
- Verified by: `git diff --stat` (docs-only, `0` code/test/PRD edits); `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest -q` -> `114 passed`.
- Problems / open: `14` API/design gap proposals and `9` open owner decisions (incl. PRD P1 fish farmer vs website specialist audience, Home `بيانات الأمطار` map toggle with no spatial rain data, map imagery source, concise vs `advisory.py` copy, April 12/30 carried+rejected display) await owner direction before T3.2 / post-G3 frontend.

### Design Export (Stitch MCP) — Canonical `DESIGN.md` & 22 Chosen Screens (2026-12-27)
- Done: Exported Stitch project `projects/14597383161076940138` canonical `"River map"` design system to `DESIGN.md` and all `22` chosen screens (`11` desktop `1280px` + `11` mobile `390px`) as verbatim HTML + verified PNG screenshots under `design/screens/` (plus verbatim `design/tailwind.config.js`), ignored discarded `field-bulletin` & `monitoring-room` directions, wrote zero frontend code (Gate G3 respected), logged in `docs/journal.md`, and audited missing screens/states.
- Files: `DESIGN.md`, `design/tailwind.config.js`, `design/screens/*/*.{html,png}` (`22` HTML + `22` PNG), `docs/journal.md`, `progress.md`
- Verified by: Pixel-margin audit + visual inspection -> `22/22` PNGs unclipped (`1280px`/`390px`); `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest -q` -> `107 passed`.
- Problems / open: Missing states/screens reported to owner (Home/Replay/ETA loading & error states, Home rain-layer & live/`WATCH+STALE` states, Replay `STALE` & desktop/mobile carried-state mismatch, `/observations/{id}` detail view, Telegram CTA, mobile open-menu state, PWA offline & 404). T3.1 Gate G2 & F8 review still pending.

### T3.1 Rain flag, state machine, Arabic templates (F6–F9), & Gate G2 evaluation (2026-12-27)
- Done: Locked `CHECK_NOW_MIN_PLUME_WIDTH=0.50` strictly on `2018-2025` `M1` LOYO, implemented F6–F9 (`src/tpw/rules/*`) + `scripts/run_g2_rules_eval.py`, recorded owner Gate G2 Option A (`ADR-013`) & PRD F8 Arabic template + rain-availability approval (`ADR-014`), fixed ETA expiry, unavailable-rain wording, `80%/<=2d` availability, removed `"50%"` phrase, and fixed `NaN` rain-flag bug via TDD.
- Files: `src/tpw/config.py`, `src/tpw/rules/{__init__,rain_flag,state_machine,advisory,eta}.py`, `scripts/run_g2_rules_eval.py`, `tests/test_{config,rules}.py`, `reports/g2_rules_evaluation.md`, `README.md`, `docs/{decisions,journal}.md`, `progress.md`
- Verified by: `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest -v` -> `114 passed` (`35` in `tests/test_rules.py`); `scripts/run_g2_rules_eval.py` -> Gate G2 numbers unchanged (Option A: `23` alerts, `7` non-Apr26 periods, `5` Apr 2026 `CHECK_NOW`, `15/19` `wide`, `0/21` inv).
- Problems / open: Known limitations logged (`ADR-014`): missing/`NaN` rain days count as `0.0 mm`; ETA expiry is date-level, not hour-level; F6 `100 mm` provisional & F9 ETA uncalibrated. Ready for T3.2 when owner says go.

### T2.6 Gate G1 evaluation, independent leakage review, & owner decision (2026-12-27)
- Done: Locked ADR-009 G1 criteria in `PRD.md` P10 (`21eec9b`), ran locked once-only `scripts/run_g1_eval.py`, generated `reports/g1_evaluation.md`, completed fresh leakage review (`g1-leakage-reviewer`), added PR #6 ablations & 5-seed table (`3ca0c5f`), recorded owner Gate G1 decision adopting `M1` (`ADR-011`), added presentation journal rule to `AGENTS.md`, and supplemented past decisions in `docs/journal.md` from repo records only.
- Files: `PRD.md`, `AGENTS.md`, `scripts/run_g1_eval.py`, `reports/g1_evaluation.md`, `tests/test_{config,detector}.py`, `README.md`, `docs/{decisions,journal}.md`, `progress.md`
- Verified by: `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest -q` -> `79 passed`; `scripts/run_g1_eval.py` -> `M1` passes all 5 ADR-009 criteria (`10` non-event ep [`-76.7%` vs B0, `-44.4%` vs B0-prep], `2026-04-05` True/True, `16/19` `wide`, `0/21` invalid, `861` valid); fewer ep than matched plain darkness thresholds on `2018-2025` (`10` vs `13`/`15`), identical on `2026`.
- Problems / open: Provisional AI labels (ADR-005), single documented event (PRD P10), non-blind `2026` & shared `2200.0`/`SCL=6` caveats disclosed. Waiting on owner to merge PR #6 before starting T3.1 (remember T3.1 `CHECK_NOW` width-threshold risk: choose on `2018-2025` only, report every April 2026 scene, never tune on `2026`).

### T2.5 Canonical F3 features & locked M1–M3 anomaly detectors (2026-12-27)
- Done: Built canonical per-scene `f3_v1` extractor (`src/tpw/process/features.py`, `scripts/build_features.py`, persisted `1,001` rows / `861` valid / `0` nulls on valid), designed strictly on `2018-2025` LOYO (`N=878`, zero 2026 data, 5-seed stable), implemented `src/tpw/model/detector.py` (`M1`–`M3` + ablations `M1_raw_f3`, `M3_b1_gated`, `check_gate_g1_criteria`, `ModelRun` persistence), and added offline anti-leakage tests (`tests/test_features.py`, `tests/test_detector.py`).
- Files: `src/tpw/config.py`, `src/tpw/process/{__init__,features}.py`, `src/tpw/model/{__init__,detector}.py`, `scripts/{build_features,run_g1_eval}.py`, `tests/test_{features,detector}.py`
- Verified by: `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest -v` -> `77 passed` (incl. causal rain mutation, LOYO boundary & test-fold mutation, past-only future-mutation, brightening guard, G1 criteria tests); committed (`91242ae`) strictly before running `2026`.
- Problems / open: Raw 9-feature `IsolationForest` (`M1_raw_f3`) isolated seasonal/stage outliers (`3/13` pre-2026 `wide`) — kept as failure ablation and replaced with directional positive-tail features + training-fold `rz >= 1.5`.

### T2.4 Cross-river plume width F4 (2026-12-27)
- Done: Implemented 10 perpendicular bank-to-bank transects across the island-free downstream Tigris reach (`rows 228..266`, `plume_width.py`, `scripts/run_plume_width.py`), added 6 synthetic-raster & persistence unit tests (`tests/test_plume_width.py`), persisted `1,001` `plume_width_t24` rows (`861` valid), updated `README.md` & `docs/journal.md`, and generated `reports/plume_width_t24.md` comparing Summer 2018 vs April 2026.
- Files: `src/tpw/config.py`, `src/tpw/process/{__init__,plume_width}.py`, `scripts/run_plume_width.py`, `tests/test_plume_width.py`, `reports/plume_width_t24.md`, `README.md`, `docs/journal.md`, `progress.md`
- Verified by: `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest -v` -> `68 passed`; `scripts/run_plume_width.py` -> `861/1001` valid; pre-2026 class medians order cleanly (`normal 0.000`, `narrow 0.443`, `wide 0.710`) with substantial scene-level overlap (`6/19` `narrow` >= `0.5729`, `9/16` `wide` <= `0.7500`, `2019-04-04` at `0.0417`; `5/82` `normal` vs `4/19` `narrow` in `[0.1181, 0.3030]`); Summer 2018 all-valid `0.259` / B0-alerts `0.550` vs April 2026 `wide` `0.789` (peak `1.000` Apr 4, `0.933` Apr 5).
- Problems / open: Provisional AI labels only (ADR-005). Waiting on owner to merge PR #5.

### T2.3 Glint correction experiment (2026-12-27)
- Done: Implemented clean-room `swir_direct`, `swir_floor`, `hedley_swir`, `hedley_nir`, and asymmetric SWIR16 guard (`glint.py`, `scripts/run_glint_experiment.py`), evaluated all 6 arms + B0 via T2.1 harness across 1,001 scenes, persisted `glint_t23` features, logged ADR-008 (**KEEP** `hedley_swir` + `|delta_swir| <= 400`), updated `docs/journal.md`, and wrote `reports/glint_experiment_t23.md`.
- Files: `src/tpw/config.py`, `src/tpw/process/{__init__,glint}.py`, `scripts/run_glint_experiment.py`, `tests/test_glint.py`, `reports/glint_experiment_t23.md`, `docs/{decisions,journal}.md`, `progress.md`
- Verified by: `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest -q` -> `67 passed` (`7` in `test_glint.py`); `scripts/run_glint_experiment.py` -> non-event episodes `18` (`2.00/yr`, `-58.1%` vs B0 `43`, `-52.6%` vs T2.2 `38`), `0/21` labeled-`invalid` alerts, `wide` Mode A/B P/R `0.516/0.842` & `0.400/0.842`, `2026-04-05` stays strong alert (`dn/up=0.550`, `rz=4.146`, `dSWIR=-12.0`).
- Problems / open: Raw `swir_direct` failed (`59` episodes, haze over-subtraction) — reported & rejected; `2026-04-30` (`dSWIR=+447`) flagged `SKIP_GLINT_ASYMMETRIC`.

### T2.2 Water polygon and SCL screening (2026-12-27)
- Done: Cached `scl.tif` & `swir16.tif` for all 999 scenes (`0` errors); added static pre-2026 WGS84 Tigris channel polygons, `((NDWI > 0.02) | (SCL == 6)) & scl_valid` water mask, corridor SCL (`>25%`) + surrounding-reach `SCL=3` cloud-shadow (`>10%`) checks (`screening.py`, `scripts/run_screening.py`), persisted `screen_t22` features, logged ADR-007 & `docs/journal.md`, and generated `reports/screening_t22.md`.
- Files: `src/tpw/config.py`, `src/tpw/process/{__init__,screening}.py`, `scripts/run_screening.py`, `tests/test_screening.py`, `reports/screening_t22.md`, `docs/{decisions,journal}.md`, `progress.md`
- Verified by: `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest -q` -> `66 passed` (`9` new in `test_screening.py`); `scripts/run_screening.py` -> `valid=862/1001` (B0 `890`, `-28`), non-event episodes `38` (`4.22/yr`, B0 `43`), Apr 2026 first alert `2026-04-04` (`2026-04-05` measured in-channel `790 px`), `wide` Mode A P/R `0.425/0.895`, alerts on labeled `invalid` `6/21` (`0/6` cloud errors -> OmniCloudMask deferred).
- Problems / open: All `6` remaining labeled-`invalid` alerts are `0.0-0.2%` cloud summer `R135` sunglint scenes (addressed in T2.3).

### T2.1 PRD P10 evaluation harness for B0 and B1 (2026-12-26)
- Done: Populated 3,282 Hamrin rain days (`total_gaps=0`) in `data/tpw.db`, built reusable PRD P10 evaluation harness (`eval.py` + `scripts/run_eval.py`, LOYO + past-only splits, dual `wide` metrics, `wide` date spread), logged ADR-006, and generated `reports/eval.md`.
- Files: `src/tpw/config.py`, `src/tpw/model/{__init__,eval}.py`, `scripts/run_eval.py`, `tests/test_eval.py`, `reports/eval.md`, `docs/decisions.md`, `README.md`, `progress.md`
- Verified by: `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest -v` -> `46 passed`; `scripts/run_eval.py` -> B0: `43` non-event ep (`4.78/yr`), `wide` P/R `0.346/0.947` (excl. `uncertain`) & `0.225/0.947` (`uncertain` non-`wide`), Apr 2026 first alert `2026-04-05`; B1: `4` non-event ep (`0.44/yr`), `wide` P/R `0.273/0.158`, event start `2026-03-22`.
- Problems / open: Provisional AI labels only (ADR-005) & single documented event (PRD P10). Waiting on owner to merge PR #4.

### T1.6 Import provisional AI labels, relabel agreement, and wide date spread (2026-12-26)
- Done: Added migration `0002_add_label_source` (`label.source`, `label.notes`), updated `PRD.md` & `tasks.md` for provisional ADR-005 AI labels, implemented `labels.py` + `scripts/import_labels.py`, and imported 220 rows from `data/label_pack/labels_ai.csv` (`source=ai_consensus_5round`) into `data/tpw.db`.
- Files: `PRD.md`, `tasks.md`, `src/tpw/db/models.py`, `src/tpw/db/migrations/versions/0002_add_label_source.py`, `src/tpw/process/{__init__,labels}.py`, `scripts/import_labels.py`, `tests/test_{db,labels_import}.py`, `reports/labels_summary.md`, `progress.md`
- Verified by: `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest -v` -> `41 passed`; `scripts/import_labels.py` -> run 1 `inserted=220`, run 2 `inserted=0 updated=0`; pass-1 counts `invalid=21, normal=90, narrow=20, wide=19, uncertain=50`; cross-round duplicate match `278/400 (69.5%)`; `wide` split: `6` in April 2026, `13` outside (`2018: 4`, `2019: 9`).
- Problems / open: Provisional AI labels only (not human ground truth; 57/220 disputed; `2026-04-04` `SKIP_LOW_WATER` haze chip marked `wide` by AI — flagged for owner review).

### T1.5 Blind offline label pack generator (2026-12-26)
- Done: Implemented stratified PRD P5 sampler (`label_pack.py`, `scripts/build_label_pack.py`), incrementally cached `blue` band for 200 unique scenes, and generated `data/label_pack/` (220 side-by-side RGB + water-contrast PNG chips: 80 alerts + 120 year/month-stratified non-alerts + 20 blind relabels, blank `labels.csv`, separate `_blind_key.json`, `README_LABELING.md`).
- Files: `src/tpw/process/{__init__,label_pack}.py`, `scripts/build_label_pack.py`, `tests/test_label_pack.py`, `progress.md`
- Verified by: `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest -v` -> `38 passed`; audit script confirmed 220 chips, all 9 years (12–16/yr), all 12 months (9–12/mo), 0 leaks, 0 prefilled labels; visually checked `chip_001.png`.
- Problems / open: Waiting on owner to merge PR #3 and complete offline labeling in `data/label_pack/labels.csv` for T1.6.

### T1.4 Reproduce frozen baseline B0 (2026-12-26)
- Done: Fixed `GDAL_CURL_CA_BUNDLE` strict TLS and incremental band caching in `sentinel2.py`, ported frozen B0 baseline into `src/tpw/process/baseline.py` and `scripts/reproduce_baseline.py`, and cached + processed all 1,001 scenes (`2018-01-02`..`2026-12-23`) in `data/sentinel2_cache` (434M) and `data/tpw.db`.
- Files: `src/tpw/config.py`, `src/tpw/ingest/{__init__,sentinel2}.py`, `src/tpw/process/{__init__,baseline}.py`, `scripts/reproduce_baseline.py`, `tests/test_baseline.py`, `tests/test_sentinel2_ingest.py`, `reports/baseline_reproduction.md`, `progress.md`
- Verified by: `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest -q` -> `35 passed`; `scripts/reproduce_baseline.py` -> `ref_valid=890 ref_alerts=80 | rep_valid=890 rep_alerts=80 | status_matches=1001/1001 diffs=0` (`max_abs_diff=0.0` across all 6 numeric columns).
- Problems / open: None. (2 `ERR` rows are 2018 requester-pays `.jp2` paths matching reference CSV.)

### T1.3 Rain history and recent rain with gap reporting (2026-12-26)
- Done: Verified Open-Meteo Forecast `past_days` parameters live, implemented `rain.py` + `scripts/ingest_rain.py` with ERA5 archive-over-forecast precedence, future-date guard, missing/null gap analysis, and ADR-004.
- Files: `src/tpw/ingest/{__init__,rain}.py`, `scripts/ingest_rain.py`, `tests/test_rain_ingest.py`, `docs/decisions.md`, `progress.md`
- Verified by: `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest -v` -> `27 passed`; live `scripts/ingest_rain.py --start 2018-01-01 --end 2026-12-26 --past-days 14` -> `expected=3282 present=3282 archive_valid=3282 total_gaps=0` (run 2 `skipped=3297`).
- Problems / open: Waiting for owner to review and merge PR #2 before starting T1.4.

### T1.2 Sentinel-2 catalog search and cached windowed download (2026-12-26)
- Done: Added HTTP retry helper (`http.py`), STAC search with POST/GET pagination, orbit extraction (`R092`/`R135`), atomic local COG window cache (`nearest` for `scl`, `bilinear` for reflectance), idempotent DB ingest with failure recording & recovery, and CLI script.
- Files: `src/tpw/ingest/{__init__,http,sentinel2}.py`, `scripts/ingest_sentinel2.py`, `tests/test_sentinel2_ingest.py`, `progress.md`
- Verified by: `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest -v` -> `22 passed`; live `scripts/ingest_sentinel2.py --start 2026-04-04 --end 2026-04-08 --metadata-only` -> run 1 `inserted=3`, run 2 `skipped=3`.
- Problems / open: In this local sandbox proxy (`CURL_CA_BUNDLE=/tmp/proxy_cert_*.pem`), GDAL's bundled libcurl fails TLS verification on remote S3 COGs (we do not set `GDAL_HTTP_UNSAFESSL=YES`); `httpx` verifies S3 over TLS cleanly (note for T1.4 if remote COG fetch is run inside this sandbox).

### T1.1 Database schema and first migration (2026-12-26)
- Done: Implemented all 8 PRD P8 SQLAlchemy tables (`scene`, `feature`, `label`, `rain_day`, `model_run`, `assessment`, `subscriber`, `alert`) with `UTCDateTime`, SQLite `PRAGMA foreign_keys=ON`, and Alembic migration `0001_initial_schema`.
- Files: `alembic.ini`, `src/tpw/db/{__init__,models,session}.py`, `src/tpw/db/migrations/**`, `tests/test_db.py`, `README.md`, `progress.md`
- Verified by: `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest -v` -> `16 passed`; `alembic upgrade head` on empty SQLite -> `0001_initial_schema (head)`.
- Problems / open: None.

### T0.4 Progress tracker and decisions log (2026-12-26)
- Done: Created `docs/decisions.md` (ADR-001 to ADR-003 plus verified licence table for all 17 direct/build deps) and finalized `progress.md` per AGENTS.md template with `WAITING FOR MERGE: PR #1`.
- Files: `docs/decisions.md`, `progress.md`
- Verified by: `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest -q` -> `12 passed`; `git diff main..HEAD` audited for secrets/data.
- Problems / open: Waiting for owner to review and merge PR #1 before starting M1 (T1.1).

### T0.3 GitHub Actions CI workflow (2026-12-26)
- Done: Added `.github/workflows/ci.yml` running `ruff check .` and `pytest -q` on Python 3.11 and 3.12 for pushes to `develop`, PRs to `main`, and `workflow_dispatch`.
- Files: `.github/workflows/ci.yml`, `progress.md`
- Verified by: `gh run watch 51958522752 --exit-status` -> `completed` / `success` (both Python 3.11 and 3.12 jobs passed).
- Problems / open: None.

### T0.2 Repo layout, pinned dependencies, lint, and tests (2026-12-26)
- Done: Created PRD P9 package layout (`src/tpw/{ingest,process,model,rules,api,bot,db}`, `config.py`), pinned `pyproject.toml` (Python 3.11/3.12 compatible, licences verified), extended `.gitignore`, added `.env.example`, `README.md` commands, and `tests/test_config.py`.
- Files: `.gitignore`, `.env.example`, `pyproject.toml`, `README.md`, `src/tpw/**`, `tests/test_config.py`, `scripts/.gitkeep`, `reports/.gitkeep`, `progress.md`
- Verified by: `.venv/bin/pip install -e ".[dev]"` -> exit 0; `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest -q` -> `12 passed`.
- Problems / open: None.

### T0.1 Workspace inventory (2026-12-26)
- Done: Inspected `feasibility/`, `frozen_backtest_2018_2026.csv`, STAC/Open-Meteo JSON schemas, `COMPETITOR_REPORT.md`, and `RESEARCH_LOG.md`; documented reusable items, caveats, and available tools/MCPs.
- Files: `progress.md`
- Verified by: `python3` summary script -> 1,001 CSV rows (890 valid, 80 alerts, 99 glint, 10 low-water, 2 err); `git check-ignore -v` confirms `feasibility/`, `COMPETITOR_REPORT.md`, `RESEARCH_LOG.md` are ignored.
- Problems / open: `sat:relative_orbit` is `None` in Earth Search v1 STAC items (note for T1.2/T2.5); `feasibility/test_frozen_backtest_2018_2026.py` sets `GDAL_HTTP_UNSAFESSL=YES` (fix on port).
