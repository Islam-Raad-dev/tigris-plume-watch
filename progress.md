# Progress
## Resume here
- Task: T5.5 (Gate G3: Owner approval to start frontend) | Status: WAITING FOR MERGE: PR #12
- Last done step: Completed `T4.1` live closure (`2681465`, run `53187585411` `2m 18s` on `main`), `T5.1` (`d53fa9f`, 18 failure tests), `T5.2` (`4442fff`, fresh clean-clone reproduction in `/tmp/tpw_clean_clone_t52`), `T5.3` Arabic final evaluation & limitations report (`reports/final_evaluation_ar.md`, 100% exact parity verified against live re-runs of `run_eval.py`, `run_g1_eval.py`, `run_g2_rules_eval.py`), and fresh independent Pre-G3 leakage/claims audit (`0 CRITICAL`, `3 MAJOR`, `8 MINOR` all addressed + 2 regression tests added; `.venv/bin/ruff check .` clean, `openapi_identical: True`, `174 passed, 47 warnings in 135.89s`). Opened `PR #12` (`PR9`: `develop -> main`).
- Next exact step (with command): Wait for owner to merge `PR #12` (`develop -> main`) and record explicit **Gate G3 (`T5.5`)** decision. After merge: `git switch develop && git fetch origin && git merge --ff-only origin/main`, log G3 decision in `progress.md`/`docs/decisions.md`/`docs/journal.md`, and (only if G3 approved) write the separate Frontend PRD before writing any frontend code.
- Uncommitted or running: Clean working tree once `T5.3` commits; `PR #12` open (`develop -> main`); **do not push to `develop` while PR #12 is open** (except owner-requested fixes).
- Waiting on owner: (1) Review & merge `PR #12` (`develop -> main`); (2) Review `reports/final_evaluation_ar.md` and give explicit **Gate G3 (`T5.5`)** approval to begin frontend work. (`T5.4` 3 consecutive scheduled daily runs at `15:17 UTC` continue accumulating in parallel on `main`, `0/3` so far; `T3.3` public Render deploy stays postponed to final step per `ADR-019`.)

