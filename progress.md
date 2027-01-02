# Progress
## Resume here
- Task: T3.3 (Backend Live on Render Free — DONE) | Status: WAITING FOR MERGE: PR #24
- Last done step: Merged `PR #22` (`fd1729a`, `7/7` CI green) and `PR #23` (`main -> release`, `7ae3b5f`); verified Render Free/Hobby billing docs & `$0` Build Pipeline spend limit; deployed `tigris-plume-watch-api` via Blueprint from `release` to `https://tigris-plume-watch-api.onrender.com` (`Free`, `Frankfurt`, `Docker`, `/api/v1/health`, `TPW_CORS_ORIGINS` empty, connected to Neon with zero DB changes); verified all `9` OpenAPI endpoints `HTTP 200` with live Neon data, closed CORS, read-only `POST` `405`, and `0` log/OOM errors; recorded `ADR-028` and opened docs-only `PR #24` (`develop -> main`; do NOT merge to `release`).
- Next exact step (with command): Wait for owner to merge `PR #24` (`develop -> main`), then sync (`git switch develop && git fetch origin && git merge --ff-only origin/main`). Next tasks: Netlify static frontend deploy (`web/dist/`) + setting `TPW_CORS_ORIGINS` on Render (separate task), Neon DB password rotation hygiene, and `T5.4` (`0/3` unattended scheduled runs observed yet on `main`).
- Uncommitted or running: None (`WAITING FOR MERGE: PR #24`).
- Waiting on owner: Review & merge `PR #24` (`develop -> main`; do NOT merge to `release` for docs-only).

## Frontend Board (`docs/FRONTEND_TASKS.md`, started 2027-01-02; CLOSED 2027-01-02 per `ADR-027`)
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
| F4.1 | DONE | 2027-01-02 | `ee93479` | F4 (`PR #19`, merged `e1f990d`) |
| F4.2 | DONE | 2027-01-02 | `8ee27f2` | F4 (`PR #19`, merged `e1f990d`) |
| F4.3 | DONE | 2027-01-02 | `8b89b52` | F4 (`PR #19`, merged `e1f990d`) |
| F4.4 | DONE | 2027-01-02 | `c06bbf2` | F4 (`PR #19`, merged `e1f990d`) |
| F4.5 | DONE | 2027-01-02 | `3f27d3c` | F4 (`PR #19`, merged `e1f990d`) |
| F4.6 | DONE | 2027-01-02 | `377e219` | F4 (`PR #19`, merged `e1f990d`) |
| F5.1 | DONE | 2027-01-02 | `37457c3` | F5 (`PR #20`, merged `07f1df2`) |
| F5.2 | DONE | 2027-01-02 | `769a883` | F5 (`PR #20`, merged `07f1df2`) |
| F5.3 | DONE | 2027-01-02 | `13dc747` | F5 (`PR #20`, merged `07f1df2`) |
| F5.4 | DONE (Gate FG APPROVED) | 2027-01-02 | `56e4117` (+`e63d37a` `ADR-027`) | F5 (`PR #20` merged `07f1df2`; `PR #21` merged `0f85863`) |

## Backend Board (Backend & Modeling Closed per `ADR-021`, `PR #13` merged `f0b2b5f`)
| Task | Status | Date | Commit | PR |
|---|---|---|---|---|
| T0.1–T3.2 | DONE | 2026-12-26..28 | `8cc8265`..`c3ca8ef` | PR #1–#8 |
| T3.3 | DONE | 2027-01-02 | `7ae3b5f` (`ADR-028`) | PR8a (`PR #9`/`#10`, `PR #22`/`#23` merged; live at `https://tigris-plume-watch-api.onrender.com`; docs `PR #24`) |
| T4.1 | DONE | 2027-01-01 | `2c35742` | PR8b (`PR #11` merged; manual run `53187585411` on `main` succeeded in `2m 18s`) |
| T5.1–T5.3 | DONE | 2027-01-01 | `d53fa9f`..`0ee0574` | PR9 (`PR #12`, merged `3567882`) |
| T5.4 | IN PROGRESS | 2027-01-01 | - | Parallel on `main` (`0/3` unattended scheduled runs so far; first due `2027-01-02 15:17 UTC`) |
| T5.5 | DONE | 2027-01-01 | `a250f4e` / `f0b2b5f` | `PR #13` merged; Gate G3 APPROVED (`ADR-021`); Backend & Modeling formally closed |

