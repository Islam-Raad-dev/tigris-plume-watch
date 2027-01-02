# Tasks: backend, data, AI

> **Frontend phase (CLOSED 2027-01-02, Gate FG APPROVED per `ADR-027`; started `ADR-022`, monorepo `ADR-023`, handover `ADR-026`):** Gate G3 (`T5.5`, `ADR-021`) passed and `PR #13` merged (`f0b2b5f`). All `12` in-scope frontend requirements (`FE-01`–`FE-08`, `FE-10`–`FE-13`; `FE-09` removed per `ADR-015 #12`) and Phase `F0`–`F5` deliverables in [FRONTEND_PRD.md](FRONTEND_PRD.md) and [FRONTEND_TASKS.md](FRONTEND_TASKS.md) are built in `web/` ([web/README.md](../web/README.md)), verified in [reports/frontend_qa.md](../reports/frontend_qa.md), and **approved by the owner at Gate FG (`ADR-027`, accepting `ENV-01` and `PERF-01` as known limitations)**; `PR #20` merged (`07f1df2`). Remaining work is strictly **Final Deployment** (postponed `T3.3` after `ADR-019` Render pricing check + static `web/dist/` deploy, awaiting separate owner go-ahead). `T5.4` continues accumulating in parallel on `main` (`0/3` scheduled runs yet; first due `2027-01-02 15:17 UTC`).

Day 1 = 2026-12-27. Status lives in `progress.md`, not here. Do tasks in order unless dependencies allow otherwise. `OWNER` = needs the human. References like P6 point to `PRD.md` sections. The `PR` column groups tasks into one pull request (AGENTS.md section 9).

## M0 Setup (day 1)
| ID | Task | Depends | Done when | PR |
|---|---|---|---|---|
| T0.1 | Read existing workspace (`feasibility/`, CSV, reports); list what is reusable | - | Short inventory in `progress.md` | PR1 |
| T0.2 | Repo layout (P9), extend `.gitignore`, `pyproject.toml` with pinned versions, ruff, pytest, `.env.example`, README commands | T0.1 | `ruff check` and `pytest` pass | PR1 |
| T0.3 | CI for lint and tests on pushes to `develop` and PRs to `main` (repo and branches already exist) | T0.2 | Green run | PR1 |
| T0.4 | Create `progress.md` and `docs/decisions.md` | T0.2 | Follow AGENTS.md template | PR1 |

## M1 Data (days 1-2)
| ID | Task | Depends | Done when | PR |
|---|---|---|---|---|
| T1.1 | Database schema and first migration (P8) | T0.2 | Migrates from empty | PR2 |
| T1.2 | Sentinel-2 catalog search and windowed download, idempotent, cached (D1) | T1.1 | F1 | PR2 |
| T1.3 | Rain history and recent rain (D2, D3) | T1.1 | Gaps reported | PR2 |
| T1.4 | **Reproduce baseline** by porting the feasibility script into tested modules | T1.2 | 890 valid and 80 alerts, or every difference explained | PR3 |
| T1.5 | Label pack: image chips plus a `labels.csv` template, sample per P5, shuffled, without model scores | T1.4 | `OWNER` can label offline | PR3 |
| T1.6 | Import labels (currently provisional AI consensus `labels_ai.csv` per ADR-005, recorded as AI source; not owner manual labels yet) and report class counts, relabel agreement, and `wide` date spread | T1.5 | Count and date spread of `wide` events known | PR4 |

## M2 Detection (days 3-7)
| ID | Task | Depends | Done when | PR |
|---|---|---|---|---|
| T2.1 | Evaluation harness (P10) with B0 and B1, before any model | T1.4, T1.3 | One command writes `reports/eval.md` | PR4 |
| T2.2 | Water polygon and SCL screening | T1.4 | Effect on valid scenes reported | PR5 |
| T2.3 | Glint correction experiment, timebox 1 day. Keep only if false alarms drop and 5 April stays | T2.1 | Decision logged | PR5 |
| T2.4 | Plume width (F4) | T2.2 | Unit tests; 2018 summer vs April 2026 shown | PR5 |
| T2.5 | Features table (F3) and model M1, then M2 | T2.4, T1.6 | No time leakage, checked by test | PR6 |
| T2.6 | **Gate G1** (`OWNER`): results table, failure examples, recommendation | T2.5 | Decision logged | PR6 |

OmniCloudMask (MIT): try only if T2.2 leaves visible cloud errors, half a day.

## M3 Rules, API, deploy skeleton (day 8)
| ID | Task | Depends | Done when | PR |
|---|---|---|---|---|
| T3.1 | Rain flag, states, Arabic templates (F6-F9). **Gate G2** (`OWNER`): should rain gate image alerts? Show both results | T2.6 | Table-driven tests; M3 evaluated | PR7a |
| T3.2 | API (P7) and April replay (F10) | T3.1 | Contract tests; OpenAPI exported | PR7b |
| T3.3 | Choose free hosting and persistence (verify limits), Dockerfile, deploy skeleton (`OWNER` approves) | T3.2 | Public `/health` responds | PR8a |

