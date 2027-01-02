# Tigris Plume Watch — Frontend QA Report (`Phase F4`, `F4.1`–`F4.6`)

> **Date:** 2027-01-02  
> **Branch:** `develop` (base `main` at `480091b`, `PR #18` merged)  
> **Local API verified against:** `.venv/bin/uvicorn tpw.api.app:app` backed by unmodified local `data/tpw.db` (isolated temporary `TPW_PREVIEW_CACHE_DIR`)  
> **Backend & OpenAPI changes:** None (`0` files modified in `backend/` or `docs/openapi.json`)

---

## 0. Summary of All Failures & Findings (Listed First)

| ID | Task | Severity | Type | Description | Status / Proof |
|---|---|---|---|---|---|
| `BUG-01` | `F4.1` | High | Small frontend runtime bug | Navigating away from Home (`/`) right after viewport resize triggered an uncaught Leaflet runtime error in Chromium: `Cannot read properties of undefined (reading '_leaflet_pos')`. Root cause: Leaflet's default `zoomAnimation`/`fadeAnimation`/`markerZoomAnimation` left post-transition callbacks touching `this._mapPane` after React cleanup called `map.remove()`. | **FIXED (red -> green proven):** `e2e/e2e.spec.ts` Test #1 failed BEFORE fix with `Unexpected page errors: Cannot read properties of undefined (reading '_leaflet_pos')`; disabled Leaflet animations (`zoomAnimation: false`, `fadeAnimation: false`, `markerZoomAnimation: false`), added `{ animate: false }` on `fitBounds`/`invalidateSize`, guarded `ResizeObserver` against unmounted map, and called `map.stop()` before `map.remove()` in `web/src/components/RiverMap.tsx`. Re-run passed `9/9` (`0` page/console errors). |
| `BUG-02` | `F4.2` | Serious (WCAG 4.1.2) | Small frontend a11y bug | `@axe-core/playwright` reported serious violation `nested-interactive` on `.rain-chart-svg` across all 3 Evidence chart views (`evidence-live-latest`, `evidence-apr05-valid`, `evidence-apr12-rejected`) because `<svg role="img">` contained focusable `<rect role="button" tabindex="0">` day slots. | **FIXED (red -> green proven):** `e2e/a11y.spec.ts` Test #1 failed BEFORE fix with `nested-interactive` on `.rain-chart-svg`; changed `<svg role="img">` to `role="group"` in `web/src/components/HamrinRainChart.tsx` (preserving full `aria-label` and day-slot buttons). Re-run passed with **`0` critical, `0` serious, `0` moderate, `0` minor** violations across all `17` screen/state views. |
| `BUG-03` | `F4.2` | Serious (WCAG 1.4.4) | Small frontend a11y bug | Typography tokens in `web/src/styles/tokens.css` used fixed `px` values instead of `rem`, so setting browser default text size to `200%` kept `body` locked at `15px` instead of scaling to `30px`. | **FIXED (red -> green proven):** `e2e/a11y.spec.ts` Test #3 failed BEFORE fix (`bodyFontPx = 15`, expected `>= 28`); converted `--text-*-size` and `--text-*-line` tokens to exact `rem` equivalents (`value / 16`, pixel-identical at `100%` / `16px` root, zero design change). Re-run passed on all `5` routes at both `720px` (200% zoom) and `200%` text size with `0` horizontal overflow. |
| `BUG-04` | `F4.4` | Medium (Lighthouse BP) | Small frontend asset bug | Missing `/favicon.ico` / `<link rel="icon">` caused `HTTP 404` console errors on every route load in Lighthouse `errors-in-console` (dropping Best Practices to `93` on map routes, below `>= 95`). | **FIXED (red -> green proven):** `e2e/perfHealth.spec.ts` Test #1 failed BEFORE fix (`0` `<link rel="icon">`); added `web/public/favicon.svg` + `<link rel="icon">` in `web/index.html`. Re-run passed `200 OK` (`0` 404s); Lighthouse Best Practices rose to **`100`** on `/about`, `/eta`, `/replay` and **`96`** on `/`, `/evidence` (all `>= 95`). |
| `BUG-05` | `F4.4` | Medium (Lighthouse CLS) | Small frontend layout-shift bug | RTL scrollbar appearance on `html` shifted desktop Home horizontally (`CLS 0.287`), and short loading skeletons caused large downward shifts on mobile Home (`CLS 0.718`–`0.765`) and Evidence (`CLS 0.440`–`0.466`), dragging desktop Performance below `85` (`80` Home, `75` Evidence). | **FIXED (red -> green proven):** `e2e/perfHealth.spec.ts` Test #2 failed BEFORE fix (`CLS 0.765`); added `scrollbar-gutter: stable` on `html` and realistic loading-panel `min-height` reserves (`.home-status-col`, `.evidence-detail-slot`, `.rain-section`) with zero loaded visual change. Re-run passed (`CLS 0.000` on Home desktop/mobile & Evidence desktop/mobile; desktop Perf rose to **`93`** on `/` and **`93`** on `/evidence`). |
| `BUG-06` | `F4.4` | Medium (Lighthouse Perf / bundle) | Small frontend bundle bug | Monolithic `528.4 kB` JS bundle eagerly loaded Leaflet (`149.7 kB`) + all 5 routes synchronously even on non-map routes (`/eta`, `/about`), causing mobile FCP `> 3.1s` and Rollup `>500 kB` chunk warning. | **FIXED (red -> green proven):** `e2e/perfHealth.spec.ts` Test #3 failed BEFORE fix (`528,421 B` JS on `/eta`, expected `< 400,000 B`); moved `leaflet.css` into `RiverMap.tsx`, lazy-loaded `EvidencePage`, `ReplayPage`, and `RiverMap` inside `HomePage`/`ReplayPage`, and split `vendor-react`/`vendor-leaflet` in `web/vite.config.ts`. Build warning cleared (`index` `41.2 kB`); non-map routes load `0 B` Leaflet and mobile Perf on `/about`, `/eta`, `/replay` rose to **`87–88` (`>= 85`)**. |
| `ENV-01` | `F4.4` | Environment block (open) | Host OS dependency missing | Playwright **WebKit** failed to launch on this Linux host because system library `libavif16` is absent (`sudo apt-get install libavif16` required). | **NOT RUN / BLOCKED ON HOST:** Recorded honestly as `not run (blocked: missing host libavif16)`. Zero root/host changes attempted per sandbox rules. Owner can run `sudo apt-get install libavif16 && cd web && npx playwright test e2e/e2e.spec.ts --project=webkit` locally or on GitHub Ubuntu runners. |
| `PERF-01` | `F4.4` | Architectural trade-off (open) | Backend native 10 m PNG size (`ADR-017`) | On simulated slow-4G mobile (`1.6 Mbps`, `4×` CPU slowdown), Lighthouse Performance on map routes `/` (`65`–`78`) and `/evidence` (`57`) is below `85` because the backend's mandatory native 10 m lossless PNG (`907.7 KB`, `67.3–69.5%` of total transfer weight per `ADR-017`) dominates mobile LCP (`4.1s`–`9.0s`). | **DOCUMENTED SEPARATELY (`FRONTEND_PRD.md` §10):** App shell without the `907.7 KB` map PNG scores **`87–88` mobile** and **`99–100` desktop** (all `>= 85`), and ALL `5` desktop routes score **`93–100`** (`>= 85`) even with the `907.7 KB` PNG. Reducing PNG bytes requires a backend format change (`WebP`/compression) which is out of scope (`ADR-017`, zero backend changes). |