## Available tools, skills & MCP servers (F0 verified 2027-01-02)
- **CLI tools verified**: `python3` (3.12.3), `uv`, `node` (`v20.20.2`), `npm` (`10.8.2`), `npx` (`10.8.2`), `git`, `gh` (logged in as `Islam-Raad-dev`, scopes `repo`, `workflow`), `.venv/bin/ruff`, `.venv/bin/pytest`. `rg` is not installed (`grep` available).
- **MCP servers available (relevant)**: `context7_context7` (library docs for React/Vite/Leaflet/FastAPI/Playwright), `parallel_parallel-search` (web docs/free-tier checks), `stitch_StitchMCP` (design reference only; already exported to `DESIGN.md` & `design/screens/`). No GitHub MCP server attached (use `git` + `gh`).
- **Skills & subagents available (relevant)**: `verification-before-completion`, `test-driven-development`, `systematic-debugging`, `a11y-debugging`, `chrome-devtools`, `context7-mcp`, `code-review`, `requesting-code-review`; `research` subagent (read-only audit/review).

## Log (newest first, max 6 lines per task)
### T3.3 Live Backend Deployment on Render Free + Neon Verification (`PR #23`, `ADR-028`, `PR #24`) (2027-01-02)
- Done: Promoted `main -> release` (`PR #23`, `7ae3b5f`, confirmed `backend/Dockerfile` + `render.yaml`), checked Render official Free/Hobby billing & `$0` Build Pipeline spend limit, created Blueprint `tigris-plume-watch` -> `tigris-plume-watch-api` (`https://tigris-plume-watch-api.onrender.com`, `Free`, `Frankfurt`, `Docker`, `/api/v1/health`, `TPW_CORS_ORIGINS` empty, Neon connected with zero DB mutations), verified all `9` OpenAPI endpoints live, recorded `ADR-028`, and opened docs-only `PR #24` (`develop -> main`; do not merge to `release`).
- Files: `progress.md`, `docs/{tasks,journal,decisions}.md`
- Verified by: Live HTTP verification -> `9/9` endpoints `HTTP 200` (`health` `370.8`/`190.5 ms`, `status` `252.5`/`259.9 ms` `NORMAL` `2027-01-02`, `replay/april-2026` `243.0`/`182.6 ms` `30` days, `observations` `1,007` scenes/`862` valid, two 10 m PNG previews `943,492 B` & `892,106 B` `PRECOMPUTED -> HIT`, `rain` `3,289` days/`14.2 mm`, `eta` `5` stations, `geometry/river` `3` features); CORS closed (`ACAO: None`); `POST /api/v1/status` -> `405`; Render deploy `1m 38s`, Logs/Events `0` errors / `0` OOM / `0` restarts, Bandwidth `1 MB / 5 GB`.
- Problems / open: Render prompted for card twice (`Add Card` + `Payment Information Required`) and required GitHub `Configure account`; no Render bandwidth spend limit exists (`$0.15/GB` above `5 GB/mo`); Render Free hides live RAM/CPU graphs; 15-min idle spin-down wake & uncached S3 preview render not directly measured; Neon DB password rotation recommended after chat paste; `T5.4` still `0/3` scheduled runs (`2` manual); `WAITING FOR MERGE: PR #24`.

### T3.3 Step 1 Repo Prep (`web/public/_redirects` & `PR #22`) (2027-01-02)
- Done: Synced `develop` via fast-forward to merged `PR #21` (`0f85863`, containing Gate FG approval commit `e63d37a`), added `web/public/_redirects` (`/* /index.html 200`) for future SPA fallback routing without touching Netlify or backend code, verified all backend and web checks pass, and prepared `PR #22` (`develop -> main`) ahead of `main -> release` for Render Free backend deployment.
- Files: `web/public/_redirects`, `progress.md`
- Verified by: `.venv/bin/ruff check --config backend/pyproject.toml backend` -> `All checks passed!`; `.venv/bin/pytest -c backend/pyproject.toml backend/tests -q` -> `174` passed `[100%]` (exit `0`); `web` `npm run check:api-types` OK, `npm run lint` clean, `npm run typecheck` clean, `npm run test` -> `14 passed (14)`, `65 passed (65)`, `npm run build` -> exit `0` (`dist/_redirects` verified `/* /index.html 200`).
- Problems / open: `WAITING FOR MERGE: PR #22`. Next after merge + green CI on `main`: open `main -> release` PR and verify `release` contains `backend/Dockerfile` and `render.yaml`.