*Owner approved splitting `PR7` (`ADR-016`): `PR7a` covers `T3.1`, design export, API needs audit, `ADR-015` (Telegram removal), and `ADR-016` wording/scope decisions; `PR7b` covers `T3.2` API and April 2026 replay in a subsequent PR. Owner also approved splitting `PR8` (`ADR-018`): `PR8a` covers `T3.3` hosting/PostgreSQL/precomputation/Docker/deploy skeleton (`PR #9` `develop -> main` and `PR #10` `main -> release` merged). Per `ADR-019` (`2027-01-01`), hosting stays Render Free + Neon (Railway and Back4app dropped), public deployment (the rest of `T3.3`, including Render card verification after checking current pricing/billing limits and verifying public `/api/v1/health` `HTTP 200`) is postponed to the final deployment step (`T3.3` stays open, not `DONE`), and `PR8b` (`T4.1` daily automation) may start before `T3.3` is closed.*

## M4 Daily automation (day 9)
| ID | Task | Depends | Done when | PR |
|---|---|---|---|---|
| T4.1 | Daily job with run log and operator failure notice (F12); must not depend on public web service (plan: GitHub Actions writing to Neon; confirm in T4.1) | T3.2, Neon DB (`ADR-019`; may start before T3.3 closes) | Manual run passes | PR8b |

## M5 Backend verification (day 10, gate to frontend)
| ID | Task | Depends | Done when | PR |
|---|---|---|---|---|
| T5.1 | Failure tests: source down, empty result, full cloud, duplicate run, old image | M4 | None yields a false `NORMAL` | PR9 |
| T5.2 | Clean-clone reproduction of data sample, evaluation and API | T5.1 | README steps work | PR9 |
| T5.3 | Final evaluation report and limitations, in simple Arabic for `OWNER` | T5.2 | Numbers match script output | PR9 |
| T5.4 | Three consecutive unattended daily runs | T4.1 | F12 | PR9 |
| T5.5 | **Gate G3** (`OWNER`): approve start of frontend | T5.1-T5.3 | Approval logged | PR9 |

*Updated execution order (`ADR-019`, `2027-01-01`) & Gate G3 status (`ADR-021`, `2027-01-01`): `T4.1` (`PR8b`, `PR #11`) and `T5.1`–`T5.3` (`PR9`, `PR #12`, `3567882`) are merged and `DONE`. Owner explicitly approved **Gate G3 (`T5.5`)** on `2027-01-01` (`ADR-021`), formally closing the **Backend & Modeling** phase. Remaining work is strictly **Frontend** (separate Frontend PRD first, then specialist Web UI/PWA without alerts once the owner gives the start signal after merging the Gate G3 closure PR) -> **Final Deployment** (completing the postponed public deployment portion of `T3.3` on Render Free + Neon after checking current pricing and billing limits). `T5.4` (three consecutive unattended daily runs at `15:17 UTC`) continues accumulating in parallel on `main` (`0/3` so far).*

## Later (not in these tasks)
Days 11-15 specialist Web UI and PWA (current website ships without alerts), 16 end-to-end testing, 17 final deploy (including the postponed public deployment portion of `T3.3` on Render Free + Neon per `ADR-019`), 18-20 presentation, demo video, buffer. Write a separate frontend PRD after G3. No app is built now; a dedicated farmer app comes later, after the website is finished and tested, using Firebase push notifications sent only after a responsible person approves (web push and WhatsApp are future options only; do not add any Firebase code, dependency, or database table now) (`ADR-015`, `ADR-016`).

## Frontend: missing screens and states

*Verified against all 22 chosen Stitch screens under `design/screens/` (`11` desktop + `11` mobile) and updated to match `ADR-015`–`ADR-027` & `docs/frontend_api_needs.md`. Governed by [FRONTEND_PRD.md](FRONTEND_PRD.md) and [FRONTEND_TASKS.md](FRONTEND_TASKS.md) (`F0`–`F5`, `web/`). **Status as of 2027-01-02 (CLOSED):** all `12` items below (`FE-01`–`FE-08`, `FE-10`–`FE-13`; `FE-09` removed per `ADR-015 #12`) are implemented in `web/`, verified against the live local API (`65/65` Vitest, `42/42` Playwright Chromium+Firefox, `0` axe WCAG 2.2 AA violations, `reports/frontend_qa.md`), and **APPROVED by the owner at Gate FG (`ADR-027`, accepting `ENV-01` WebKit host block and `PERF-01` lossless 10 m PNG retention as known limitations)**. Backend task IDs, acceptance criteria, and gates (`G1`–`G3`) above are unchanged.*

