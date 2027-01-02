# Tigris Plume Watch: Frontend tasks

Rules: work on `develop`; one commit per task; one PR to `main` per phase; stop after each PR and wait for the owner to merge. A task is done only when its "Done when" check passes and the result is written in `progress.md`.

## Phase F0: Audit (PR 1)
- [x] F0.1 Read all sources in PRD section 0. Run backend tests and the API locally. **Done when:** test count and OpenAPI file are recorded.
- [x] F0.2 Write `reports/frontend_audit.md`: endpoint per screen and state, API gaps, design vs PRD conflicts, missing states, mapping of FE-01..FE-13 to these tasks. **Done when:** every screen and state has a data source or is listed as a gap. If there are gaps, stop and ask.

## Phase F1: Foundation (PR 2)
- [x] F1.1 Scaffold `web/` with lint, type check, unit tests, build, and CI job. **Done when:** CI is green.
- [x] F1.2 Design tokens, self-hosted Arabic font with fallback (`ADR-023`), RTL layout, navigation, 404. **Done when:** matches `design/DESIGN.md` at 390 and 1440 px.
- [x] F1.3 Typed API client, loading/error/retry/slow-wake handling, fixtures copied from real API responses (clearly marked test data). **Done when:** contract tests pass.
- [x] F1.4 Shared components: state badge (icon + text), advisory block, scene date and age, formatting for dates and numbers. **Done when:** unit tests cover all four states.

## Phase F2: Home and map (PR 3)
- [x] F2.1 Status column for all four states, old image, rain unavailable. **Done when:** tests pass for each.
- [x] F2.2 Arrival window logic on Home. **Done when:** tests prove it shows only in Check now and not expired.
- [x] F2.3 Interactive map (PRD section 8) with failure state. **Done when:** zoom, pan, reset and keyboard work on desktop and mobile.

## Phase F3: Remaining screens (PR 4)
- [x] F3.1 Evidence: latest scene, date list, quality reasons.
- [x] F3.2 Rain chart with units, period and missing days visibly missing (not zero). If the API fills missing days with 0, report it.
- [x] F3.3 April 2026 replay: step, keyboard, rejected and missing days.
- [x] F3.4 Arrival time (hours only) and About.
**Done when:** each screen works with the real local API and has tests for its states.

## Phase F4: Verification (PR 5)
- [x] F4.1 End-to-end tests (Playwright): navigation, all states, API down, replay from first to last, direct URL refresh, 404.
- [x] F4.2 Accessibility: axe on every screen, keyboard only pass, focus order, 200% zoom, reduced motion.
- [x] F4.3 Screenshots at 390 and 1440 px for every screen and state; compare with `design/` and list every difference.
- [x] F4.4 Performance (Lighthouse) and browser checks (Chromium, Firefox, WebKit).
- [x] F4.5 Truth audit: every visible sentence and number traced to the API, an approved template or a repo report. Check PRD section 6 line by line.
- [x] F4.6 Data check: compare shown values with API responses for at least: 2026-04-04, 04-05, 04-14, 04-22, 04-30, and the latest scene.
**Done when:** `reports/frontend_qa.md` lists each check, how it was run, and pass/fail. Anything not run is written as "not run".

## Phase F5: Handover (PR 6)
- [x] F5.1 Fix all failures and re-run the full suite.
- [x] F5.2 `web/README.md`: run, test, build, environment variables, CORS needs, deploy notes (no deployment).
- [x] F5.3 Update `docs/tasks.md`, `progress.md`, `docs/journal.md`, `docs/decisions.md`.
- [x] F5.4 **Gate FG:** give the owner a 5-minute manual test list and screenshots, then wait for approval. *(Approved by owner 2027-01-02 per `ADR-027`; `ENV-01` and `PERF-01` accepted as known limitations.)*