### F5.4 Gate FG Owner Approval (`ADR-027`) & Frontend Phase Closure (`PR #21`) (2027-01-02)
- Done: Synced `develop` to merged `PR #20` (`07f1df2`); recorded owner's explicit **Gate FG APPROVAL** (`ADR-027`, accepting `ENV-01` WebKit host `libavif16` limitation and `PERF-01` native 10 m lossless PNG retention per `ADR-017` as known limitations), checked off `F5.4`, closed the Frontend phase (`F0`–`F5`), and opened `PR #21` (`develop -> main`) without deploying.
- Files: `docs/{decisions,journal,FRONTEND_TASKS,tasks}.md`, `progress.md`
- Verified by: Docs-only closure PR (`git diff --stat origin/main..HEAD -- backend/ web/ docs/openapi.json` empty; `docs/decisions.md` & `docs/journal.md` strictly append-only; markdown link check `0` broken links; CI verified on `PR #21`).
- Problems / open: `WAITING FOR MERGE: PR #21`. Known accepted limitations: `ENV-01` (WebKit host `libavif16`), `PERF-01` (lossless 10 m PNG on 4G mobile). Remaining project work: Final Deployment (postponed `T3.3` + static `web/dist/` after owner go-ahead) & parallel `T5.4` (`0/3` scheduled daily runs yet).

### F5.4 Gate FG Handover Package, 5-Minute Manual Test List, & Phase F5 PR (`PR #20`) (2027-01-02)
- Done: Added the 5-minute owner manual test checklist & Gate FG sign-off prompt to `reports/frontend_qa.md` §9 and artifact `gate_fg_handover.md` (linking all `52` `360`/`390`/`1440 px` + corridor alignment screenshots in `phase_f4_screenshots.md`), kept `F5.4` open (`[ ]`) and `Gate FG` `PENDING` awaiting explicit owner approval, verified `git diff --stat origin/main..HEAD -- backend/ docs/openapi.json` empty, pushed `develop`, and opened `PR #20` (`develop -> main`).
- Files: `reports/frontend_qa.md`, `progress.md`, `docs/journal.md`
- Verified by: Full `F5.1` suite green on unchanged code (`65/65` Vitest, `42/42` Playwright Chromium+Firefox, `174/174` local backend pytest, `0` npm audit vulnerabilities, Ruff/ESLint/tsc clean, `0` backend/OpenAPI diffs); `F5.2`–`F5.4` are docs-only; CI verified on `PR #20`.
- Problems / open: `WAITING FOR MERGE: PR #20` and explicit owner **Gate FG** approval (noting `ENV-01` WebKit host `libavif16`, `PERF-01` mobile slow-4G `907.7 KB` PNG, `T5.4` `0/3` scheduled daily runs, and postponed `T3.3` Final Deployment).

### F5.3 Sync Project Docs (`docs/tasks.md`, `progress.md`, `docs/journal.md`, `docs/decisions.md` / `ADR-026`) (2027-01-02)
- Done: Updated `docs/tasks.md` frontend status summary (`FE-01`–`FE-08`, `FE-10`–`FE-13` implemented & verified; `FE-09` removed; backend tasks/gates unchanged), appended `ADR-026` to `docs/decisions.md` locking Phase F4–F5 technical hardening & Gate FG readiness, and updated `progress.md` and `docs/journal.md` (with full decision fields + Arabic presentation sentence).
- Files: `docs/{tasks,decisions,FRONTEND_TASKS,journal}.md`, `progress.md`
- Verified by: Verified `docs/decisions.md` & `docs/journal.md` strictly append-only, confirmed all links in `docs/tasks.md` resolve on disk, and verified `git diff --stat origin/main..HEAD -- backend/ docs/openapi.json` empty.
- Problems / open: None. Proceeding to `F5.4` (Gate FG handover & `PR #20`).