*(Additional failures discovered in `F4.2`–`F4.6` will be appended to this table first before any fix is applied.)*

---

## 1. Pre-F4 Confirmation (F3.1–F3.4 + Real Local API Preflight)

| Check | Command | Real Result | Pass / Fail |
|---|---|---|---|
| `develop` synced with `origin/main` | `git switch develop && git fetch origin && git merge --ff-only origin/main` | Fast-forwarded cleanly to `480091b` (`PR #18` merged `2027-01-02T05:05:38Z`) | **PASS** |
| `F3.1`–`F3.4` checked off in `docs/FRONTEND_TASKS.md` | Inspected `docs/FRONTEND_TASKS.md` lines 20–25 | `F3.1`, `F3.2`, `F3.3`, `F3.4` all `[x]` | **PASS** |
| Local API preflight (`10` routes on `data/tpw.db`) | `TPW_PREVIEW_CACHE_DIR="$(mktemp -d)" .venv/bin/uvicorn tpw.api.app:app` + `curl` on `/health`, `/status`, `/observations?limit=5`, `/observations/S2C_38SMB_20260405_0_L2A`, `/preview?format=json`, `/preview`, `/geometry/river`, `/rain`, `/replay/april-2026`, `/eta` | `HTTP 200` on all `10/10` routes; preview PNG `892,106 B`; `PREFLIGHT_LOCAL_API=OK` | **PASS** |
| Scheduled daily runs (`T5.4`) | `gh run list --workflow daily-pipeline.yml --limit 5` | `2` passing manual (`workflow_dispatch`) runs (`53187585411`, `53222960045`); `0/3` unattended scheduled runs (first due `2027-01-02 15:17 UTC`) | **INFO** (`IN PROGRESS`) |

---

## 2. F4.1 — End-to-End Tests (Playwright)

- **Suite file:** `web/e2e/e2e.spec.ts` (helpers/fixtures in `web/e2e/fixtures.ts`, config in `web/playwright.config.ts`).
- **Interaction rule:** Every UI control click uses accessible role and name (`getByRole('link'|'button'|'gridcell', { name: ... })`) rather than loose text selectors.
- **Dev dependencies recorded in `ADR-025`:** `@playwright/test@1.66.1` (`Apache-2.0`), `@axe-core/playwright@4.13.0` (`MPL-2.0`); `cd web && npm audit --omit=optional` -> `found 0 vulnerabilities`.
- **Environment note:** Sandbox `HTTP_PROXY`/`HTTPS_PROXY` intercepted `127.0.0.1`, so Playwright runs unset proxy env vars and export `NO_PROXY="127.0.0.1,localhost"`.

### Checks & Real Outputs (`F4.1`)

| Check | Command | Real Result | Pass / Fail |
|---|---|---|---|
| Web lint | `cd web && npm run lint` (`eslint . --max-warnings=0`) | Exit `0`, `0` errors, `0` warnings | **PASS** |
| Web typecheck | `cd web && npm run typecheck` (`tsc -b --noEmit`) | Exit `0` | **PASS** |
| Web unit tests | `cd web && npm run test` (`vitest run`) | `14 passed (14)`, `65 passed (65)` in `36.52s` | **PASS** |
| Web production build | `cd web && npm run build` (`tsc -b && vite build`) | Exit `0` (`dist/assets/index-*.js` `528.42 kB` raw / `155.44 kB` gzip; Rollup `>500 kB` info warning noted for `F4.4`) | **PASS** |
| Pre-fix E2E run (reproducing `BUG-01`) | `PW_PREVIEW_PORT=4175 VITE_DEV_PROXY_TARGET=http://127.0.0.1:8015 npx playwright test e2e/e2e.spec.ts --project=chromium` (before `RiverMap.tsx` fix) | Test #1 failed with uncaught page error: `Cannot read properties of undefined (reading '_leaflet_pos')` | **FAIL (reproduced `BUG-01`)** |
| Post-fix E2E run (Chromium, production `vite preview` + live local `uvicorn`) | `unset HTTP_PROXY HTTPS_PROXY http_proxy https_proxy ALL_PROXY all_proxy && export NO_PROXY="127.0.0.1,localhost" && cd web && PW_PREVIEW_PORT=4175 VITE_DEV_PROXY_TARGET=http://127.0.0.1:8015 npx playwright test e2e/e2e.spec.ts --project=chromium --reporter=list` | **`9 passed (25.5s)`**, `0` failures, `0` console/page errors | **PASS** |

### E2E Scenarios Verified (`9/9` Passing)
1. Navigation across all `5` primary routes (`/`, `/evidence`, `/replay`, `/eta`, `/about`) on desktop rail (`1440px`) and mobile menu (`390px`) with zero console or page errors.
2. Live Home real 10 m Sentinel-2 satellite map (`naturalWidth === 609`, `0` third-party tiles), zoom in/out, reset, corridor toggle (`aria-pressed`), and keyboard pan/zoom (`ArrowLeft`, `+`, `0`).
3. All Home operational states: `CHECK_NOW` active (arrival windows shown), `CHECK_NOW` expired (arrival windows hidden), `WATCH` (no arrival windows), `NORMAL` (mandatory `"هذا لا يعني أن الماء آمن."`, no arrival windows), combined `WATCH + STALE` (`FE-04`), and `NORMAL` with rain data unavailable (`FE-03`, never `0.0 ملم`).
4. API down (`HTTP 503` on `/api/v1/status`): renders Arabic error panel (never `NORMAL`), recovers cleanly when clicking `إعادة المحاولة` by role & name.
5. Preview PNG `HTTP 503` failure: renders map Arabic error alert, clicking map `إعادة المحاولة` sends fresh `?retry=1` request and loads the `609 px` satellite PNG.
6. Slow-wake loading state (`4.4s` delayed `/status`): never shows `NORMAL`, displays cold-start notice after `3s`, recovers cleanly; offline banner (`FE-11`) toggles cleanly via browser offline mode without SW caching.
7. April 2026 Replay (`/replay`): steps chronologically day by day from first (`2026-04-01`, `السابق` disabled) to last (`2026-04-30`, `التالي` disabled), verifies `Apr 5` (`CHECK_NOW` + `الصويرة`), `Apr 12` (`SKIP_CLOUD_SCL`), `Apr 14` (`WATCH`), `Apr 21` (`NORMAL` + non-safety sentence), `Apr 22` (`CHECK_NOW`), `Apr 30` (`SKIP_GLINT_ASYMMETRIC`), confirms `0` preview PNGs fetched while stepping and `1` fetched on explicit opt-in preview button click, plus synthetic `STALE` vs missing calendar day (`Q-06`).
8. Evidence (`/evidence`): view-only preview PNG fetch (`1` preview on open, `2` after clicking `2026-04-05`), rain chart renders `7` hatched missing trailing days (`data-rain-status="missing"`) without zero-filling, date/validity filters & pagination, and empty archive state (`FE-12`).
9. Direct URL refresh (`page.reload()`) on all `5` routes + scene permalink (`/evidence/S2C_38SMB_20260405_0_L2A`) and Arabic `404` on unknown routes (`/unknown-route-check`) and unknown scene IDs (`/evidence/NON_EXISTENT_SCENE_999`).

