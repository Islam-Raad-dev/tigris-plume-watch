# Tigris Plume Watch: Product Requirements (v1, backend + data + AI)

> **Frontend phase (started 2027-01-02, `ADR-022`; monorepo layout `ADR-023`):** See [FRONTEND_PRD.md](FRONTEND_PRD.md) for frontend product requirements and [FRONTEND_TASKS.md](FRONTEND_TASKS.md) for frontend tasks (`F0`–`F5`).

Read by section ID. Do not load the whole file for a single task.

## P1. Problem and users
In April 2026, sewage-carrying Diyala water entered the Tigris after Hamrin Dam releases; over 1,000 t of farmed fish died in Wasit. No public laboratory result settling the cause was found, so write "linked by reports to", not "caused by".
- Primary user (website v1): local water or environment specialist. The current website ships without alerts; it shows the evidence behind each state plus the unchanged farmer-facing Arabic advisory text displayed under the explicit heading `"الإرشاد الموجه للمربي"` (`ADR-015`, `ADR-016`).
- Later user (future farmer app — not built now): fish-cage farmer downstream (Suwaira to Kut). A dedicated farmer app comes later, after the website is finished and tested, using Firebase push notifications sent only after a responsible person approves; web push and WhatsApp are future options only, and no Firebase code, dependency, or database table is added now (`ADR-015`, `ADR-016`).

## P2. Submitted commitments (do not break)
1. Software-only web application, free satellite and weather data.
2. Combines upstream rainfall with Sentinel-2 images of the Diyala-Tigris confluence.
3. Machine-learning anomaly detection separating unusual wide plumes from normal dry-season dark water.
4. Clear Arabic risk advisories encouraging field checks and protective action.
5. Reduce false alarms and measure detection delay.
6. Never predicts fish deaths. Never replaces water testing.

## P3. Scope
| In v1 | Later | Never claimed |
|---|---|---|
| Data pipeline, labels, detector, plume width, rain flag, API (incl. on-demand true-color scene preview with bounds & river GeoJSON), daily job, evaluation (website ships without alerts) | Specialist Web UI/PWA (after G3, ships without alerts), Farmer app (not built now; Firebase push notifications only after a responsible person approves; no Firebase code/dependency/table in v1), web push & WhatsApp (future options only), Flutter, GloFAS discharge, transport model, other rivers, plume outline overlay (proposal only, not approved) | Fish-death probability, dissolved oxygen, toxicity, "first in the world" |

## P4. Known baseline (must be reproduced first)
Source: `frozen_backtest_2018_2026.csv` and `feasibility/` scripts.
- BBOX `(44.475, 33.190, 44.540, 33.255)`, read at 300x300, water NDWI > 0.02, min_px 20.
- Skip as glint if upstream brightness > 2200.
- `rz_dark = (0.985 - dn_over_up) / 0.105`; alert if `rz_dark >= 1.5`.
- Result: 1,001 dates, 890 valid, 80 alerts. April 2026 first alert: 5 April.
- Caveats: constants were chosen looking at 2024-2026 data, including the event. 5 April passed the glint limit by only 7.8 units.
- CSV columns: `date,year,id,cloud,up_px,dn_px,up_br,dn_br,dn_over_up,darkening_pct,rz_dark,status,alert,err`.

## P5. Data
| ID | Data | Source | Notes |
|---|---|---|---|
| D1 | Sentinel-2 L2A COG windows, 2018-now | `https://earth-search.aws.element84.com/v1/search` | Windowed reads only; attribute Copernicus |
| D2 | Daily rain history (ERA5) at Hamrin 34.12N, 44.97E | `https://archive-api.open-meteo.com/v1/archive` | CC BY 4.0, non-commercial free tier |
| D3 | Recent daily rain | Open-Meteo Forecast API with `past_days` | Verify parameters in docs; archive lags days |
| D4 | Image labels | Currently AI 5-round consensus (`data/label_pack/labels_ai.csv`, provisional per ADR-005); target: human owner labels | Provisional AI labels only (not ground truth); agent never labels on any other task |

Label classes: `invalid` (cloud, dust, glint), `normal`, `narrow` (dark ribbon on one bank), `wide` (dark across most of the river), `uncertain`.
Label set: all 80 baseline alerts plus 120 non-alerts sampled across years and months, plus 20 blind duplicates to check consistency. Currently populated by owner-authorised one-time AI 5-round visual consensus (`labels_ai.csv`, ADR-005; not human-verified ground truth; temporary until owner manual review/replacement). Labels are visual, not laboratory truth.