### F5.2 Frontend Documentation (`web/README.md` & Root Link Updates) (2027-01-02)
- Done: Created `web/README.md` documenting local dev (Vite proxy and direct CORS modes), production preview, all environment variables (zero secrets), locked `GET`-only CORS requirements (`ADR-018`/`Q-04`), unit/contract/Playwright commands (including Linux `libavif16` WebKit note), and static-hosting deploy notes (`web/dist/`, SPA fallback rewrite, Render cold-wake, `ADR-019` pricing check, no deployment executed); linked `web/README.md` and `reports/frontend_qa.md` from root `README.md`.
- Files: `web/README.md`, `README.md`, `docs/{FRONTEND_TASKS,journal}.md`, `progress.md`
- Verified by: Verified every relative markdown link target in `web/README.md` and `README.md` exists on disk, and confirmed all documented npm scripts exist verbatim in `web/package.json`.
- Problems / open: None. Proceeding to `F5.3`.

### F5.1 Full Suite Re-Run (`42/42` Chromium+Firefox Playwright, `65/65` Vitest, `174/174` Backend Pytest) (2027-01-02)
- Done: Synced `develop` to `origin/main` (`e1f990d`, `PR #19` merged), verified zero open code bugs (`BUG-01`–`BUG-06` already resolved in F4), expanded Firefox Playwright execution from `12` to all `21` tests (`a11y`, `dataCheck`, `e2e`, `perfHealth`, `responsive`) after fixing `3` Firefox harness quirks (`test.slow()`, `page.goto('/')` clearing `#main-content` hash, `4px` SVG stroke tolerance), re-ran the full frontend AND full local `174`-test backend suite, and updated `reports/frontend_qa.md` §8.
- Files: `web/e2e/{a11y,responsive}.spec.ts`, `reports/frontend_qa.md`, `docs/{FRONTEND_TASKS,journal}.md`, `progress.md`
- Verified by: `npm run check:api-types` OK; `npm run lint` clean; `npm run typecheck` clean; `npm run test` -> `14 passed (14)`, `65 passed (65)`; `npm run build` exit `0` (`0` warnings); `npm audit --omit=optional` -> `found 0 vulnerabilities`; Playwright Chromium + Firefox -> **`42 passed (5.1m)`** (`21/21` Chromium + `21/21` Firefox); backend `ruff check` -> `All checks passed!`; full local backend `pytest` -> **`174 passed`** (`[100%]`); `git diff --stat origin/main..HEAD -- backend/ docs/openapi.json` -> empty.
- Problems / open: Only non-code open items remain (`ENV-01` host missing `libavif16` for WebKit, `PERF-01` `907.7 KB` native PNG on mobile slow-4G). Proceeding to `F5.2`.

### F4.6 Live API vs UI Data Check, Final `reports/frontend_qa.md`, & Phase F4 PR (`PR #19`) (2027-01-02)
- Done: Added `web/e2e/dataCheck.spec.ts` (zero mocks; compares live local `uvicorn` JSON on `data/tpw.db` verbatim against rendered UI on `/replay`, `/evidence`, `/`, and `/eta` for `2026-04-04`, `2026-04-05`, `2026-04-14`, `2026-04-22`, `2026-04-30`, and latest scene `2026-12-23`), completed `reports/frontend_qa.md` with exact commands, real results, pass/fail, and honest `not run` entries, ran final consolidated verification suite, and opened `PR #19` (`develop -> main`).
- Files: `web/e2e/dataCheck.spec.ts`, `reports/frontend_qa.md`, `docs/{FRONTEND_TASKS,journal}.md`, `progress.md`
- Verified by: `npm run check:api-types` OK; `npm run lint` clean; `npm run typecheck` clean; `npm run test` -> `14 passed (14)`, `65 passed (65)`; `npm run build` exit `0` (`0` warnings); Playwright Chromium full suite -> **`21 passed (1.7m)`** (`0` console/page errors, `100%` exact API-vs-UI match across all `6` dates/scenes); Firefox -> `12 passed`; backend `ruff check` -> `All checks passed!`; `test_api.py` -> `17 passed`; `git diff --stat origin/main..HEAD -- backend/ docs/openapi.json` -> empty.
- Problems / open: WebKit blocked on host (`missing libavif16`, recorded as `not run`); mobile slow-4G Lighthouse on map routes `<85` due to `907.7 KB` native PNG (`PERF-01`, reported separately per PRD §10); `daily-pipeline.yml` (`T5.4`) still `0/3` unattended scheduled runs (first due `2027-01-02 15:17 UTC`). `WAITING FOR MERGE: PR #19`.