---

## 3. F4.2 — Accessibility (axe, Keyboard, Focus Order, 200% Zoom, Reduced Motion)

- **Suite file:** `web/e2e/a11y.spec.ts` using `@axe-core/playwright@4.13.0` with WCAG 2.2 AA rule tags `['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']`.
- **`17` screen/state views audited by `axe`:** `home-live-stale-1440`, `home-live-stale-390`, `home-live-mobile-menu-open-390`, `home-check-now-active`, `home-watch`, `home-normal`, `home-api-error`, `evidence-live-latest`, `evidence-apr05-valid`, `evidence-apr12-rejected`, `evidence-empty`, `replay-apr01`, `replay-apr05-with-map`, `replay-apr12-rejected`, `eta-live`, `about-live`, `not-found-404`.

### Checks & Real Outputs (`F4.2`)

| Check | Command | Real Result | Pass / Fail |
|---|---|---|---|
| Pre-fix `F4.2` accessibility baseline | `PW_PREVIEW_PORT=4175 VITE_DEV_PROXY_TARGET=http://127.0.0.1:8015 npx playwright test e2e/a11y.spec.ts --project=chromium --reporter=list` | `2 passed, 2 failed`: Test #1 caught `BUG-02` (`nested-interactive` on `.rain-chart-svg` in 3 Evidence views; `0` violations across other 14 views); Test #3 caught `BUG-03` (`bodyFontPx = 15` at 200% text scaling) | **FAIL (reproduced `BUG-02` & `BUG-03`)** |
| Web lint, typecheck, unit tests, build (post-fix) | `cd web && npm run lint && npm run typecheck && npm run test && npm run build` | `eslint` clean; `tsc -b --noEmit` exit `0`; Vitest `14 passed (14)`, `65 passed (65)`; `vite build` exit `0` | **PASS** |
| Post-fix `F4.2` accessibility suite (Chromium, production `vite preview` + live local `uvicorn`) | `unset HTTP_PROXY HTTPS_PROXY http_proxy https_proxy ALL_PROXY all_proxy && export NO_PROXY="127.0.0.1,localhost" && cd web && PW_PREVIEW_PORT=4175 VITE_DEV_PROXY_TARGET=http://127.0.0.1:8015 npx playwright test e2e/a11y.spec.ts --project=chromium --reporter=list` | **`4 passed (32.8s)`**: `0` critical / `0` serious / `0` moderate / `0` minor `axe` violations across all `17` views; keyboard-only pass + skip link + focus order + visible focus rings + zero keyboard traps + mobile Escape focus return passed; `720px` (200% zoom) and `200%` text scaling (`bodyFontPx >= 28px`) passed with `0` horizontal overflow on all `5` routes; `prefers-reduced-motion: reduce` (`--motion-duration: 0ms`, `transitionDuration` `0s`) passed | **PASS** |

---

## 4. F4.3 — Responsive Screenshots (`360`, `390`, `1440 px`), Design Diff, & River Corridor Alignment

- **Suite file:** `web/e2e/responsive.spec.ts` (asserts `scrollWidth <= clientWidth + 1` across all `5` `FRONTEND_PRD.md` §10 widths `360`, `390`, `768`, `1024`, `1440 px`, captures `52` PNGs at `360`, `390`, and `1440 px` to local review artifact dir when `F4_SCREENSHOT_DIR` is set, and runs automated + visual river corridor alignment checks on `4` real Sentinel-2 previews).

### Checks & Real Outputs (`F4.3`)

| Check | Command | Real Result | Pass / Fail |
|---|---|---|---|
| Responsive zero-overflow (`360`/`390`/`768`/`1024`/`1440 px`), screenshot capture (`52` PNGs), & corridor bounds check | `unset HTTP_PROXY HTTPS_PROXY http_proxy https_proxy ALL_PROXY all_proxy && export NO_PROXY="127.0.0.1,localhost" && cd web && F4_SCREENSHOT_DIR="<artifact>/screenshots_f4" PW_PREVIEW_PORT=4175 VITE_DEV_PROXY_TARGET=http://127.0.0.1:8015 npx playwright test e2e/responsive.spec.ts --project=chromium --reporter=list` | **`3 passed (34.5s)`**, `52` PNGs captured, **`0` horizontal overflow** on every screen/state across all `5` widths, **`0` console/page errors** | **PASS** |
| River corridor alignment on real Sentinel-2 10 m previews (`2026-12-23`, `2026-04-05`, `2026-04-14`, `2026-04-22`) | Automated DOM geometry bounds check + visual side-by-side inspection of `corridor_align_*_{on,off}.png` | All `3` `/api/v1/geometry/river` features (upstream polygon `#385B6E`, downstream polygon `#0B4F5C`, confluence point) lie strictly inside the `609×718` preview image bounds and align tightly with the real Tigris channel banks on all `4` scenes (including the dark `2026-04-05` plume filling the downstream polygon) | **PASS** |

### Complete List of Differences vs `design/screens/` & `design/DESIGN.md`

All `design/DESIGN.md` visual tokens (palette, `IBM Plex Sans Arabic`, `8 px` grid, flat `1 px` borders, zero shadows/gradients/decorative cards, right-side navigation rail, split Home, calm reading layout) are preserved. Every difference from the older Stitch exports in `design/screens/` is listed below:

| Screen / Area | Difference vs `design/screens/` | Reason / Authority | Design Approval Needed? |
|---|---|---|---|
| **Home** (`RiverMap*.png`) | Removed `صورة فضائية \| بيانات الأمطار` layer toggle on map. | `C-01`, `ADR-015 #4`, `FRONTEND_PRD.md` §3 (rain map layer explicitly out of scope). | No (mandated by PRD/ADR) |
| **Home** (`RiverMap*.png`) | Replaced `بيانات تاريخية: نيسان 2026` badge with live `تاريخ التقييم التشغيلي`, `آخر تحديث للبيانات`, and scene age pill. | `C-02`, `ADR-015 #8`, `FRONTEND_PRD.md` §4 (Home is current operational state only). | No |
| **Home** (`RiverMap*.png`) | Replaced shortened status prose with full unchanged backend `advisory` under `"الإرشاد الموجه للمربي"`, full `disclaimer_ar`, and mandatory `"هذا لا يعني أن الماء آمن."` on `NORMAL`. | `C-03`, `C-04`, `ADR-015 #2/#9`, `FRONTEND_PRD.md` §6. | No |
| **Home** (`RiverMap*.png`) | Added downstream arrival-window list on `CHECK_NOW` (active non-expired only), hidden in all other states/expired. | `C-05`, `ADR-015 #5`, `FRONTEND_PRD.md` §5. | No |
| **Home** (`RiverMap*.png`) | Replaced static dashed placeholder & disabled `+`/`-` with interactive Leaflet map over native 10 m PNG + `/geometry/river` + `إعادة الضبط` reset + `ممر النهر` toggle + scene date pill + legend. | `C-06`, `ADR-017`, `FRONTEND_PRD.md` §8. | No |
| **Home** (`RiverMap*.png`) | Omitted decorative row icons beside Home key-value rows (kept clean flat key/value table) and added missing states absent from Stitch (`WATCH+STALE`, rain unavailable, loading/slow-wake, API error, map error, offline banner). | `FE-01`–`FE-04`, `FE-11`, `reports/frontend_audit.md` §6. | No (minor simplification; zero design conflict) |
| **Evidence** (`Evidence*.png`) | Replaced static image/chart boxes with live `RiverMap` (view-only fetch), interactive SVG `HamrinRainChart` (hatched missing days, segmented 17d curve, day inspector, collapsible table), neutral non-red width gauge (`Q-02`), full optical telemetry table, filterable archive date list (`1,001` scenes, `Q-03`), and live rejected-scenes table (`140` scenes). | `C-06`, `C-07`, `Q-01`–`Q-03`, `ADR-015 #7`, `FRONTEND_PRD.md` §4. | No |
| **April Replay** (`AprilReplay*.png`) | Removed `تشغيل` autoplay button and wrap-around stepping; clamped `السابق`/`التالي` at `2026-04-01` & `2026-04-30`; kept carried `CHECK_NOW` primary on `Apr 12`/`Apr 30` with small rejected corner icon; separated `STALE` from missing calendar day (`Q-06`) with unified solid/dashed borders across desktop & mobile; added full unchanged advisory, `CHECK_NOW` arrival windows, Evidence links, and lazy opt-in map toggle. | `C-08`, `C-09`, `C-10`, `ADR-015 #6`, `FRONTEND_PRD.md` §4–§5. | No |
| **Arrival Time** (`Latency*.png`) | Added verbatim backend `disclaimer_ar`, bordered table container with `#EAF2F4` header tint, and `<bdi dir="ltr">` hour ranges (`17.5–29.2 ساعة`, fixing the reversed RTL BiDi display `29.2 - 17.5` present in `Latency.png`). | `FE-13`, `FRONTEND_PRD.md` §4 & §6 (correct LTR numeric direction). | No (BiDi bug fix) |
| **About** (`About*.png`) | Added mandatory disclosures (single April 2026 event, 5-round AI consensus details `57/220` uncertain & `69.5%` consistency, April 2026 replay disclosure, v1 website without alerts), non-blocking live `/api/v1/health` summary strip, full verified `T5.3` (`2018–2026`) metrics table citing dataset & period, and operational limits. | `C-11`, `ADR-016`, `FRONTEND_PRD.md` §4 & §6. | No |
| **Global Shell** | Self-hosted `IBM Plex Sans Arabic` (`@fontsource`, `ADR-023`) + inline SVG icons (`C-12`) instead of Tailwind/Google Fonts CDNs; verified across `5` widths (`360–1440 px`, `C-13`); added `404` (`FE-12`) and accessible mobile drawer (`FE-10`). | `C-12`, `C-13`, `ADR-022`, `ADR-023`. | No |

- **Unintended visual bugs or unapproved design changes found:** **None (`0`)**.

---

## 5. F4.4 — Performance (Lighthouse) & Cross-Browser Checks (Chromium, Firefox, WebKit)

### 5.1 Cross-Browser Playwright Verification

| Browser Engine | Command | Real Result | Pass / Fail |
|---|---|---|---|
| **Chromium** (`v1260`) | `unset HTTP_PROXY HTTPS_PROXY http_proxy https_proxy ALL_PROXY all_proxy && export NO_PROXY="127.0.0.1,localhost" && cd web && PW_PREVIEW_PORT=4175 VITE_DEV_PROXY_TARGET=http://127.0.0.1:8015 npx playwright test e2e/e2e.spec.ts e2e/perfHealth.spec.ts --project=chromium --reporter=list` | **`12/12` passed** (`9/9` E2E + `3/3` perfHealth; `0` console/page errors) | **PASS** |
| **Firefox** | `unset HTTP_PROXY HTTPS_PROXY http_proxy https_proxy ALL_PROXY all_proxy && export NO_PROXY="127.0.0.1,localhost" && cd web && PW_PREVIEW_PORT=4175 VITE_DEV_PROXY_TARGET=http://127.0.0.1:8015 npx playwright test e2e/e2e.spec.ts e2e/perfHealth.spec.ts --project=firefox --reporter=list` | **`12/12` passed** (`9/9` E2E + `3/3` perfHealth; `0` console/page errors) | **PASS** |
| **WebKit** (`v2413`) | `PW_PREVIEW_PORT=4175 VITE_DEV_PROXY_TARGET=http://127.0.0.1:8015 npx playwright test e2e/e2e.spec.ts --project=webkit --reporter=list` | Launch failed immediately (`0/9` executed): `Host system is missing dependencies to run browsers. Alternatively, use apt: sudo apt-get install libavif16` | **NOT RUN (blocked on host: missing `libavif16`)** |

### 5.2 Lighthouse `12.8.2` on Production Build (`vite preview` + Live Local `uvicorn`)

- **Command pattern:** `lighthouse "http://127.0.0.1:4176<route>" --no-enable-error-reporting --chrome-path="/usr/bin/google-chrome" --chrome-flags="--headless=new --no-sandbox --disable-gpu --no-proxy-server" --only-categories=performance,accessibility,best-practices --output=json [--preset=desktop]` (steady-state warmed preview cache; proxy unset).
- **Pre-fix baseline vs Post-fix (`BUG-04` favicon, `BUG-05` CLS, `BUG-06` code-splitting):**
  - Pre-fix `e2e/perfHealth.spec.ts` -> **`3/3` FAILED** (`0` favicon link, `0.765` mobile Home CLS, `528,421 B` JS on `/eta`).
  - Post-fix `e2e/perfHealth.spec.ts` -> **`3/3` PASSED** on both Chromium and Firefox (`0` Rollup chunk warnings; `index` `41.17 kB` / `11.51 kB` gzip; `vendor-leaflet` `149.66 kB` + `15.61 kB` CSS excluded from `/eta`, `/about`, `404`, and initial `/replay`).

#### Post-Fix Production Lighthouse Scores (Map Image Cost Reported Separately per `FRONTEND_PRD.md` §10)