## Board
| Task | Status | Date | Commit | PR |
|---|---|---|---|---|
| T0.1 | DONE | 2026-12-26 | `8cc8265` | PR1 |
| T0.2 | DONE | 2026-12-26 | `b8bbb4c` | PR1 |
| T0.3 | DONE | 2026-12-26 | `30d5f44` | PR1 |
| T0.4 | DONE | 2026-12-26 | `37117ff` | PR1 |
| T1.1 | DONE | 2026-12-26 | `d832b41` | PR2 |
| T1.2 | DONE | 2026-12-26 | `be2a22f` | PR2 |
| T1.3 | DONE | 2026-12-26 | `687daac` | PR2 |
| T1.4 | DONE | 2026-12-26 | `3bd8f81` | PR3 |
| T1.5 | DONE | 2026-12-26 | `8ac55bb` | PR3 |
| T1.6 | DONE | 2026-12-26 | `64ae470` | PR4 |
| T2.1 | DONE | 2026-12-26 | `8293e2c` | PR4 |
| T2.2 | DONE | 2026-12-27 | `5398e11` | PR5 |
| T2.3 | DONE | 2026-12-27 | `d4aa8f8` | PR5 |
| T2.4 | DONE | 2026-12-27 | `f0eb123` | PR5 |
| T2.5 | DONE | 2026-12-27 | `91242ae` | PR6 |
| T2.6 | DONE | 2026-12-27 | `PR6` | PR6 |
| T3.1 | DONE | 2026-12-27 | `3079dc0` | PR7a |
| T3.2 | DONE | 2026-12-28 | `c3ca8ef` | PR7b |
| T3.3 | IN PROGRESS | 2026-12-28 | `acd571b` / `e3c1838` | PR8a (PR #9, PR #10 merged; public deploy postponed to final step per ADR-019) |
| T4.1 | DONE | 2027-01-01 | `2c35742` | PR8b (PR #11 merged; manual run `53187585411` on `main` succeeded in `2m 18s`) |
| T5.1 | DONE | 2027-01-01 | `d53fa9f` | PR9 (`PR #12`) |
| T5.2 | DONE | 2027-01-01 | `4442fff` | PR9 (`PR #12`) |
| T5.3 | DONE | 2027-01-01 | `T5.3` (`PR #12`) | PR9 (`PR #12`) |
| T5.4 | IN PROGRESS | 2027-01-01 | - | PR9 (parallel on `main`; `0/3` unattended scheduled runs so far) |
| T5.5 | WAITING ON OWNER | 2027-01-01 | - | PR9 (`PR #12` — Gate G3 owner approval) |

## Available tools, skills & MCP servers (M0 / M5 verified)
- **CLI tools verified**: `python3` (3.12.3), `uv`, `git`, `gh` (logged in as `Islam-Raad-dev`, scopes `repo`, `workflow`), `.venv/bin/ruff`, `.venv/bin/pytest`. `rg` is not installed (`grep` available).
- **MCP servers available (relevant)**: `context7_context7` (library docs for rasterio/FastAPI/scikit-learn), `parallel_parallel-search` (web docs/free-tier checks). No GitHub MCP server attached (use `git` + `gh`).
- **Skills & subagents available (relevant)**: `verification-before-completion`, `test-driven-development`, `systematic-debugging`, `context7-mcp`, `code-review`, `requesting-code-review`; `research` subagent (read-only fresh pre-G3 leakage/claims reviewer).

## Workspace inventory (T0.1)
All files under `feasibility/`, `COMPETITOR_REPORT.md`, and `RESEARCH_LOG.md` are gitignored private research; **never commit or publish them**.

### Reusable (logic, schemas, constants, local reference caches)
- `feasibility/test_frozen_backtest_2018_2026.py`: Exact frozen B0 baseline parameters (`BBOX=(44.475, 33.190, 44.540, 33.255)`, `OUT_SHAPE=(300,300)`, `NDWI > 0.02`, `UP_SLICE=[100:180, 0:110]`, `DN_SLICE=[210:298, 10:120]`, `MIN_PX=20`, `GLINT_MAX=2200.0`, `MED_C=0.985`, `MAD_C=0.105`, `THR_RZ=1.5`) and windowed COG read pattern. Needs clean port (config module, `logging`, proper TLS via `certifi` instead of `GDAL_HTTP_UNSAFESSL`, local caching, tests).
- `feasibility/test_ind_i01_tigris.py`: Earth Search STAC query pattern, per-date lowest-cloud deduplication, confluence reference coordinates (`diyala_mouth`, `tigris_upstream`, `tigris_downstream`), and `NDTI = (red - green) / (red + green + 1e-6)`.
- `feasibility/data/ind_i01/frozen_backtest_2018_2026.csv` (1,001 rows, `2018-01-02`..`2026-12-23`): Baseline reproduction oracle for T1.4 (`810 NORMAL`, `80 ALERT`, `99 SKIP_GLINT`, `10 SKIP_LOW_WATER`, `2 ERR`; `890` valid; first April 2026 alert on `2026-04-05` with `up_br=2192.2`, `dn_over_up=0.615`, `rz_dark=3.52`).
- `feasibility/data/ind_i01/stac_confluence_all_2018_2026.json` (1,001 features, 23 MB): Local catalog reference confirming assets (`blue`, `green`, `red`, `nir`, `swir16`, `swir22`, `scl`, `visual`), platforms (`sentinel-2a/b/c`), `view:sun_*`, `earthsearch:boa_offset_applied`, `s2:processing_baseline`. Note: `sat:relative_orbit` is absent in Earth Search v1 properties (extract orbit from `s2:datatake_id`/`s2:product_uri` if needed).
- `feasibility/data/ind_i01/openmeteo_hamrin_2018_2026.json` & `openmeteo_confluence_2018_2026.json` (3,276 days each, `2018-01-01`..`2026-12-20`): Reference ERA5 archive schemas (`precipitation_sum`, `rain_sum`, `temperature_2m_mean`, `temperature_2m_max`).
- `feasibility/data/ind_i01/*.png` (`confluence_strip_2026.png`, `scene_2026_04_05.png`, `summer2018_alerts_strip.png`): Visual reference only for verifying April 2026 vs summer 2018 behavior.
- `COMPETITOR_REPORT.md` & `RESEARCH_LOG.md` (gitignored): License guardrails (do not copy code from unlicensed `JalNetra`, non-commercial `polymer` / `descubreplayas`, or GPL `acolite`; `OmniCloudMask` is MIT if needed later; Open-Meteo is CC BY 4.0 non-commercial and needs Forecast `past_days` to cover archive lag).

### Not reusable / ignore
- `feasibility/data/hlt_i01/`, `feasibility/test_hlt_i01_openfda.py`, `feasibility/data/nat_i05/`, `feasibility/test_nat_i05_hawizeh.py`: Dropped competing project ideas.
- `feasibility/posters/`, `feasibility/render_pdf.py`, `feasibility/ideas_report_rtl.html`, `feasibility/pdf_page-*.png`, `feasibility/phase0-4*.md`: Early competition ideation artifacts.
- `feasibility/.venv/`: Isolated old venv; do not reuse directly (create project root `.venv` from `pyproject.toml`).

## Log (newest first, max 6 lines per task)
### T5.3 Arabic Final Evaluation Report & Independent Pre-G3 Review (`PR9` / `PR #12`) (2027-01-01)
- Done: Verified live exact script parity (`run_eval.py`, `run_g1_eval.py`, `run_g2_rules_eval.py` against temp copy of `data/tpw.db` -> `EXACT`), wrote Arabic final evaluation & limitations report `reports/final_evaluation_ar.md`, ran fresh independent Pre-G3 leakage & claims reviewer (`0 CRITICAL`, `3 MAJOR`, `8 MINOR`, core causality/leakage/metrics/scope `VERIFIED_OK`), addressed all findings (UTC date normalization, `/api/v1/rain` default `today_utc` cap, `math.isfinite` rain guard, qualified `NORMAL`/preview boundaries in report/`README.md`/`ADR-020`, + 2 regression tests), and opened `PR #12` (`develop -> main`).
- Files: `reports/final_evaluation_ar.md`, `src/tpw/api/services.py`, `src/tpw/pipeline/daily.py`, `tests/test_failure_modes.py`, `README.md`, `docs/{decisions,journal}.md`, `progress.md`
- Verified by: Live eval script diff -> `EVAL_PARITY=EXACT`, `G1_PARITY=EXACT`, `G2_PARITY=EXACT`; `.venv/bin/ruff check .` -> `All checks passed!`; OpenAPI parity -> `openapi_identical: True`; `0` changes to locked `src/tpw/model/`, `src/tpw/process/`, `src/tpw/rules/`; `.venv/bin/pytest --no-header -rA --tb=short` -> `174 passed, 47 warnings in 135.89s`.
- Problems / open: `WAITING FOR MERGE: PR #12` and owner **Gate G3 (`T5.5`)** decision before starting any frontend code. `T5.4` (`0/3` scheduled daily runs on `main`) accumulates in parallel; `T3.3` public deploy remains postponed to final step per `ADR-019`.

### T5.2 Clean-Clone Reproduction of Data Sample, Evaluation, & API (`PR9`) (2027-01-01)
- Done: Updated `README.md` with explicit step-by-step clean-clone setup, real April 2026 sample reproduction (`ingest_rain.py` -> `reproduce_baseline.py` -> `ingest_sentinel2.py` -> `build_features.py` -> `run_eval.py` -> `precompute_cache.py` -> `uvicorn`), and full-archive note; executed the entire workflow end-to-end inside a fresh `git clone` at `/tmp/tpw_clean_clone_t52` (zero local data/caches/env) and cleaned up `/tmp/tpw_clean_clone_t52`.
- Files: `README.md`, `progress.md`, `docs/journal.md`
- Verified by: Clean clone `/tmp/tpw_clean_clone_t52` -> `pip install -e ".[dev]"`, `alembic upgrade head` (`0001`..`0005`), `ruff check .` clean, `pytest -v tests/test_config.py tests/test_db.py` (`23 passed in 8.82s`), `ingest_rain.py` (`41/41` ERA5 days, `0` gaps), `reproduce_baseline.py` (`5/5` scenes, `3` valid, `2` B0 alerts), `ingest_sentinel2.py` (`5/5` updated, transient S3 502 recovered via GDAL retries), `build_features.py` (`5` `f3_v1`, `3` valid, `3` `b0_prep`), `run_eval.py` (`B0` `2026-04-05`, `B1` `2026-04-01`), `precompute_cache.py`, live `uvicorn` `HTTP 200` on `/health`, `/status` (`STALE`), `/observations`, `/rain`, `/eta`, `/geometry/river`, `/replay/april-2026`.
- Problems / open: First localhost check failed due to outbound sandbox HTTP proxy intercepting `127.0.0.1` + shell `cd` before `&` — resolved by bypassing proxy (`--noproxy '*'` / `trust_env=False`); transient S3 502 on `S2B_38SMB_20260407_1_L2A/SCL.tif` recovered automatically via GDAL retries. Proceeding to `T5.3`.

### T5.1 End-to-End Failure Tests (`PR9`, zero false `NORMAL`) (2027-01-01)
- Done: Added dedicated 18-test failure suite `tests/test_failure_modes.py` verifying all 5 `tasks.md` T5.1 failure modes across HTTP ingestion, screening, F3, locked M1, F6–F9 rules, `run_daily_pipeline`, DB tables, precomputed snapshots, and `/api/v1` API (source down via `httpx.MockTransport` 503 & preview 503; empty DB & all-null Open-Meteo; all 7 optical rejections & consecutive full-cloud runs; 3x duplicate runs across `CHECK_NOW`/`WATCH`/`STALE`, duplicate failed runs & duplicate STAC granules; exact 6d/7d `STALE` boundary & paused-pipeline zero-ML auto-`STALE`). Hardened `src/tpw/pipeline/daily.py` so all-`None` Open-Meteo payloads raise `rain_*_empty` instead of passing silently.
- Files: `src/tpw/pipeline/daily.py`, `tests/test_failure_modes.py`, `progress.md`, `docs/journal.md`
- Verified by: `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest -v tests/test_failure_modes.py` -> `18 passed`; full `.venv/bin/pytest --no-header -rA --tb=short` -> `172 passed, 46 warnings in 168.42s`. Zero false `NORMAL` in any failure scenario.
- Problems / open: Caught real all-`None` Open-Meteo daily precipitation edge case during T5.1 audit and patched cleanly in `daily.py`. Proceeding to `T5.2`.

### T4.1 Closure — Live Manual Run Verification on `main` & Branch Sync (2027-01-01)
- Done: Synced `develop` via `git merge --ff-only origin/main` (`2c35742`, PR #11 merged), verified GitHub Actions live manual run `53187585411` (`Daily Monitoring Pipeline` on `main`, `2m 18s`, `conclusion=success`) against live Neon PostgreSQL, marked `T4.1` `DONE`, and recorded `T5.4` as `IN PROGRESS` (parallel scheduled runs on `main`, `0/3` yet).
- Files: `progress.md`, `docs/journal.md`
- Verified by: `gh run view 53187585411 --log` -> Alembic `0004_add_precomputed_tables -> 0005_add_job_run_table` applied on Neon, `rain_range=2026-12-03..2027-01-01` `30/30` (`archive_valid=25`, `forecast_valid=5`, `total_gaps=0`), `scenes_found=8` (`new=6`, `skipped_existing=2`, `valid=1`, `invalid_screened=5`, `failed=0`), `features_written=6`, `assessment_written=1` (`state=NORMAL`), `artifacts_written=2`/`skipped=1`, `previews_written=1` (`S2C_38SMB_20261231_0_L2A`, `943,492` B)/`skipped=10`/`pruned=1` (`S2A_38SMB_20261223_1_L2A`), password redacted (`***`).
- Problems / open: Zero errors on live manual run. Live failure-email delivery on an actual workflow failure was not triggered during the passing run (verified offline via non-zero CLI exit + workflow contract test); `T5.4` needs 3 consecutive unattended scheduled runs on `main`.

### T4.1 Daily Job with Run Log & Operator Failure Notice (`PR8b`, F12) (2027-01-01)
- Done: Confirmed `ADR-020` (GitHub Actions -> Neon via `TPW_DATABASE_URL`, `15:17 UTC` + `workflow_dispatch`, zero web-service or local-file dependency), added `JobRun` + migration `0005_add_job_run_table`, implemented stateless idempotent `src/tpw/pipeline/daily.py` + `scripts/run_daily_job.py` (anti-false-`NORMAL` guardrail, credential redaction, rain-before-F3 causality, historical `f3_v1` protection, non-zero exit for GitHub failure emails), added fingerprint reuse & non-curated preview pruning to `precompute.py`, created `.github/workflows/daily-pipeline.yml`, added 14 offline tests (`tests/test_daily_job.py`), and archived M0–M1 log entries to `docs/progress-archive.md`.
- Files: `.github/workflows/daily-pipeline.yml`, `src/tpw/config.py`, `src/tpw/api/services.py`, `src/tpw/db/{__init__,models,migrate_data,precompute,migrations/versions/0005_add_job_run_table}.py`, `src/tpw/pipeline/{__init__,daily}.py`, `scripts/run_daily_job.py`, `tests/test_{config,db,daily_job}.py`, `README.md`, `docs/{decisions,journal,progress-archive}.md`, `progress.md`
- Verified by: `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest --no-header -rA --tb=short` -> `154 passed, 37 warnings in 73.26s`; YAML parse -> `cron: 17 15 * * *`; Alembic head -> `['0005_add_job_run_table']`; OpenAPI parity -> `openapi_identical: True`; `0` changes to `M1`/`f3_v1`/rules/labels/eval; `0` live Neon writes from this machine.
- Problems / open: Fixed SQLAlchemy flush order (`Scene` before `Feature` FK) and switched Step 3 to `compute_live_status` (zero redundant ML fits on duplicate runs) caught during offline TDD. Live Neon run, migration `0005` on Neon, live STAC/Open-Meteo fetch, and GitHub failure email delivery remain `not verified` until owner adds `TPW_DATABASE_URL`, merges PR #11 (`develop -> main`), and runs manual dispatch on `main`. `T4.1` stays `IN PROGRESS` (`WAITING FOR MERGE: PR #11`).

### ADR-019 Hosting Retention, Render Card Exception, & Execution Reorder (Docs-Only) (2027-01-01)
- Done: Recorded `ADR-019` in `docs/decisions.md` (append-only) and updated `tasks.md`, `progress.md`, and `docs/journal.md` (append-only) with zero code/test/data/model/deploy-config changes: retained Render Free + Neon (`ADR-018`; Railway & Back4app dropped), logged owner-reported external history as unverified, replaced "stop if card requested" for Render only (with mandatory pre-deploy pricing & billing-limit check), postponed T3.3 public deploy to final step (`T3.3` stays `IN PROGRESS`), unblocked `T4.1` before `T3.3` closes (must not depend on public web service; plan: GitHub Actions -> Neon), and locked order `T4.1` -> `T5.1`–`T5.3` -> Gate G3 -> frontend -> final deploy (`T5.4` in parallel; no frontend before G3).
- Files: `docs/decisions.md`, `tasks.md`, `progress.md`, `docs/journal.md`
- Verified by: `git status` -> clean (no untracked root `RiverMapWatch.html`); `gh pr list --state open` -> `0`; `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest -q` -> `139 passed` (`32` upstream warnings, exit `0`).
- Problems / open: Conflicts flagged for owner (`ADR-018`/`reports/t33_hosting_research.md` Render card/overage `$0.15/GB` risk vs `PRD.md` P11 free-only; `AGENTS.md` §9 `release` points & `main` schedule rule for `T5.4`; `T5.4` grouped in `PR9` vs parallel accumulation; stale `progress.md` mention of removed root `RiverMapWatch.html`; possible lingering Railway GitHub App webhook). `T4.1` not started; no PR opened.

### T3.3 Documentation Sync & Real-State Verification (Post-PR #9 & PR #10) (2026-12-28)
- Done: Audited real git branches/status, GitHub PRs/CI/Deployments, local SQLite DB, lint, tests, and default Render health URL; reconciled `progress.md`, `tasks.md`, `docs/decisions.md` (append-only), and `docs/journal.md` (append-only) after PR #9 (`acd571b`) & PR #10 (`e3c1838`) merges with zero code/model/data/config changes.
- Files: `progress.md`, `tasks.md`, `docs/decisions.md`, `docs/journal.md`
- Verified by: `git fetch --all --prune` -> `origin/develop`=`origin/main`=`acd571b`, `origin/release`=`e3c1838`, `0` open PRs (`10` merged), CI `52193308284` + GitGuardian `success`; `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest` -> `139 passed`; `curl https://tigris-plume-watch-api.onrender.com/api/v1/health` -> `HTTP/2 404` (`x-render-routing: no-server`).
- Problems / open: T3.3 stays `IN PROGRESS` (no verified HTTP `200` public `/api/v1/health`); GitHub recorded 2 failed `railway-app[bot]` deploys on `acd571b` (`00:56Z`, `01:07Z`) without a post-`ADR-018` hosting ADR; live Neon DB/password rotation, Render dashboard, & Railway logs `not verified`; untracked `RiverMapWatch.html` in root; local `main`/`release` refs lag at `fd01af5`.

### T3.3 Render Free + Neon PostgreSQL, Precomputation, LRU Cap, CORS, & Docker Deploy Skeleton (2026-12-28)
- Done: Corrected `reports/t33_hosting_research.md` from official pages (Koyeb free closed; Railway historical `$1/mo` vs Dec 4 `$5/mo`; Render & Neon limits/card rules), recorded `ADR-018`, split `PR8` -> `PR8a`/`PR8b`, added `pg8000==1.31.8` + Neon TLS/pooling + migration `0004_add_precomputed_tables`, safe read-only SQLite->Postgres copy, DB-backed precomputation (`health_summary`, `status_snapshot` incl. day-advanced zero-ML `STALE`, `april_2026_replay`, `11` curated native 10 m PNGs), `100 MB` LRU cap, read-only CORS, lazy ML/GIS imports, `Dockerfile` (`libexpat1`, `--workers 1`), `.dockerignore`, `render.yaml`, and opened PR #9 (`develop -> main`).
- Files: `Dockerfile`, `.dockerignore`, `render.yaml`, `pyproject.toml`, `.env.example`, `README.md`, `tasks.md`, `reports/t33_hosting_research.md`, `docs/{decisions,journal}.md`, `progress.md`, `src/tpw/{config,rules/rain_flag}.py`, `src/tpw/db/{__init__,models,session,migrate_data,precompute,migrations/env,migrations/versions/0004_add_precomputed_tables}.py`, `src/tpw/api/{app,preview,services}.py`, `scripts/{precompute_cache,copy_sqlite_to_postgres}.py`, `tests/test_{api,config,db,deploy}.py`
- Verified by: `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest -q` -> `139 passed`; real-DB parity (`0` ML fits, `0` S3 fetches, `11` previews `10.05 MB`) -> `/status` `32.8 ms` (`21.0 ms` `STALE`), `/replay` `31.0 ms`, preview `14.1 ms`/`8.3 ms`; Docker `--cpus=0.1 --memory=512m` (`950 MB` img) -> cold boot `35.22 s`, `77.32 MiB/512 MiB` RAM, `/health` `297 ms`, `/status` `308 ms`, `/replay` `398 ms`, preview `199–302 ms` (`PRECOMPUTED`) -> `99 ms` (`HIT`).
- Problems / open: Fixed missing `libexpat1` in `python:3.12-slim` caught during Docker smoke test; transient S3 `502` on `2026-04-24` recovered via retries. `WAITING FOR MERGE: PR #9` (`develop -> main`), then `main -> release` PR + Neon/Render deploy + live `/api/v1/health` verification to close T3.3.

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

*Older entries (`T0.1`–`T1.6`) archived in `docs/progress-archive.md` per `AGENTS.md` §8.*

## Gates
| Gate | Decision | Date |
|---|---|---|
| G1 | ADOPTED `M1` by owner (`ADR-011`): meets all `ADR-009` criteria and yields fewer non-event episodes than plain darkness thresholds at the same alert count on `2018-2025` (design set); does not detect more `wide` scenes or show clearly better precision; identical to plain thresholds on `2026` | 2026-12-27 |
| G2 | ADOPTED Option A by owner (`ADR-013`) & PRD F8 Arabic templates + `>=80% / <=2d` rain-availability rule APPROVED by owner (`ADR-014`): ungated image alerts (`M1 + pw>=0.50`) with independent rain `WATCH`; `7` alert periods outside Apr 2026, `5` valid Apr 2026 `CHECK_NOW`, `15/19` `wide`, `0/21` invalid | 2026-12-27 |
| G3 | WAITING ON OWNER (`T5.5`): `PR #12` (`T5.1`–`T5.3` + independent Pre-G3 audit) open for merge and explicit approval to begin frontend | - |
