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

- **Status:** `not run` (pending task `F4.3`).

---

## 5. F4.4 — Performance (Lighthouse) & Cross-Browser Checks (Chromium, Firefox, WebKit)

- **Status:** `not run` (pending task `F4.4`).

---

## 6. F4.5 — Truth Audit & `FRONTEND_PRD.md` §6 Line-by-Line Audit

- **Status:** `not run` (pending task `F4.5`).

---

## 7. F4.6 — Real Local API vs Rendered UI Data Check

- **Status:** `not run` (pending task `F4.6`).