| Route & Preset | Perf (target `>=85`) | A11y (target `>=95`) | Best Practices (target `>=95`) | FCP (ms) | LCP (ms) | TBT (ms) | CLS | Total Transfer (KB) | Native 10 m Map PNG (KB / %) | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `/` Home — **Desktop** | **93** | **100** | **96** | 679 | 1653 | 2 | 0.000 | 1306.8 | 907.7 (`69.5%`) | **PASS** (all targets met) |
| `/evidence` — **Desktop** | **93** | **100** | **96** | 636 | 1729 | 6 | 0.000 | 1348.0 | 907.7 (`67.3%`) | **PASS** (all targets met) |
| `/replay` — **Desktop** | **99** | **100** | **100** | 603 | 912 | 24 | 0.000 | 506.6 | 0.0 (`0%`) | **PASS** (all targets met) |
| `/eta` — **Desktop** | **100** | **100** | **100** | 563 | 663 | 0 | 0.000 | 279.0 | 0.0 (`0%`) | **PASS** (all targets met) |
| `/about` — **Desktop** | **100** | **100** | **100** | 601 | 719 | 24 | 0.020 | 277.9 | 0.0 (`0%`) | **PASS** (all targets met) |
| `/replay` — **Mobile (4G)** | **88** | **100** | **100** | 2491 | 3106 | 161 | 0.000 | 506.6 | 0.0 (`0%`) | **PASS** (all targets met) |
| `/about` — **Mobile (4G)** | **88** | **100** | **100** | 2653 | 2878 | 188 | 0.050 | 277.9 | 0.0 (`0%`) | **PASS** (all targets met) |
| `/eta` — **Mobile (4G)** | **87** | **100** | **100** | 2720 | 2887 | 214 | 0.001 | 279.0 | 0.0 (`0%`) | **PASS** (all targets met) |
| `/` Home — **Mobile (4G)** | **65** (`78` lazy-Home run) | **100** | **96** | 2971 | 4061 | 671 | 0.000 | 1306.8 | 907.7 (`69.5%`) | **A11y/BP PASS; Mobile Perf `<85` due to 908 KB map PNG (`PERF-01`)** |
| `/evidence` — **Mobile (4G)** | **57** | **100** | **96** | 2799 | 8971 | 512 | 0.000 | 1348.0 | 907.7 (`67.3%`) | **A11y/BP PASS; Mobile Perf `<85` due to 908 KB map PNG LCP (`PERF-01`)** |

- **Notes on the two remaining non-100 Lighthouse items:**
  1. **Map PNG transfer weight (`PERF-01`):** On `/` and `/evidence`, the backend's native 10 m lossless PNG (`609×718`, `907.7 KB` per `ADR-017`) represents `67.3–69.5%` of total page bytes and directly causes simulated slow-4G (`1.6 Mbps`) mobile LCP of `4.1s–9.0s`. Excluding the native satellite PNG, the application shell alone is `278–507 KB` (including all 8 self-hosted `.woff2` font files) and achieves **`87–88` Mobile Perf** and **`99–100` Desktop Perf**.
  2. **Best Practices `96` (not `100`) on map routes:** Only one non-critical audit triggers on `/` and `/evidence` — `image-aspect-ratio` (`displayed 535×640 = 0.84` vs `actual 609×718 = 0.85`, a `1.4%` difference from Web Mercator `EPSG:3857` bounding-box projection inside Leaflet `L.imageOverlay`). Preserving exact geographic bounds is mandatory for the sub-pixel river corridor alignment verified in `F4.3`.

---

## 6. F4.5 — Truth Audit & `FRONTEND_PRD.md` §6 Line-by-Line Audit

### 6.1 Automated Source Audit Across All `23` Frontend Files (`web/src/{pages,components,utils}/`)

| Check | Command | Real Result | Pass / Fail |
|---|---|---|---|
| Automated regex audit for Eastern Arabic digits (`٠-٩`), `"false alarm"` / `"إنذار كاذب"`, Telegram/Firebase references, water-safety claims, fish-death/toxicity claims, cage-heading claims, and alert mentions across all `23` frontend files | `python3` regex audit over `web/src/{pages/*.tsx,components/*.tsx,utils/*.ts}` | `0` Eastern Arabic digits; `0` `"false alarm"`/`"إنذار كاذب"` hits; `0` Telegram/Firebase hits; all `22` water-safety hits are strict negations (`"هذا لا يعني أن الماء آمن."`, `"لا تعتمد على غياب التحديث كدليل أمان"`, `"لا يعني غياب الأدلة أن مياه النهر آمنة"`); all `5` fish-death/toxicity/lab hits are explicit `"ما لا يفعله هذا المؤشر"` disclaimers; `1` heading hit is explicit negation (`"ولا تعني أن البقعة متجهة بالضرورة إلى موقع محدد"`); both alert hits explicitly state v1 website sends no alerts | **PASS** |
| Automated number cross-check of `AboutPage.tsx` against `reports/final_evaluation_ar.md`, `reports/labels_summary.md`, `reports/g2_rules_evaluation.md`, and `backend/src/tpw/config.py` | `python3` token cross-check + `grep` verification on `Mode A/B` & `N=150`/`N=200` | `ALL_MATCHED` across all `3` files (`100%` exact parity on every number, date range, threshold, and ratio) | **PASS** |

### 6.2 `FRONTEND_PRD.md` §6 Content Rules — Line-by-Line Verification