### F4.5 Line-by-Line Truth Audit & `FRONTEND_PRD.md` §6 Verification (2027-01-02)
- Done: Audited all `23` frontend source files (`web/src/{pages,components,utils}/`) via automated regex + cross-check script and manual line-by-line reading against `/api/v1/*`, `backend/src/tpw/rules/advisory.py`, `backend/src/tpw/config.py`, `reports/final_evaluation_ar.md`, `reports/labels_summary.md`, `reports/g2_rules_evaluation.md`, `docs/decisions.md`, and `docs/FRONTEND_PRD.md` §6 (lines 44–50); wrote full traceability matrix into `reports/frontend_qa.md` §6.
- Files: `reports/frontend_qa.md`, `docs/{FRONTEND_TASKS,journal}.md`, `progress.md`
- Verified by: Automated scan across `23` files -> `0` Eastern Arabic digits, `0` `"false alarm"`/`"إنذار كاذب"`, `0` Telegram/Firebase references, `100%` water-safety/cage/fish-death/alert mentions are strict disclaimers or negations, `ALL_MATCHED` on every `AboutPage` metric/date/ratio vs repo reports (`1,001`/`861`, `3,282`/`0`, `200`/`220`/`19`/`21`/`57`/`25.9%`/`278/400`/`69.5%`, `23`/`5`/`7`/`0.78`/`15/19`/`0/21`/`0.682`/`0.789`/`0.652`/`N=150`/`N=200`, `2–5`d, `17.5–29.2` to `60.7–101.1` h).
- Problems / open: Zero content/truth violations found. Proceeding to `F4.6`.

### F4.4 Lighthouse Performance & Cross-Browser Verification (`BUG-04`–`BUG-06`) (2027-01-02)
- Done: Ran cross-browser Playwright checks (Chromium `12/12` pass, Firefox `12/12` pass, WebKit blocked/not run on host missing `libavif16`) and Lighthouse `12.8.2` across all `5` routes (`mobile` + `desktop`, breaking out the `907.7 KB` native 10 m PNG separately); caught and fixed `BUG-04` (`web/public/favicon.svg` + `<link rel="icon">` eliminating 404 console error), `BUG-05` (`scrollbar-gutter: stable` + reserved loading `min-height` cutting CLS from `0.765` to `0.000`), and `BUG-06` (`React.lazy` for `EvidencePage`/`ReplayPage`/`RiverMap` + `manualChunks` separating `vendor-leaflet` `149.7 kB` + `leaflet.css`, eliminating Rollup `>500 kB` warning), each proven red -> green in `web/e2e/perfHealth.spec.ts`.
- Files: `web/public/favicon.svg`, `web/index.html`, `web/src/{App,main}.tsx`, `web/src/components/{RiverMap,HamrinRainChart}.tsx`, `web/src/pages/{HomePage,EvidencePage,ReplayPage}.tsx`, `web/src/styles/global.css`, `web/vite.config.ts`, `web/e2e/{perfHealth,e2e}.spec.ts`, `reports/frontend_qa.md`, `docs/{FRONTEND_TASKS,journal}.md`, `progress.md`
- Verified by: Pre-fix `perfHealth.spec.ts` -> `3 failed`; post-fix `npm run lint` clean, `npm run typecheck` clean, `npm run test` -> `14 passed (14)`, `65 passed (65)`, `npm run build` -> exit `0` (`0` chunk warnings); Playwright Chromium+Firefox -> **`24 passed (1.7m)`**; Lighthouse post-fix -> A11y **`100`** (all `10`), BP **`96–100`** (all `10`), Desktop Perf **`93–100`** (all `5`), Mobile Perf **`87–88`** non-map / `65` Home & `57` Evidence (`67–69.5%` bytes = `907.7 KB` native PNG per `ADR-017`).
- Problems / open: WebKit blocked on host (`missing libavif16`, recorded honestly as `not run`); mobile slow-4G map routes `<85` due to `907.7 KB` backend PNG (`PERF-01`, reported separately per PRD §10). Proceeding to `F4.5`.

