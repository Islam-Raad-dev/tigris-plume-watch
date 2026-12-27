# Tasks: backend, data, AI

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
| T3.1 | Rain flag, states, Arabic templates (F6-F9). **Gate G2** (`OWNER`): should rain gate image alerts? Show both results | T2.6 | Table-driven tests; M3 evaluated | PR7 |
| T3.2 | API (P7) and April replay (F10) | T3.1 | Contract tests; OpenAPI exported | PR7 |
| T3.3 | Choose free hosting and persistence (verify limits), Dockerfile, deploy skeleton (`OWNER` approves) | T3.2 | Public `/health` responds | PR8 |

## M4 Automation and Telegram (day 9)
| ID | Task | Depends | Done when | PR |
|---|---|---|---|---|
| T4.1 | Daily job with run log and failure notice (F12) | T3.3 | Manual run passes | PR8 |
| T4.2 | Telegram bot with operator approval (F11) (`OWNER` creates token) | T3.1 | Test alert end to end | PR8 |

## M5 Backend verification (day 10, gate to frontend)
| ID | Task | Depends | Done when | PR |
|---|---|---|---|---|
| T5.1 | Failure tests: source down, empty result, full cloud, duplicate run, old image | M4 | None yields a false `NORMAL` | PR9 |
| T5.2 | Clean-clone reproduction of data sample, evaluation and API | T5.1 | README steps work | PR9 |
| T5.3 | Final evaluation report and limitations, in simple Arabic for `OWNER` | T5.2 | Numbers match script output | PR9 |
| T5.4 | Three consecutive unattended daily runs | T4.1 | F12 | PR9 |
| T5.5 | **Gate G3** (`OWNER`): approve start of frontend | T5.1-T5.3 | Approval logged | PR9 |

## Later (not in these tasks)
Days 11-15 UI and PWA, 16 end-to-end testing, 17 final deploy, 18-20 presentation, demo video, buffer. Write a separate frontend PRD after G3.

## Frontend: missing screens and states

*Verified against all 22 chosen Stitch screens under `design/screens/` (`11` desktop + `11` mobile) and mapped to API proposals in `docs/frontend_api_needs.md`. Existing backend tasks (`T0.1`–`T5.5`) and gates (`G1`–`G3`) above are unchanged; **no frontend design implementation or frontend code starts until Gate G3 is approved**.*

| ID | Missing Screen or State | Verified Against `design/screens/` | Scope / Notes |
|---|---|---|---|
| `FE-01` | Home loading state (`desktop` + `mobile`) | Absent in `river-map*` (only `evidence-loading*` exists) | Neutral skeleton/loading indicator for `GET /api/v1/status`; must never default to `NORMAL`. |
| `FE-02` | Home error / API-unreachable state (`desktop` + `mobile`) | Absent in `river-map*` (only `evidence-error*` exists) | Explicit error banner with retry and manual field-check reminder (`tasks.md` T5.1: failure must never look `NORMAL`). |
| `FE-03` | Rain data unavailable state (`rain_data_available=false`, `desktop` + `mobile`) | Absent across `river-map*`, `evidence*`, and `april-replay*` | Cover both non-active unavailable rain (`null` rain metric, never `"0.0 mm"` or `"below threshold"`) and sticky-active `WATCH` with outdated/incomplete rain (`ADR-013`, `ADR-014`). |
| `FE-04` | `WATCH` with old image (`WATCH` + `STALE` combined, `desktop` + `mobile`) | Absent in `river-map-watch*` (shows standard `WATCH` only) | Secondary stale-image warning inside `WATCH` when `is_stale=true` (`IMAGE_STALE_DURING_WATCH`, `plume_width_fraction=null`). |
| `FE-05` | Home live operational mode (`desktop` + `mobile`) | Absent in `river-map*` (all 8 screens hardcode `بيانات تاريخية`) | Live daily assessment header/timestamp distinct from historical April 2026 replay mode (`GAP-05`). |
| `FE-06` | April 2026 Replay missing states & fixes (`desktop` + `mobile`) | Verified in `april-replay*`: missing loading/empty/error; no distinct `STALE` state (mobile legend omits `بيانات قديمة`); desktop dashed carried border collides with `no_data`; Apr 12 & Apr 30 rejected icons hide carried `CHECK_NOW`; no visual preview of carried/`NORMAL`/rejected/expired-ETA day record | Separate `STALE` from `no_data`, align desktop & mobile carried-state encoding, show both carried state and same-day rejection on Apr 12 / Apr 30, and include `disclaimer_ar` / expired-ETA notice (`GAP-03`). |
| `FE-07` | Home rain map layer (`بيانات الأمطار` toggle, `desktop` + `mobile`) | Toggle button exists on all 8 `river-map*` screens, but zero screens depict its active state — and v1 has no spatial rainfall map data | Owner decision required (`GAP-07`): remove toggle, or replace with Hamrin single-point rainfall chart / context panel (never invent a gridded rainfall map). |
| `FE-08` | Observation list / date picker & `/observations/{id}` detail screen (`desktop` + `mobile`) | Absent in `evidence*` (`Evidence*` shows only one fixed observation `2026-04-05` + 2 rejected rows, with no archive list, selector, or F3 detail view) | Connect to PRD P7 `GET /api/v1/observations` & `/observations/{id}` (full F3 features, `model_run_id`, `reject_reason_ar`), plus non-`CHECK_NOW` Evidence states and disclaimer (`GAP-10`). |
| `FE-09` | Telegram alert subscription entry / screen (`PRD P6 F11`, `desktop` + `mobile`) | Absent across all 22 screens | Owner decision (`GAP-13`): add public Telegram bot link and `/start`, `/stop`, `/status` instructions once T4.2 is ready. |
| `FE-10` | Mobile open navigation menu state (`#mobile-menu` expanded) | HTML contains hidden `#mobile-menu` markup on all 11 mobile screens, but zero screenshots verify the expanded drawer layout | Design/verify expanded menu visual layout, spacing, active state, and keyboard/Escape dismissal at `360px`–`390px`. |
| `FE-11` | Offline / cached-data PWA state (`desktop` + `mobile`) | Absent across all 22 screens | Persistent offline banner with cached-data timestamp warning so rural Wasit users never mistake stale cached `NORMAL` for live status. |
| `FE-12` | `404` Not Found screen (`desktop` + `mobile`) | Absent across all 22 screens | Invalid route or unknown `/observations/{id}` error state with clear Arabic guidance back to Home. |
| `FE-13` | Travel Time (`زمن الوصول`) loading/error & optional expired-ETA state (`desktop` + `mobile`) | Absent in `latency*` (static hours-only table only) | Add loading/error states if fetched live from `GET /api/v1/eta`, plus expired-window notice if owner approves showing arrival windows (`GAP-11`). |