| `FRONTEND_PRD.md` §6 Rule | Where Verified in Code & Live DOM | Result |
|---|---|---|
| **Line 44:** Arabic, RTL. Western digits. Dates display in the correct order inside RTL text. | `web/index.html` (`lang="ar" dir="rtl"`); `global.css` (`html { direction: rtl }`, `.ltr-inline { direction: ltr; unicode-bidi: isolate }`); `AdvisoryBlock.tsx` (`isolateIsoDates` wraps embedded `YYYY-MM-DD[ HH:MM]` in `<bdi dir="ltr">`); `format.ts` uses Western digits `0-9` (`0` Eastern Arabic digits across all `23` files). | **PASS** |
| **Line 45:** Farmer advisory text is shown **unchanged**, as returned by the backend, under a heading that says it is addressed to the farmer. | `AdvisoryBlock.tsx` renders verbatim `advisory.title_ar`, `reason_ar`, `field_check_ar`, `last_valid_image_ar`, `disclaimer_ar` under `advisory_heading_ar` (`"الإرشاد الموجه للمربي"`), verified in unit tests (`sharedComponents.test.tsx`, `homeStatus.test.tsx`, `replay.test.tsx`) and live data check (`F4.6`). | **PASS** |
| **Line 46:** State is shown by icon and text, never color alone. | `StateBadge.tsx` + `statePresentation.ts` pair distinct SVG icons (`warning`, `visibility`, `check_circle`, `cloud_off`) + Arabic labels on every state (`CHECK_NOW`, `WATCH`, `NORMAL`, `STALE`), and Replay adds `help_circle` (`لا بيانات`) + solid/dashed borders + corner rejected icon. | **PASS** |
| **Line 47:** Never write `"false alarm"` for a non-event period. Never write that water is safe. | `0` hits for `false alarm` / `إنذار كاذب` / `إنذارات كاذبة`. `AboutPage.tsx:289–298` writes `"7 فترات خارج نيسان (0.78 فترة/سنة) ... بعض الفترات السبع تُظهر بقعاً داكنة دون توثيق مختبري"`. `NORMAL` always displays `"هذا لا يعني أن الماء آمن."` (`AdvisoryBlock.tsx:58`), and empty/error/loading/rain-missing/expired-ETA notices all explicitly state absence of data/alert does not mean water is safe. | **PASS** |
| **Line 48:** No claim that the plume is heading to cages. No invented data. | `EtaPage.tsx:50–51` explicitly states `"ولا تعني أن البقعة متجهة بالضرورة إلى موقع محدد."`; `HomeArrivalWindows.tsx` renders verbatim backend `disclaimer_ar`; all telemetry comes strictly from `/api/v1/*` with zero mock fallback in production code. | **PASS** |
| **Line 49:** About page states: labels were produced by AI and are not ground truth; only one documented event (April 2026); the April 2026 view is a replay. | `AboutPage.tsx:161–204` states all three explicitly (`حدثاً موثقاً واحداً فقط (نيسان 2026)`, `تصنيفات التقييم البصري بواسطة الذكاء الاصطناعي (إجماع 5 جولات: ai_consensus_5round) وليست حقيقة ميدانية أو مختبرية أو تسميات بشرية نهائية`, `صفحة «إعادة نيسان 2026» هي إعادة تشغيل تاريخية سببية لبيانات ماضية وليست حالة النهر الحالية`) plus v1 no-alerts disclosure (`lines 75–77, 347`). | **PASS** |
| **Line 50:** Every metric shown must come from the repo reports, with its dataset and period. | Every row in `AboutPage.tsx:215–326` cites exact value, dataset, and period traced verbatim to `reports/final_evaluation_ar.md`, `reports/labels_summary.md`, and `reports/g2_rules_evaluation.md` (see table §6.3 below). | **PASS** |

### 6.3 Visible Text & Number Traceability Matrix (Every Screen)

| Screen / Component | Visible Claim / Number / Text | Authoritative Source | Status |
|---|---|---|---|
| **Home** (`HomeStatusColumn`, `StateBadge`, `SceneDateAge`) | State label, scene Baghdad timestamp & age (`image_age_days`), `plume_width_fraction`, `rain_peak_17d_in_prior_14d_mm`, `as_of_date`, `last_updated_at`, stale-during-watch warning (`7 أيام`), rain-unavailable reason & latest rain date | Live `GET /api/v1/status` (`docs/openapi.json`), `STALE_AFTER_DAYS = 7` (`backend/src/tpw/config.py`) | **VERIFIED** |
| **Home & Replay** (`AdvisoryBlock`) | Heading `"الإرشاد الموجه للمربي"`, `title_ar`, `reason_ar`, `field_check_ar`, `last_valid_image_ar`, `disclaimer_ar`, `non_safety_note_ar` (`"هذا لا يعني أن الماء آمن."`) | Unchanged backend `backend/src/tpw/rules/advisory.py` via `/api/v1/status` & `/api/v1/replay/april-2026` (`ADR-014`, `ADR-015 #2/#9`) | **VERIFIED** |
| **Home & Replay** (`HomeArrivalWindows`) | `disclaimer_ar`, station names (`الصويرة`–`الكوت`), `min_hours–max_hours`, Baghdad arrival windows, expiry non-safety notice | Live `status.eta` / `day.eta` (`GET /api/v1/status`, `/api/v1/replay/april-2026`) | **VERIFIED** |
| **Map** (`RiverMap`) | Native `10 m` `Sentinel-2` true-color preview, scene date pill, static upstream/downstream Tigris corridors, caption `"دون خرائط خارجية ودون رسم حدود البقعة"` | `GET /api/v1/observations/{id}/preview` + `/preview?format=json` + `/geometry/river` (`ADR-017`) | **VERIFIED** |
| **Evidence** (`EvidenceSceneDetail`, `EvidencePage`) | Scene ID, satellite/orbit, `cloud_pct`, `plume_width_fraction` vs `plume_width_threshold` (`50%` neutral optical threshold), `dn_over_up`, `darkening_pct`, `ndti_shift`, `b1_rain_alert`, `feature_version`/`model_run_id`, rejection code & `reject_reason_ar`, archive counts (`1,001` total / `140` rejected) | Live `GET /api/v1/observations` & `/api/v1/observations/{id}` (`Q-02`, `Q-03`) | **VERIFIED** |
| **Evidence Rain Chart** (`HamrinRainChart`) | Daily `mm`, `rolling_17d_mm`, `100 ملم` threshold, `17` days / `14` days, Hamrin coordinates (`34.12°N, 44.97°E`), missing calendar days visibly hatched (`غير متوفرة — ليست 0 ملم`), `ADR-014` `>=80%` / `<=2d` unavailability & sticky-active caveats | Live `GET /api/v1/rain` + `ADR-014` (`docs/decisions.md:120,132`) | **VERIFIED** |
| **Replay** (`ReplayPage`) | `"سجل تاريخي: نيسان 2026"`, `"بيانات تاريخية ماضية وليست حالة النهر اليوم"`, causal `model_run_id`, day-by-day `state`, `day_observation_kind`, `same_day_scene` rejection code & Arabic reason, `eta`, unchanged `advisory` | Live `GET /api/v1/replay/april-2026` (`ADR-015 #6`) | **VERIFIED** |
| **Arrival Time** (`EtaPage`) | Verbatim `disclaimer_ar`, hours-only non-claim clarification, stations `الصويرة` (`17.5–29.2`) to `الكوت` (`60.7–101.1`) in hours only | Live `GET /api/v1/eta` (empty query params; `ADR-015 #5`, `FE-13`) | **VERIFIED** |
| **About** (`AboutPage`) | Method (`SCL`, `Hedley SWIR16`, `M1 IsolationForest`, `>=50%`, `<7d`, `>=100 mm / 17d / 14d`), sources (`Sentinel-2 L2A 10 m`, `Open-Meteo CC BY 4.0 · 34.12°N, 44.97°E`), live `/api/v1/health` counts, disclosures (`April 2026` single event, `ai_consensus_5round`, `57/220` = `25.9%` uncertain, `278/400` = `69.5%` cross-round consistency, replay notice, v1 no alerts), metrics (`1,001` / `861` `2018-01-02..2026-12-23`, `3,282` / `0` gaps `2018-01-01..2026-12-26`, `200` unique / `19 wide` / `21 invalid` / `220` chips, Option A `23` alerts / `5` valid Apr 2026 / `7` periods outside Apr 2026 = `0.78/yr` / `15/19 wide` / `0/21 invalid` / Mode A `0.682/0.789` `N=150` / Mode B `0.652/0.789` `N=200`), limits (`2–5` day Sentinel-2 revisit, `17.5–29.2` to `60.7–101.1` h) | `reports/final_evaluation_ar.md` (lines `18, 20, 41, 58, 109–110`), `reports/labels_summary.md`, `reports/g2_rules_evaluation.md` (lines `40, 58`), `backend/src/tpw/config.py`, `docs/decisions.md` (`ADR-013`–`ADR-018`), live `GET /api/v1/health` | **VERIFIED** |
| **Loading / Slow-Wake / Offline / 404** (`ApiStatePanels`, `NotFoundPage`) | Neutral loading text (never `NORMAL`), `30–60` s free-hosting cold-wake notice, offline cached-timestamp warning, `404` explanation + link to Home | `ADR-018`, `ADR-023`, `reports/frontend_audit.md:81`, `FRONTEND_PRD.md` §4–§5 | **VERIFIED** |