### F4.3 Responsive Screenshots (`360`/`390`/`1440 px`), Design Diff, & River Corridor Alignment (2027-01-02)
- Done: Added `web/e2e/responsive.spec.ts` verifying `0` horizontal overflow across all `5` PRD widths (`360`, `390`, `768`, `1024`, `1440 px`), captured & visually inspected `52` PNGs (`phase_f4_screenshots.md`, clearly labeled live API vs test data), verified river corridor alignment geometrically & visually (`ON`/`OFF` pairs on `2026-12-23`, `2026-04-05`, `2026-04-14`, `2026-04-22` confirming exact Tigris channel fit), documented every difference vs `design/` in `reports/frontend_qa.md`, and archived `T4.1`–`F1.3` to `docs/progress-archive.md`.
- Files: `web/e2e/responsive.spec.ts`, `reports/frontend_qa.md`, `docs/{FRONTEND_TASKS,journal,progress-archive}.md`, `progress.md`
- Verified by: `npm run lint` clean, `npm run typecheck` clean; Chromium `e2e/responsive.spec.ts` against live local `uvicorn` (`data/tpw.db`) -> **`3 passed (34.5s)`**, `52` PNGs saved, `0` horizontal overflow, `0` console/page errors, `3/3` `/geometry/river` features strictly inside real preview bounds.
- Problems / open: Zero visual regressions or unapproved design divergences found; all differences vs older Stitch exports trace cleanly to PRD/ADR rules (`C-01`–`C-13`) or BiDi fix (`Latency.png`). Proceeding to `F4.4`.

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

*Older entries (`T0.1`–`T5.5`, `F0`–`F1.3`) archived in `docs/progress-archive.md` per `AGENTS.md` §8.*

## Gates
| Gate | Decision | Date |
|---|---|---|
| G1 | ADOPTED `M1` by owner (`ADR-011`): meets all `ADR-009` criteria and yields fewer non-event episodes than plain darkness thresholds at the same alert count on `2018-2025` (design set); does not detect more `wide` scenes or show clearly better precision; identical to plain thresholds on `2026` | 2026-12-27 |
| G2 | ADOPTED Option A by owner (`ADR-013`) & PRD F8 Arabic templates + `>=80% / <=2d` rain-availability rule APPROVED by owner (`ADR-014`): ungated image alerts (`M1 + pw>=0.50`) with independent rain `WATCH`; `7` alert periods outside Apr 2026, `5` valid Apr 2026 `CHECK_NOW`, `15/19` `wide`, `0/21` invalid | 2026-12-27 |
| G3 | APPROVED by owner (`T5.5`, `ADR-021`, `PR #13` merged `f0b2b5f`): `reports/final_evaluation_ar.md` reviewed, Backend & Modeling phase formally closed; Frontend phase started `2027-01-02` (`ADR-022`, `FRONTEND_PRD.md`, `FRONTEND_TASKS.md`); Final Deployment (`T3.3`) remains postponed to last step (`ADR-019`) and `T5.4` accumulates in parallel on `main` | 2027-01-01 |
| FG | APPROVED by owner (`F5.4`, `ADR-027`, `PR #20` merged `07f1df2`; `PR #21` merged `0f85863`): owner ran 5-minute manual test, accepted `ENV-01` (WebKit not run on host) and `PERF-01` (keep lossless native 10 m PNG per `ADR-017`) as known limitations; Frontend phase (`F0`–`F5`) formally closed; Final Deployment (`T3.3` backend on Render Free started 2027-01-02; Netlify static `web/dist/` deferred to later task) | 2027-01-02 |