| ID | Missing Screen or State | Verified Against `design/screens/` | Scope / Notes (`ADR-015`) |
|---|---|---|---|
| `FE-01` | Home loading state (`desktop` + `mobile`) | Absent in `river-map*` (only `evidence-loading*` exists) | Neutral skeleton/loading indicator for `GET /api/v1/status`; must never default to `NORMAL`. |
| `FE-02` | Home error / API-unreachable state (`desktop` + `mobile`) | Absent in `river-map*` (only `evidence-error*` exists) | Explicit error banner with retry and manual field-check reminder (`tasks.md` T5.1: failure must never look `NORMAL`). |
| `FE-03` | Rain data unavailable state (`rain_data_available=false`, `desktop` + `mobile`) | Absent across `river-map*`, `evidence*`, and `april-replay*` | Cover both non-active unavailable rain (`null` rain metric, never `"0.0 mm"` or `"below threshold"`) and sticky-active `WATCH` with outdated/incomplete rain (`ADR-013`, `ADR-014`). |
| `FE-04` | `WATCH` with old image (`WATCH` + `STALE` combined, `desktop` + `mobile`) | Absent in `river-map-watch*` (shows standard `WATCH` only) | Secondary stale-image warning inside `WATCH` when `is_stale=true` (`IMAGE_STALE_DURING_WATCH`, `plume_width_fraction=null`). |
| `FE-05` | Home live operational mode & farmer advisory heading (`desktop` + `mobile`) | Absent in `river-map*` (all 8 screens hardcode `بيانات تاريخية`, shorten advisory text, and omit the explicit heading) | Home shows **current state only** (April 2026 stays in Replay); show approved farmer advisory text unchanged under heading **`الإرشاد الموجه للمربي`**; keep **`هذا لا يعني أن الماء آمن.`** on `NORMAL`. |
| `FE-06` | April 2026 Replay missing states & fixes (`desktop` + `mobile`) | Verified in `april-replay*`: missing loading/empty/error; no distinct `STALE` state (mobile legend omits `بيانات قديمة`); desktop dashed carried border collides with `no_data`; Apr 12 & Apr 30 rejected icons hide carried `CHECK_NOW`; omits `"الإرشاد الموجه للمربي"` heading & unchanged advisory | Carried alert **stays visible** alongside a **small rejected-image icon**; `STALE` is distinct from no-data; align desktop & mobile carried-state borders; add loading/empty/error and show unchanged advisory under `"الإرشاد الموجه للمربي"`. |
| `FE-07` | Home interactive satellite map & removal of rain map toggle (`desktop` + `mobile`) | All 8 `river-map*` screens show a static map placeholder + `بيانات الأمطار` map toggle | **Remove the rain map toggle** from Home (Hamrin rain chart goes on Evidence); build limited-zoom interactive true-color satellite map backed by `/api/v1/observations/{id}/preview` (georeferenced native 10 m on-demand true-color preview with bounds, separate `100 MB` LRU cache + precomputed April/latest previews per `ADR-016`–`ADR-018`) + `/api/v1/geometry/river` GeoJSON. **Plume outline is NOT approved** (proposal only). |
| `FE-08` | Evidence date list, `/observations/{id}` detail view, & Hamrin rain chart (`desktop` + `mobile`) | `Evidence*` shows only one fixed observation (`2026-04-05`) + empty rain chart placeholder + 2 rejected rows, with no date list or scene detail screen | Evidence shows **latest scene**, **Hamrin rain chart** (`/api/v1/rain`), and a **date list** to open any scene's full details (`/api/v1/observations` & `/observations/{id}`), plus non-`CHECK_NOW` states and disclaimer. |
| `FE-10` | Mobile open navigation menu state (`#mobile-menu` expanded) | HTML contains hidden `#mobile-menu` markup on all 11 mobile screens, but zero screenshots verify the expanded drawer layout | Build/verify expanded menu layout, spacing, active state, and keyboard/Escape dismissal at `360px`–`390px` from `DESIGN.md`. |
| `FE-11` | Offline / cached-data PWA state (`desktop` + `mobile`) | Absent across all 22 screens | Persistent offline banner with cached-data timestamp warning so cached `NORMAL` is never mistaken for live status. |
| `FE-12` | `404` Not Found screen (`desktop` + `mobile`) | Absent across all 22 screens | Invalid route or unknown `/observations/{id}` error state with clear Arabic guidance back to Home. |
| `FE-13` | Travel Time loading/error & Home `CHECK_NOW` arrival windows (`desktop` + `mobile`) | `latency*` has no loading/error; `river-map*` (`CHECK_NOW`) has no arrival-window block | Travel Time page (`زمن الوصول`) stays **hours only** (add loading/error if live-fetched). **Home** shows non-expired arrival windows **only during `CHECK_NOW` and only if not expired** (`ADR-013`/`ADR-015`). |