---

## 7. F4.6 — Real Local API vs Rendered UI Data Check (Zero Mocks)

- **Suite file:** `web/e2e/dataCheck.spec.ts` (fetches raw JSON directly from live local `uvicorn` on unmodified `data/tpw.db` and asserts exact DOM equality on `/replay`, `/evidence/:sceneId`, `/`, `/evidence`, and `/eta`).

### 7.1 Required Dates & Latest Scene Comparison Matrix

| Date / Target | Real `scene_id` | Live API Values (`data/tpw.db`) | Rendered UI Verification (`/replay`, `/evidence`, `/`, `/eta`) | Match |
|---|---|---|---|---|
| **`2026-04-04`** | `S2A_38SMB_20260404_0_L2A` | Replay `CHECK_NOW`; `valid=true`; `pw=1.0` (`100%`); `rain_peak=204.3 mm`; `eta.all_expired=false` (`5` active stations) | `/replay`: `فحص ميداني فوري`, `100%`, `204.3 ملم`, `5` active ETA stations (`الصويرة`–`الكوت`), verbatim `advisory.*`; `/evidence/S2A_38SMB_20260404_0_L2A`: exact `scene_id`, `100%`, `cloud`, `dn_over_up`, `darkening_pct` | **EXACT MATCH** |
| **`2026-04-05`** | `S2C_38SMB_20260405_0_L2A` | Replay `CHECK_NOW`; `valid=true`; `pw=0.9333` (`93%`); `rain_peak=204.3 mm`; `eta.all_expired=false` (`5` active stations) | `/replay`: `فحص ميداني فوري`, `93%`, `204.3 ملم`, `5` active ETA stations, verbatim `advisory.*`; `/evidence/S2C_38SMB_20260405_0_L2A`: exact `scene_id`, `93%`, `cloud`, `dn_over_up`, `darkening_pct` | **EXACT MATCH** |
| **`2026-04-14`** | `S2A_38SMB_20260414_0_L2A` | Replay `WATCH`; `valid=true`; `pw=0.4626` (`46%`); `rain_peak=190.3 mm`; `eta=null` | `/replay`: `حالة ترقّب`, `46%`, `190.3 ملم`, `0` arrival-window regions, verbatim `advisory.*`; `/evidence/S2A_38SMB_20260414_0_L2A`: exact `scene_id`, `46%`, `cloud`, `dn_over_up`, `darkening_pct` | **EXACT MATCH** |
| **`2026-04-22`** | `S2C_38SMB_20260422_0_L2A` | Replay `CHECK_NOW`; `valid=true`; `pw=0.5729` (`57%`); `rain_peak=88.4 mm`; `eta.all_expired=false` (`5` active stations) | `/replay`: `فحص ميداني فوري`, `57%`, `88.4 ملم`, `5` active ETA stations, verbatim `advisory.*`; `/evidence/S2C_38SMB_20260422_0_L2A`: exact `scene_id`, `57%`, `cloud`, `dn_over_up`, `darkening_pct` | **EXACT MATCH** |
| **`2026-04-30`** | `S2B_38SMB_20260430_0_L2A` (rejected pass; carries `2026-04-24` age `6d`) | Replay `CHECK_NOW` (`carried_with_rejected_scene`); `same_day_scene.valid=false` (`SKIP_GLINT_ASYMMETRIC`); carried `pw=0.5778` (`58%`); `rain_peak=49.0 mm`; `eta.all_expired=true` | `/replay`: `فحص ميداني فوري`, `58%`, `49.0 ملم`, `SKIP_GLINT_ASYMMETRIC` + verbatim Arabic rejection reason, expired ETA region (station list hidden), verbatim `advisory.*`; `/evidence/S2B_38SMB_20260430_0_L2A`: `SKIP_GLINT_ASYMMETRIC`, optical width `غير متوفرة` (never `0%`) | **EXACT MATCH** |
| **Latest scene (`2026-12-23`)** | `S2A_38SMB_20261223_1_L2A` | Live `/status` (`as_of_date=2027-01-02`): `STALE`, `pw=null`, `rain_data_available=false`; `/observations/S2A_38SMB_20261223_1_L2A`: `valid=true`, `pw=5%`, `dn_over_up=0.939`; `/eta`: `5` stations (`الصويرة`–`الكوت`) | `/`: `لا توجد صورة حديثة`, `2027-01-02`, `غير متوفرة` (never `0.0 ملم`), rain-unavailable callout, verbatim `advisory.*`; `/evidence`: `S2A_38SMB_20261223_1_L2A`, `5%`, `0.939`; `/eta`: verbatim `disclaimer_ar` + all `5` stations & hour ranges | **EXACT MATCH** |

---

## 8. Final Consolidated Verification Run (`F4.1`–`F4.6` on Final Code)