## P6. Functional requirements
| ID | Requirement | Accepted when |
|---|---|---|
| F1 | Ingest scenes idempotently | Re-run adds no duplicates; failures recorded with reason |
| F2 | Quality screening: SCL cloud mask, glint | Each rejected scene has a reason |
| F3 | Features per scene: dn_over_up, turbidity index shift, brightness, valid pixels, plume width fraction, month, platform/orbit | Stored and reproducible from scene ID |
| F4 | Plume width: transects across the downstream Tigris; fraction of water width darker than the upstream reference | Unit tests on synthetic rasters for narrow and wide cases |
| F5 | Anomaly model (start with IsolationForest), versioned | Saved with features, training range, seed |
| F6 | Rain flag: 17-day rolling sum; threshold 100 mm in the prior 14 days (provisional) | Configurable; tested on history |
| F7 | State: `NORMAL`, `WATCH` (rain), `CHECK_NOW` (anomalous and wide), `STALE` (no valid image for 7 days) | Table-driven tests; `STALE` never shown as safe |
| F8 | Arabic advisory: state, reason, last valid image date, suggested field check, disclaimer (shown unchanged on the website under heading `"الإرشاد الموجه للمربي"`; keep `"هذا لا يعني أن الماء آمن."` on `NORMAL`) | Templates approved by owner (`ADR-014`); no free-text LLM generation |
| F9 | Travel-time range table (approximate, uncalibrated): Suwaira 17.5-29.2 h, Aziziyah 26.1-43.5, Zubaydiyah 33.7-56.2, Numaniyah 46.9-78.1, Kut 60.7-101.1 | Always shown as estimate; Travel Time page shows hours only; Home shows arrival windows only during `CHECK_NOW` and only if not expired (`ADR-013`/`ADR-015`) |
| F10 | April 2026 replay: day-by-day using only data available that day; carried alerts remain visible alongside a small rejected-image icon; `STALE` is distinct from no-data | No future data; tested |
| F12 | Daily scheduled run with a run log and operator failure notice | Three consecutive unattended successes |

## P7. API (read-only, `/api/v1`)
`GET /health`, `/status`, `/observations?from&to&limit`, `/observations/{id}`, `/observations/{id}/preview`, `/geometry/river`, `/rain?from&to`, `/replay/april-2026`, `/eta`.
JSON (except image preview binary/georeferenced bounds response), ISO-8601 UTC timestamps, Arabic text fields suffixed `_ar`, structured JSON error payloads (`404`/`5xx` with `message_ar`). OpenAPI is the contract for the future frontend.
- Approved contract details (`ADR-015`, `ADR-016`, `ADR-017`): `/status` returns current operational state only (full `StateAssessment`, `RainFlagStatus` availability fields, unchanged `ArabicAdvisory`, `mode`, `last_updated_at`, and non-expired `eta` during `CHECK_NOW`); `/observations` supports optional `valid` filter and `reject_reason_ar` (supporting Evidence's latest scene + date list to open any `/observations/{id}` detail); `/observations/{id}/preview` returns a georeferenced **native 10 m true-color** (`red`, `green`, `blue`, `609x718` px warped to exact WGS84 bounds) scene preview with spatial bounds for limited-zoom interactive map viewing, downloading windowed native 10 m RGB bands on demand only for scenes that are actually viewed and caching only the rendered preview in a separate preview cache directory (`data/preview_cache/`) without touching F3 features, `data/sentinel2_cache/`, or any model/evaluation result (ephemeral hosting storage wipes cached previews on restart and re-renders on first view; see `ADR-016`/`ADR-017`); `/geometry/river` returns the river area GeoJSON (plume outline GeoJSON is **not** approved — proposal only); `/rain` returns daily records plus 17-day rolling summary, threshold, and `data_available` status; `/replay/april-2026` returns strictly causal daily states keeping carried alerts visible alongside same-day rejected-scene metadata and distinguishing `STALE` from no-data; `/eta` returns hours-only static table by default plus optional `reference_utc`/`as_of_date` expiry filtering.

## P8. Data model
`scene(id, acquired_at, platform, cloud, valid, reject_reason)`, `feature(scene_id, version, values)`, `label(scene_id, cls, labeled_at, pass, source, notes)`, `rain_day(date, mm, source)`, `model_run(id, params, train_range, created_at)`, `assessment(date, state, scene_id, model_run_id, reasons)`.

## P9. Architecture and stack
Python 3.11+, rasterio, NumPy, pandas, scikit-learn, FastAPI, Pydantic, SQLAlchemy, Alembic, SQLite, pytest, ruff, GitHub Actions, Docker.
Flow: ingest -> screen -> features -> model -> rules -> database -> API.
Layout (`ADR-023` monorepo): `backend/src/tpw/{ingest,process,model,rules,api,db,pipeline}`, `backend/tests/`, `backend/scripts/`, `web/` (Phase F1+), `docs/`, `design/`, `data/` (ignored, root), `reports/`.
Hosting is decided at task T3.3, after checking current free-tier limits; a CI runner does not keep its disk between runs.

## P10. Evaluation (fix before experiments)
- Compare: B0 frozen rule (`43` non-event episodes); B0-prep preprocessing-only baseline (T2.2 + T2.3 + frozen B0 rule, `18` non-event episodes, `861` valid scenes); B1 rain only; M1 model; M2 model + width; M3 M2 + rain.
- Primary split: leave one year out. Secondary: past-only replay for detection delay. Scenes of one event never split across train and test.
- Metrics: non-event alert episodes per year (alerts 7 days apart are one episode); April 2026 first alert date; precision and recall of `wide` against labels; share of invalid scenes.
- Original B0 target (kept; target, not a result): at least 50% fewer non-event episodes than B0 while still alerting on 5 April 2026.
- Gate G1 ML adoption criteria over B0-prep (ADR-009, fixed before running M1-M3): adopt an ML model over B0-prep **only if ALL hold**: (1) `non-event episodes <= 14`, (2) `alert on 2026-04-05`, (3) `wide detected >= 16/19`, (4) `0 alerts on labeled invalid`, and (5) `valid scenes >= 861`.
- Report every run, including failures. One documented event cannot prove detection ability; say so. Do not tune after seeing April 2026 results.
- If no model passes all Gate G1 criteria, report that honestly and keep B0-prep.

## P11. Non-functional
Free services only; reproducible from a clean clone; secrets in environment variables; no user PII stored; external calls have timeouts and retries; no code copied from unlicensed or non-commercial repos (JalNetra has no licence).