| Check | Exact Command | Real Result | Pass / Fail |
|---|---|---|---|
| OpenAPI TypeScript parity | `cd web && npm run check:api-types` | `OpenAPI TypeScript types are in sync with ../docs/openapi.json` | **PASS** |
| Web ESLint | `cd web && npm run lint` (`eslint . --max-warnings=0`) | Exit `0`, `0` errors, `0` warnings | **PASS** |
| Web TypeScript check | `cd web && npm run typecheck` (`tsc -b --noEmit`) | Exit `0` | **PASS** |
| Web Vitest unit & contract suite | `cd web && npm run test` (`vitest run`) | `14 passed (14)`, `65 passed (65)` | **PASS** |
| Web production build | `cd web && npm run build` (`tsc -b && vite build`) | Exit `0`, `0` Rollup chunk warnings | **PASS** |
| Full Playwright Chromium + Firefox suite (`a11y`, `dataCheck`, `e2e`, `perfHealth`, `responsive`) (`F5.1`) | `unset HTTP_PROXY HTTPS_PROXY http_proxy https_proxy ALL_PROXY all_proxy && export NO_PROXY="127.0.0.1,localhost" && cd web && PW_PREVIEW_PORT=4175 VITE_DEV_PROXY_TARGET=http://127.0.0.1:8015 npx playwright test --project=chromium --project=firefox --reporter=list` | **`42 passed (5.1m)`** (`21/21` Chromium + `21/21` Firefox; `0` failures, `0` console/page errors, `0` axe violations on both engines) | **PASS** |
| Playwright WebKit cross-browser suite | `cd web && npx playwright test e2e/e2e.spec.ts --project=webkit` | Launch failed on host OS (`missing libavif16`) | **NOT RUN (blocked on host)** |
| Web security audit (`F5.1`) | `cd web && npm audit --omit=optional` | `found 0 vulnerabilities` | **PASS** |
| Lighthouse `12.8.2` production audit (`5` routes × mobile + desktop) | `lighthouse "http://127.0.0.1:4176<route>" --no-enable-error-reporting --only-categories=performance,accessibility,best-practices [--preset=desktop]` | A11y **`100`** (all `10`); BP **`96–100`** (all `10`); Desktop Perf **`93–100`** (all `5`); Mobile Perf **`87–88`** non-map / `65` Home & `57` Evidence (`907.7 KB` native PNG cost reported separately per PRD §10) | **PASS desktop + non-map mobile; `PERF-01` noted on 4G map routes** |
| Backend Ruff lint | `.venv/bin/ruff check --config backend/pyproject.toml backend` | `All checks passed!` | **PASS** |
| Full backend `174`-test suite (`F5.1`) | `.venv/bin/pytest -c backend/pyproject.toml backend/tests --no-header --tb=short -q` | **`174 passed`** (`[100%]`, exit `0`; `47` upstream Starlette/rasterio deprecation warnings) | **PASS** |
| Zero backend / OpenAPI diff | `git diff --stat origin/main..HEAD -- backend/ docs/openapi.json` | Empty (`0` files changed) | **PASS** |
| Scheduled daily pipeline (`T5.4`) | `gh run list --workflow daily-pipeline.yml --limit 5` | `2` passing manual (`workflow_dispatch`) runs (`53187585411`, `53222960045`); **`0/3` unattended scheduled runs** so far (first scheduled trigger `2027-01-02 15:17 UTC`) | **INFO** (`IN PROGRESS`) |

---

## 9. Gate FG — 5-Minute Owner Manual Test List (`F5.4`)

**How to start locally (2 terminals, ~30 seconds):**
```bash
# Terminal 1 (from repo root):
uvicorn tpw.api.app:app --host 127.0.0.1 --port 8000

# Terminal 2:
cd web && npm run dev
```
Open `http://localhost:5173` in Chrome/Firefox (and resize to `390 px` mobile width in DevTools for mobile checks).

| Step | Time | What to Do | What You Should See (Pass Criterion) |
|---|---:|---|---|
| **1. Home & Map (`/`)** | `1 min` | Open `/`. Inspect the status banner, metrics, farmer advisory heading, and interactive satellite map. Click `+`, `-`, `إعادة الضبط`, and `ممر النهر`; then focus the map and press arrow keys / `+` / `0`. | Shows live local status (`لا توجد صورة حديثة` on `2026-12-23`), Baghdad timestamp + age, rain-unavailable callout (never `0.0 ملم`), unchanged advisory under `"الإرشاد الموجه للمربي"`, real 10 m Sentinel-2 image (no external map tiles, no plume outline, no rain toggle), and aligned river corridor polygons toggling cleanly. |
| **2. Evidence & Rain Chart (`/evidence`)** | `1 min` | Click `الأدلة`. Scroll to `أمطار حمرين`, inspect the hatched missing days (`2026-12-27..2027-01-02`), switch to `30 يوماً حتى تاريخ المشهد`, then click `2026-04-05` and `2026-04-12` (`SKIP_CLOUD_SCL`) in the archive list. | Only the opened scene's preview PNG loads; missing rain days look visibly hatched (`غير متوفرة — ليست 0 ملم`), never `0`; `2026-04-05` shows `93%` in neutral teal (not `CHECK_NOW` red); `2026-04-12` shows cloud rejection reason and `غير متوفرة` for plume width (never `0%`). |
| **3. April 2026 Replay (`/replay`)** | `1 min` | Click `إعادة نيسان 2026`. Verify `السابق` is disabled on `2026-04-01`; press `ArrowLeft` / `التالي` to step; click day `5` (`2026-04-05`), day `12` (`2026-04-12`), day `21` (`2026-04-21`), and day `30` (`2026-04-30`, `التالي` disabled). On day `5`, click `معاينة الصورة الفضائية المعتمدة لهذا اليوم`. | Historical banner clearly visible; day `5` shows `CHECK_NOW` + active arrival windows (`الصويرة`–`الكوت`) + dark plume map only after clicking preview button; day `12` & `30` keep carried `CHECK_NOW` alongside the rejected-image icon + reason; day `21` (`وضع اعتيادي`) shows `"هذا لا يعني أن الماء آمن."`. |
| **4. Arrival Time & About (`/eta`, `/about`)** | `1 min` | Click `زمن الوصول`, then `عن المشروع`. | `/eta` shows `الصويرة` (`17.5–29.2 ساعة`) to `الكوت` (`60.7–101.1 ساعة`) in **hours only** with uncalibrated disclaimer and zero arrival dates. `/about` discloses single event (`نيسان 2026`), 5-round AI labels (not ground truth), replay notice, v1 no-alerts scope, and verified `2018–2026` metrics without `"false alarm"`/`"إنذار كاذب"`. |
| **5. Mobile, Refresh, 404, & API-Down** | `1 min` | Resize to `390 px` (or `360 px`), open/close `القائمة` (press `Escape`), refresh `/evidence/S2C_38SMB_20260405_0_L2A`, visit `/does-not-exist`, and optionally stop Terminal 1 + refresh `/` then restart + click `إعادة المحاولة`. | Zero horizontal scroll on any page; mobile menu closes on `Escape`; direct URL refresh works; `/does-not-exist` renders Arabic `404` with working Home link; stopping the API shows Arabic error alert (never `وضع اعتيادي`) and recovers cleanly on Retry. |

### Open Items for Owner Sign-Off at Gate FG
1. **`ENV-01` (WebKit on host):** Playwright WebKit could not launch locally due to missing host `libavif16` (`not run` on this machine; Chromium `21/21` and Firefox `21/21` passed). Accept as-is or run on a machine/CI with `libavif16`?
2. **`PERF-01` (Mobile slow-4G native 10 m PNG):** Desktop Lighthouse passes all targets (`93–100` Perf, `100` A11y, `96–100` BP), and non-map mobile passes (`87–88` Perf). Mobile slow-4G on `/` (`65`) and `/evidence` (`57`) reflects the `907.7 KB` native 10 m lossless PNG (`ADR-017`, `0` backend changes). Keep lossless PNG per `ADR-017`?
3. **Gate FG decision:** Approve **Gate FG** (closing the Frontend phase and proceeding to Final Deployment after `ADR-019` Render pricing/bandwidth checks), or request changes first?
