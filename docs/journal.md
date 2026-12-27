# Engineering Journal: Tigris Plume Watch

Factual task-by-task log of development progress, problems and how they were solved, anomalies or unusual findings, and engineering decisions with their reasons.

**Rules (see `AGENTS.md` sections 2, 3, and 7):**
- Update this file with every completed task (append chronologically).
- Record only verified events, measurements, errors, and decisions that actually occurred. Never invent entries or retroactively add things that did not happen; write `None recorded.` if a category had nothing to report.
- All historical entries from `fd01af5` through `1370f00` were reconstructed strictly from `progress.md`, `git log`, `docs/decisions.md`, and committed reports under `reports/`.

## Entry Template
```markdown
### <Task ID> — <Title> (<date>, commit `<hash>`)
- **What was done:**
- **Problems & errors (and how solved):**
- **Anomalies / unusual findings:**
- **Decisions & reasons:**
```

### Presentation Decision Record Template (added 2026-12-27, required for every decision)
The owner uses `docs/journal.md` to prepare the project presentation (`AGENTS.md` section 7). Every decision recorded from `2026-12-27` onward must include all fields below (never delete or rewrite old entries; write `not recorded` / `None recorded.` if a field has no verified repo record):
```markdown
#### Decision: <ID / Short Title>
- **Date:** YYYY-MM-DD
- **What was decided and by whom:**
- **Why:**
- **Alternatives:**
- **Key numbers:**
- **Problems:**
- **Mistakes:**
- **Anomalies and limitations:**
- **Plain Arabic sentence (for a non-specialist):**
```
*Note: Historical task entries from `Init` (`fd01af5`) through `PR #6 Diagnostic Ablation` (`3ca0c5f`) are preserved verbatim below without deletion or rewriting; missing presentation fields for those past decisions are supplemented strictly from repo records in the `Retroactive Presentation Decision Supplement` section near the end of this file.*

---

## Project Initialization

### Init — Repository bootstrap with planning documents (2026-12-26, commit `fd01af5`)
- **What was done:** Initialized the repository with core planning and governance files (`AGENTS.md`, `PRD.md`, `tasks.md`, `README.md`, `LICENSE`, `.gitignore`).
- **Problems & errors (and how solved):** None recorded.
- **Anomalies / unusual findings:** None recorded.
- **Decisions & reasons:** Scoped the current phase strictly to backend, data, and AI (no frontend until Gate G3 approval) and enforced the three-branch Git workflow (`develop` -> `main` -> `release`, owner-only merges) in `AGENTS.md`.

---

## Milestone M0: Setup (PR #1, merged `8cf950d`)

### T0.1 — Workspace inventory (2026-12-26, commit `8cc8265`)
- **What was done:** Audited the gitignored local research workspace (`feasibility/`, `frozen_backtest_2018_2026.csv`, local STAC and Open-Meteo JSON caches, `COMPETITOR_REPORT.md`, `RESEARCH_LOG.md`), verified `1,001` rows in the reference backtest CSV (`890` valid, `80` alerts, `99` `SKIP_GLINT`, `10` `SKIP_LOW_WATER`, `2` `ERR`), confirmed private files are gitignored (`git check-ignore -v`), and logged reusable artifacts plus available CLI tools, skills, and MCP servers in `progress.md`.
- **Problems & errors (and how solved):**
  - `rg` (ripgrep) was not installed in the environment -> noted to use `grep` instead.
  - Existing feasibility script `feasibility/test_frozen_backtest_2018_2026.py` disabled TLS checks via `GDAL_HTTP_UNSAFESSL=YES` -> flagged for replacement with proper CA bundle TLS verification on port (completed in T1.2/T1.4).
- **Anomalies / unusual findings:**
  - `sat:relative_orbit` is absent (`None`) in Earth Search v1 STAC item properties -> noted that relative orbit must be parsed from `s2:datatake_id` or `s2:product_uri`.
  - `feasibility/.venv/` was an isolated legacy Python 3.12 virtualenv -> marked not to reuse directly.
- **Decisions & reasons:** Keep `feasibility/`, `COMPETITOR_REPORT.md`, and `RESEARCH_LOG.md` gitignored and never commit/publish them; enforce licence guardrails (do not copy code from unlicensed `JalNetra`, non-commercial `polymer` / `descubreplayas`, or GPL `acolite`; `OmniCloudMask` is MIT if needed later; Open-Meteo is CC BY 4.0 non-commercial and requires Forecast `past_days` to bridge ERA5 archive lag).

### T0.2 — Repo layout, pinned dependencies, lint, and tests (2026-12-26, commit `b8bbb4c`)
- **What was done:** Created the PRD P9 `src/tpw/{ingest,process,model,rules,api,bot,db}` package structure, central `src/tpw/config.py` with frozen B0 constants and provenance comments, pinned `pyproject.toml`, extended `.gitignore`, `.env.example`, README commands, and `tests/test_config.py`. Verified editable install, `ruff check .`, `pytest -q` (`12 passed`), and Python 3.11 dependency resolution via `uv pip compile --python-version 3.11`.
- **Problems & errors (and how solved):**
  - The legacy `feasibility/.venv` (Python 3.12) used `numpy 2.5.5` and `rasterio 1.5.2`, which do not resolve on Python 3.11 -> pinned exact versions compatible with both Python 3.11 and 3.12 (`numpy==2.4.6`, `rasterio==1.4.4`, etc.) and confirmed 3.11 resolution.
- **Anomalies / unusual findings:** None recorded.
- **Decisions & reasons:**
  - **ADR-001:** Pin exact Python 3.11/3.12-compatible versions in `pyproject.toml`, use `hatchling==1.33.0` (avoids `src/*.egg-info` artifacts on editable installs), and standardize outbound HTTP + FastAPI test client calls on `httpx==0.29.0` (avoids shipping both `requests` and `httpx`).
  - **ADR-002:** Centralize all domain constants (confluence BBOX, thresholds, Hamrin coordinates, provisional rain rule, uncalibrated ETA table, UTC / `Asia/Baghdad` timezones) in `src/tpw/config.py` with `pydantic-settings` (`TPW_` prefix) instead of importing from gitignored `feasibility/` scripts or scattering magic numbers.

### T0.3 — GitHub Actions CI workflow (2026-12-26, commit `30d5f44`)
- **What was done:** Added `.github/workflows/ci.yml` running `ruff check .` and `pytest -q` across Python `3.11` and `3.12` on pushes to `develop`, PRs to `main`, and `workflow_dispatch`. Verified green CI run (`gh run watch 51958522752 --exit-status` -> `completed` / `success` on both Python 3.11 and 3.12).
- **Problems & errors (and how solved):** None recorded.
- **Anomalies / unusual findings:** None recorded.
- **Decisions & reasons:**
  - **ADR-003:** Matrix-test both Python `3.11` and `3.12` with `permissions: contents: read` and pip caching keyed on `pyproject.toml` so developing locally on 3.12 cannot silently break Python 3.11 compatibility.

### T0.4 — Progress tracker and decisions log (2026-12-26, commit `37117ff`)
- **What was done:** Created `docs/decisions.md` (ADR-001 to ADR-003 plus verified licence table for all 17 direct/build dependencies), finalized `progress.md` per the `AGENTS.md` template, audited `git diff main..HEAD` for secrets/private files, and opened PR #1 (merged by owner in `8cf950d`).
- **Problems & errors (and how solved):** None recorded.
- **Anomalies / unusual findings:** None recorded.
- **Decisions & reasons:** Documented every direct and build dependency licence from installed metadata / PyPI in `docs/decisions.md` per `AGENTS.md` section 4.

---

## Milestone M1: Data (PR #2 merged `e834be3`, PR #3 merged `ca4dcd8`, PR #4 merged `9add9e0`)

### T1.1 — Database schema and first migration (2026-12-26, commit `d832b41`)
- **What was done:** Implemented all 8 PRD P8 SQLAlchemy tables (`scene`, `feature`, `label`, `rain_day`, `model_run`, `assessment`, `subscriber`, `alert`) with timezone-aware `UTCDateTime`, SQLite `PRAGMA foreign_keys=ON`, Alembic migration `0001_initial_schema`, and `tests/test_db.py`. Verified `ruff check .`, `pytest -v` (`16 passed`), and `alembic upgrade head` on an empty SQLite database (`0001_initial_schema (head)`).
- **Problems & errors (and how solved):** None recorded.
- **Anomalies / unusual findings:** None recorded.
- **Decisions & reasons:** Enforced `PRAGMA foreign_keys=ON` on SQLite connections and timezone-aware `UTCDateTime` columns to guarantee referential integrity and UTC storage (`AGENTS.md` section 7).

### T1.2 — Sentinel-2 catalog search and cached windowed download (2026-12-26, commit `be2a22f`)
- **What was done:** Added bounded-retry HTTP helper (`src/tpw/ingest/http.py`), Earth Search STAC search with POST/GET pagination, per-date lowest-cloud deduplication, relative orbit parsing (`R092`/`R135`), atomic local GeoTIFF window caching (`Resampling.bilinear` for reflectance, `Resampling.nearest` for `scl`), idempotent DB upsert with failure recording (`reject_reason`), CLI `scripts/ingest_sentinel2.py`, and offline tests (`22 passed`). Verified idempotent live STAC metadata smoke test (`2026-04-04`..`2026-04-08`: run 1 `inserted=3`, run 2 `skipped=3`).
- **Problems & errors (and how solved):**
  - Inside the local sandbox proxy (`CURL_CA_BUNDLE=/tmp/proxy_cert_*.pem`), GDAL's bundled libcurl failed TLS verification on remote S3 COGs when only `CURL_CA_BUNDLE` was passed to `rasterio.Env`, while `httpx` verified S3 over TLS cleanly. Strict TLS was kept enabled (no `GDAL_HTTP_UNSAFESSL=YES`); windowed reads were verified offline with synthetic GeoTIFFs in T1.2, and GDAL CA propagation was fixed in T1.4 (`GDAL_CURL_CA_BUNDLE`).
- **Anomalies / unusual findings:**
  - Confirmed `sat:relative_orbit` is missing in Earth Search v1 STAC items; relative orbit is extracted from `s2:product_uri` (`R092`/`R135`).
- **Decisions & reasons:**
  - **ADR-004 (Sentinel-2):** Use `Resampling.nearest` for categorical `scl` masks (prevents corrupting discrete class codes), `Resampling.bilinear` for reflectance bands, atomic single-band GeoTIFF writes with `manifest.json`, and strict TLS.

### T1.3 — Rain history and recent rain with gap reporting (2026-12-26, commit `687daac`)
- **What was done:** Verified Open-Meteo Forecast `past_days` parameters live, implemented `src/tpw/ingest/rain.py` and `scripts/ingest_rain.py` for Hamrin (`34.12N, 44.97E`) with ERA5 archive-over-forecast precedence, future-date guard (`max_date`), missing-date and `null`-value gap reporting, ADR-004, and offline tests (`27 passed`). Verified live smoke test (`2018-01-01`..`2026-12-26`, `--past-days 14`): `expected=3282`, `present=3282`, `archive_valid=3282`, `total_gaps=0` (run 2 `skipped=3297`). Opened PR #2 (merged by owner in `e834be3`).
- **Problems & errors (and how solved):** None recorded.
- **Anomalies / unusual findings:** Zero missing calendar dates and zero `null` values across all 3,282 ERA5 archive days (`2018-01-01`..`2026-12-26`).
- **Decisions & reasons:**
  - **ADR-004 (Rain):** Give ERA5 Archive (`open-meteo-archive`) strict precedence over Forecast `past_days` (`open-meteo-forecast`), block dates beyond `as_of_date` to prevent future leakage, and report both missing calendar dates and `null` values.

### T1.4 — Reproduce frozen baseline B0 (2026-12-26, commit `3bd8f81`)
- **What was done:** Fixed GDAL strict-TLS CA bundle propagation (`GDAL_CURL_CA_BUNDLE` in `build_gdal_env_options()`) and added incremental band caching with `manifest.json` merging in `src/tpw/ingest/sentinel2.py`. Ported the frozen B0 baseline into `src/tpw/process/baseline.py` and resumable batched runner `scripts/reproduce_baseline.py`. Cached (`data/sentinel2_cache`, 434 MB) and processed all `1,001` scenes (`2018-01-02`..`2026-12-23`) into `data/tpw.db` and wrote `reports/baseline_reproduction.md`. Verified `ruff check .`, `pytest -q` (`35 passed`), and exact parity against the reference CSV: `1,001/1,001` status matches (`890` valid, `80` alerts, `99` `SKIP_GLINT`, `10` `SKIP_LOW_WATER`, `2` `ERR`), `0` diffs, `max_abs_diff=0.0` across all 6 numeric columns, first April 2026 alert `2026-04-05` (`up_br=2192.2`, `dn/up=0.615`, `rz_dark=3.52`).
- **Problems & errors (and how solved):**
  - GDAL bundled libcurl TLS failure from T1.2 under the sandbox proxy -> resolved by passing `GDAL_CURL_CA_BUNDLE` alongside `CURL_CA_BUNDLE` inside `rasterio.Env`, preserving strict TLS without `GDAL_HTTP_UNSAFESSL=YES`.
  - Adding new bands in later tasks would otherwise re-fetch already-cached bands -> resolved by adding incremental band caching and merging `manifest.json` in `download_scene_window()`.
- **Anomalies / unusual findings:**
  - Two 2018 scenes returned `ERR` (matching the reference CSV) due to requester-pays `s3://sentinel-s2-l2a/...jp2` paths in older Earth Search items.
  - `2026-04-04` (`S2A_38SMB_20260404_0_L2A`) was classified `SKIP_LOW_WATER`, while `2026-04-05` (`up_br=2192.2`) passed B0's `2200` brightness cap by only `7.8` units.
  - Annual B0 alert rates ranged widely from `1.9%` in 2021 (`2` alerts) to `26.6%` in 2018 (`21` alerts) and `17.7%` in 2019 (`17` alerts).
- **Decisions & reasons:** Preserved frozen PRD P4 constants verbatim in `src/tpw/config.py` so every subsequent detection change is benchmarked against an exact `0.0`-diff B0 reproduction.

### T1.5 — Blind offline label pack generator (2026-12-26, commit `8ac55bb`)
- **What was done:** Implemented deterministic stratified PRD P5 sampling and PNG chip rendering (`src/tpw/process/label_pack.py`, `scripts/build_label_pack.py`), incrementally cached the `blue` band for 200 unique scenes, and generated `data/label_pack/` (220 anonymous shuffled side-by-side True Color RGB + `NDWI > 0.02` water-contrast chips: 80 alerts + 120 non-alerts stratified across all 9 years `12–16/yr` and all 12 months `9–12/mo` + 20 blind relabel duplicates; blank `labels.csv`, separate `_blind_key.json`, `README_LABELING.md`). Verified `ruff check .`, `pytest -v` (`38 passed`), audit script (`0` score/date/ID leaks, `0` prefilled labels), and visual inspection of `chip_001.png`. Opened PR #3 (merged by owner in `ca4dcd8`).
- **Problems & errors (and how solved):** None recorded.
- **Anomalies / unusual findings:** None recorded.
- **Decisions & reasons:** Kept `labels.csv` completely blank and isolated scene IDs, dates, and B0 scores in `_blind_key.json` so labeling remains blind to model outputs and calendar dates.

### ADR-005 — Owner-authorised one-time AI labeling override (2026-12-26, commit `0d966e0`, merge `48b9888`)
- **What was done:** Recorded ADR-005 in `docs/decisions.md` after the owner (Islam) granted a one-time override of the "agent never labels" rule for `data/label_pack` due to time constraints. Five independent fresh subagent rounds in different random chip orders (seeds `1101, 2202, 3303, 4404, 5505`) visually inspected all 220 PNGs (`data/label_pack/rounds/round_1.csv`..`round_5.csv`) without access to metadata, scores, or pixel-threshold scripts. A merge script produced `data/label_pack/labels_ai.csv` (`>=4/5` consensus else `uncertain`, SHA-256 `4a751bac0d61a9bf531be4f75b6adb762d4a6f79538ef0e10031a7e3b3de241e`) without modifying `labels.csv`, and created owner review sheets (`review_sheet_ai.md`/`.csv`) for all 20 `wide` and 57 disputed chips. Merged `origin/main` into `develop` (`48b9888`) without rebasing to preserve `0d966e0`.
- **Problems & errors (and how solved):**
  - Raw within-round agreement on the 20 blind duplicate pairs was `20/20` (`100%`) in every round -> inspecting written reasons exposed within-context memory inflation (each 220-chip subagent session recognized identical PNGs seen earlier in the same run). Solved by measuring memory-free cross-round duplicate agreement ($R_i$ on Copy A vs $R_j$ on Copy B, $i \ne j$): `278/400` (`69.5%`), and requiring explicit disclosure in every downstream report.
  - Local commit `0d966e0` existed on `develop` before pulling merged PR #3 from `origin/main` -> resolved cleanly with a regular merge (`48b9888`) instead of rebasing `develop` (`AGENTS.md` section 9).
- **Anomalies / unusual findings:**
  - `57/220` (`25.9%`) chips failed to reach `>=4/5` consensus and became `uncertain` (`163/220` = `74.1%` reached consensus; `119/220` unanimous `5/5`). Across 5 rounds, Fleiss' kappa was `0.6263` (5-class), `0.7345` (`wide` vs other), `0.8282` (`invalid` vs valid); mean pairwise agreement `75.1%` (mean Cohen's kappa `0.6284`).
- **Decisions & reasons:**
  - **ADR-005:** Used 5 independent visual voting rounds instead of a single AI pass (to quantify ambiguity) or pixel-threshold code (circular with the detector under test), preserved blank `labels.csv`, mandated labeling all downstream metrics as provisional **AI labels, not ground truth**, and kept "agent never labels" strictly enforced for all other tasks.

### T1.6 — Import provisional AI labels, relabel agreement, and `wide` date spread (2026-12-26, commit `64ae470`)
- **What was done:** Added Alembic migration `0002_add_label_source` (`label.source`, `label.notes`), updated `PRD.md` (P5 D4, P8) and `tasks.md` (T1.6) to document provisional ADR-005 AI labels, implemented `src/tpw/process/labels.py` and `scripts/import_labels.py`, imported 220 rows from `data/label_pack/labels_ai.csv` (`source=ai_consensus_5round`) into `data/tpw.db`, and generated `reports/labels_summary.md`. Verified `ruff check .`, `pytest -v` (`41 passed`), and idempotent re-run (run 1 `inserted=220`, run 2 `inserted=0 updated=0`).
- **Problems & errors (and how solved):** None recorded.
- **Anomalies / unusual findings:**
  - Provisional AI unique pass-1 counts (`N=200`, not human ground truth): `invalid=21`, `normal=90`, `narrow=20`, `wide=19`, `uncertain=50`.
  - Of the 19 unique `wide` scenes, **13 fell outside April 2026** (`2018-07`: 1, `2018-08`: 3, `2019-01`: 1, `2019-02`: 7, `2019-04`: 1) and **6 fell in April 2026**.
  - `2026-04-04` (`S2A_38SMB_20260404_0_L2A`, B0 `SKIP_LOW_WATER` haze/dust scene from the non-alert stratum) was labeled `wide` by AI consensus -> flagged for owner human verification.
  - `10` of `21` labeled `invalid` scenes originated from the B0 alert stratum.
- **Decisions & reasons:** Added explicit `label.source` (`owner_manual` / `ai_consensus_5round`) and `label.notes` columns via migration `0002_add_label_source` and updated `PRD.md`/`tasks.md` so provisional AI labels remain auditable and distinct from future owner labels.

---

## Milestone M2: Detection (PR #4 merged `9add9e0`; PR #5 in progress)

### T2.1 — PRD P10 evaluation harness for B0 and B1 (2026-12-26, commit `8293e2c`)
- **What was done:** Populated 3,282 Hamrin rain days (`total_gaps=0`) in `data/tpw.db`, built the reusable PRD P10 evaluation harness (`src/tpw/model/eval.py`, `scripts/run_eval.py`) with 7-day episode clustering, strictly causal B1 rain-only baseline, boundary-guarded LOYO splits (`9` folds, `15` scene-fold exclusions), past-only April 2026 replay (`9` causal dates), dual `wide` metrics, and chronological `wide` date spread. Logged ADR-006, generated `reports/eval.md`, verified `ruff check .` and `pytest -v` (`46 passed`), and opened PR #4 (merged by owner in `9add9e0`).
- **Problems & errors (and how solved):**
  - A simple 14-day rolling rainfall sum fell to `88.5 mm` (`< 100 mm`) on `2026-04-05` even though `204.3 mm` fell during March 15–31 -> resolved per PRD F6 by computing trailing 17-day sum `[d-16..d]` and alerting if it reached `>= 100.0 mm` on any day in the prior 14 days `[d-13..d]`, keeping B1 strictly causal (verified by offline no-future-leakage test).
- **Anomalies / unusual findings:**
  - *(All `wide` metrics below use provisional ADR-005 AI labels, not human ground truth; April 2026 is the only documented fish-kill event.)*
  - **B0:** `43` non-event episodes (`4.78/yr`), `111/1001` (`11.1%`) detector-invalid share, alerted on `10/21` labeled `invalid` scenes, hit `2026-04-05` (`+0 d`), `wide` P/R `0.346 / 0.947` (Mode A excl. `uncertain`) and `0.225 / 0.947` (Mode B `uncertain` as non-`wide`), missing only `2026-04-04` (`SKIP_LOW_WATER`).
  - **B1:** `4` non-event episodes (`0.44/yr`: Feb–Mar 2018, Dec 2018, Feb–Mar 2024, Dec 2025–Jan 2026), April 2026 event episode started `2026-03-22` (`-14 d`, active through `2026-04-20`), `wide` P/R `0.273 / 0.158` (`3/19`: missed all 13 2018–2019 `wide` scenes and late-April `2026-04-22/24/30`).
- **Decisions & reasons:**
  - **ADR-006:** Standardized causal B1 (`17d >= 100 mm` in prior `14d`), `<= 7`-day episode clustering and LOYO boundary guard (prevents splitting cross-year episodes across train/test folds), and dual `wide` metrics (Mode A excluding `uncertain` + Mode B treating `uncertain` as non-`wide`) so the 50 disputed AI-labeled scenes neither inflate nor hide precision.

### Pre-PR5 Investigation — 2018 & 2019 `wide` AI-labeled scenes (2026-12-26, commit `1370f00`)
- **What was done:** Synced `develop` with merged PR #4 (`9add9e0`), inspected all 13 non-2026 `wide` scenes against Hamrin and confluence ERA5 rainfall, max temperature, relative orbit, visual review boards (`data/review/wide_board_2018_vs_ref2026.png`, `data/review/wide_board_2019.png`, gitignored), and verified external reports (HRW, UN OCHA, Euronews Arabic, Baghdad Today, Al Jazeera, UNICEF, Save the Tigris, Applied Water Science, WHO EMRO, Al-Sabah). Documented findings in `reports/wide_2018_2019_investigation.md` without modifying any labels.
- **Problems & errors (and how solved):** None recorded.
- **Anomalies / unusual findings:**
  - The 13 non-2026 `wide` scenes separated cleanly into **two physically distinct regimes**:
    - **Winter–Spring 2019 (9 scenes: 8 in Jan–Feb 2019 + `2019-04-04`):** Consistent with heavy seasonal rainfall (`454.6 mm` Nov 2018–Apr 2019; `43.8 mm` on 27–28 Jan 2019; `89.7 mm` 17d / `124.8 mm` 30d before `2019-04-04`) and regional/weekly reports (Iraqi MoHE weekly water-quality bulletins for 8–14 & 15–21 Feb 2019 cited via HRW linking Tigris contamination to rain/flooding sweeping Al-Rustamiyah sewage into Diyala/Tigris; OCHA flood updates and Baghdad Today reporting Lake Hamrin `+330 million m³` above design capacity on 5 Apr 2019) — **not verified per scene** and with no documented Wasit mass fish kill. B1 (`17d >= 100 mm`) did not fire because rain arrived in consecutive waves (`17d` peaked at `62.7 mm` in Jan–Feb and `89.7 mm` in early Apr, `10.3 mm` below threshold). Partial NW clouds appeared on `2019-02-18`.
    - **Summer 2018 (4 scenes: `2018-07-18`, `2018-08-02`, `2018-08-05`, `2018-08-10`):** Zero-rain severe drought (`0.0 mm` prior 30d, `41.2–45.6 °C`), no documented acute Jul–Aug confluence incident (the 2018 Iraqi mass fish kill occurred later in late Oct–Nov 2018 primarily on the Euphrates/Babil). Two `R135` scenes (`2018-08-05`, `2018-08-10`) showed strong directional specular sunglint on the east–west upstream Tigris reach inflating `dn/up` (`0.540`, `0.398`), while two `R092` scenes (`2018-07-18`, `2018-08-02`) showed narrow dark drought-summer water; all four had `4/5` AI votes (none unanimous `5/5`).
- **Decisions & reasons:** Kept all `labels_ai.csv` labels untouched (ADR-005 label freeze) and used these findings to focus PR5 design: pixel-level SCL + river-channel mask (T2.2), directional sunglint handling that protects turbid flood `2026-04-05` (`up_br=2192.2`) (T2.3), and plume-width F4 distinguishing full-channel plumes from narrow east-bank ribbons and upstream glint bias (T2.4).

### T2.2 — Water polygon and SCL screening (2026-12-27)
- **What was done:** Incrementally cached `scl.tif` and `swir16.tif` windows for all `999` local Sentinel-2 scenes (`0` errors, atomic writes). Built static pre-2026 (`2018-2025`, `<5%` cloud) WGS84 Tigris channel corridor polygons (`UPSTREAM_WATER_POLYGON_WGS84`, `DOWNSTREAM_WATER_POLYGON_WGS84`) in `src/tpw/config.py`, implemented `src/tpw/process/screening.py`, `scripts/run_screening.py`, and 9 offline unit tests in `tests/test_screening.py`, persisted `1,001` `screen_t22` feature rows in `data/tpw.db` without mutating frozen `b0`, logged ADR-007, and generated `reports/screening_t22.md`.
- **Problems & errors (and how solved):**
  - Initial `NDWI > 0.02`-only masking inside `DOWNSTREAM_WATER_POLYGON_WGS84` yielded `DN px = 0` (`SKIP_LOW_WATER`) on `2026-04-05`, delaying April 2026 first alert to `2026-04-07`. Diagnostic inspection showed haze + heavy sediment/plume drove in-channel `NDWI` negative (`-0.28`), while B0's `116` DN pixels had actually been an off-channel flooded pond (`rows 241..253, cols 98..115`). Resolved by combining `(NDWI > 0.02) | (SCL == 6)` inside the static river polygon (`790` real river pixels on `2026-04-05`, `791` on `2026-04-04`).
  - Two cloud-shadow `invalid` scenes (`2019-02-01`, `2023-02-25`) initially passed corridor SCL screening because Sen2Cor kept shadowed river water as `SCL=6` while flagging `17.7–19.6%` of surrounding `DN_SLICE` farmland as `SCL=3` (vs `<= 1.0%` on all 19 `wide` scenes). Resolved by adding `max_reach_shadow_frac=0.10` -> `SKIP_CLOUD_SHADOW_SCL`.
  - Test fixture in `tests/test_screening.py` initially hit SQLite `IntegrityError` (`FOREIGN KEY constraint failed`) before adding `session.flush()` after `Scene` insertion; fixed immediately.
- **Anomalies / unusual findings:**
  - Sen2Cor classifies up to ~35% of real jet-black Diyala plumes (e.g., `2019-04-04`: `327` `SCL=2` vs `615` `SCL=6` pixels) as `SCL=2` (Dark Area), confirming `SCL=2` must NOT be masked.
  - Across `1,001` scenes, T2.2 reduced valid scenes from `890` to `862` (`58 SKIP_CLOUD_SCL`, `2 SKIP_CLOUD_SHADOW_SCL`, `77 SKIP_GLINT`, `2 ERR`), cut non-event alert episodes from `43` (`4.78/yr`) to `38` (`4.22/yr`), caught cloudy `2026-04-12` (`SKIP_CLOUD_SCL`), recovered `2026-04-04` (`dn/up=0.639`, `rz=3.298`) and true in-channel `2026-04-05` (`dn/up=0.555`, `rz=4.099`, `up_br=2130`), improved `wide` Mode A precision `0.346 -> 0.425` (`R=0.895`), and cut alerts on labeled `invalid` from `10/21` to `6/21` — with `0/6` remaining alerts having cloud cover `>= 5%` (all 6 are `0.0–0.2%` cloud summer `R135` sunglint scenes).
- **Decisions & reasons:**
  - **ADR-007:** Adopted static pre-2026 WGS84 river polygons + `((NDWI > 0.02) | (SCL == 6)) & scl_valid` + adjacent-reach `SCL=3` shadow screening (`>10%`), and formally deferred `OmniCloudMask` because zero visible cloud or cloud-shadow errors remained on labeled `invalid` alerts.

### T2.3 — Glint correction experiment (2026-12-27)
- **What was done:** Implemented clean-room pure-NumPy sunglint correction methods (`swir_direct`, `swir_floor`, `hedley_swir`, `hedley_nir`, plus asymmetric SWIR16 specular-glint screening) in `src/tpw/process/glint.py`, added 7 offline unit tests in `tests/test_glint.py`, built `scripts/run_glint_experiment.py`, evaluated all 6 arms plus frozen B0 through the T2.1 PRD P10 harness across all `1,001` scenes, persisted `1,001` `glint_t23` feature rows in `data/tpw.db`, logged ADR-008 (**KEEP**), and wrote `reports/glint_experiment_t23.md`.
- **Problems & errors (and how solved):**
  - Raw `swir_direct` (`vis - swir16` without subtracting the scene water SWIR floor) failed badly: uniform atmospheric dust/haze (`up_swir=1343`, `dn_swir=1355` on `2026-04-05`) collapsed `dn_br` to `0.0` and raised non-event alert episodes to `59` (`6.56/yr`). Solved by using per-scene excess SWIR above the 5th water percentile (`swir - p5(swir)`) inside Hedley et al. (2005) OLS regression (`hedley_swir`).
  - Pure `hedley_swir` alone rescued extreme nonlinear mirror-glint scene `2026-05-10` (`dSWIR=+1194.5`) below the `2200` brightness cap into a false alert (`2/21` remaining invalid alerts alongside `2018-07-16`, `dSWIR=+732`). Solved by adding an asymmetric SWIR16 safety guard (`|up_swir - dn_swir| > 400.0` -> `SKIP_GLINT_ASYMMETRIC`), leaving uniform haze (`|dSWIR| <= 50`) intact while cutting labeled-`invalid` alerts to `0/21`.
- **Anomalies / unusual findings:**
  - `2026-04-05` has nearly identical UP and DN SWIR16 reflectance (`1343.0` vs `1355.0`, `delta_swir=-12.0`), proving its high brightness (`up_br=2128.5`) was uniform haze + turbid flood water rather than directional sunglint — unlike summer `R135` glint scenes (`delta_swir=+534..+1195`).
  - `2026-04-30` (`R135`) showed `delta_swir=+447.0` (`up_swir=604`, `dn_swir=157`); under pure `hedley_swir` its contrast shifted to `0.929` (`NORMAL`), and under `hedley_swir_asym400` it was flagged `SKIP_GLINT_ASYMMETRIC`.
  - Overall (`N=1,001`, provisional ADR-005 AI labels): selected `hedley_swir_asym400` cut non-event alert episodes from `43` (`4.78/yr`, B0) and `38` (`4.22/yr`, T2.2) to `18` (`2.00/yr`, `-58.1%` vs B0, `-52.6%` vs T2.2), reduced labeled-`invalid` alerts to `0/21`, raised `wide` Mode A/B precision to `0.516 / 0.400` at `0.842` recall, and preserved `2026-04-05` (`dn/up=0.550`, `rz_dark=4.146`) with April 2026 first alert on `2026-04-04`.
- **Decisions & reasons:**
  - **ADR-008:** **KEEP** `hedley_swir` with `GLINT_MAX_DELTA_SWIR=400.0` because it passed the T2.3 gate decisively (large drop in false-alarm episodes and `0/21` invalid alerts while keeping `2026-04-05` rock-solid). Rejected `swir_direct`, `hedley_nir`, fixed-gain `swir_floor`, and unguarded `hedley_swir`.

### T2.4 — Cross-river plume width (F4) (2026-12-27)
- **What was done:** Added centralized transect constants in `src/tpw/config.py`, implemented `src/tpw/process/plume_width.py` (`build_downstream_transects`, `sample_transect_pixels`, `compute_plume_width`, `persist_plume_width_results`), added 6 offline unit tests in `tests/test_plume_width.py` covering synthetic normal, narrow, wide, cloud-masked, and DB-persistence cases, built `scripts/run_plume_width.py`, persisted `1,001` `plume_width_t24` feature rows (`861` valid) in `data/tpw.db`, updated `README.md`, and generated `reports/plume_width_t24.md` comparing Summer 2018 vs April 2026 (plus Winter–Spring 2019 and pre-2026 class separation).
- **Problems & errors (and how solved):**
  - Persistent pre-2026 water mapping (`river_occ_2018_2025.png`) revealed two mid-river islands inside `DN_SLICE` (a small sandbar at `rows 215-224` and a large split island at `rows 272-297`). Resolved by placing all 10 perpendicular transects strictly across the unobstructed single-channel reach (`rows 228..266`, verified visually via `data/review/transects_overlay.png`).
  - Testing near-confluence transects (`rows 178..208`) vs downstream single-channel transects (`rows 228..266`) showed that immediate post-confluence transects had poor `narrow` vs `wide` separation (plume still hugging bend), whereas `rows 228..266` better ordered class medians (while substantial scene-level overlap remains, audited in `reports/plume_width_t24.md`).
  - Using a mild `0.85` brightness ratio threshold inflated narrow summer plumes (`0.655` median); raising the darkness threshold to `0.75` (`>= 25%` darker than upstream reference) better ordered strictly pre-2026 (`2018-2025`) provisional AI class medians (`normal 0.000`, `narrow 0.443`, `wide 0.710`), while substantial individual scene overlap remains across classes (reported explicitly in `reports/plume_width_t24.md`).
- **Anomalies / unusual findings:**
  - *(Class metrics use provisional ADR-005 AI labels, not human ground truth.)*
  - **Summer 2018 vs April 2026:** Valid Summer 2018 scenes (`n=36`) had median `plume_width_fraction = 0.259 [0.04, 0.51]` (`narrow` subset `0.472 [0.35, 0.64]`, B0-alert subset `0.550 [0.41, 0.69]`, `contiguous = 0.441`, `west_half = 0.309`), whereas April 2026 `wide` scenes (`n=5`) had median `0.789 [0.58, 0.93]` (`contiguous = 0.694`, `west_half = 0.500`), peaking at `1.000` on `2026-04-04` and `0.933` on `2026-04-05` before narrowing to `0.463` on `2026-04-14` (`narrow`) and `0.314` on `2026-04-17`. Winter–Spring 2019 `wide` scenes (`n=8`, consistent with heavy rain & regional reports, not verified per scene) showed median `0.850 [0.67, 1.00]` (`contiguous = 0.833`, `west_half = 0.700`).
  - **Explicit scene-level class overlap:** `narrow` (`0.1181..0.7500`) and `wide` (`0.0417..1.0000`) overlap substantially (`6/19` `narrow` scenes reach `>= 0.5729`, peaking at `0.7500` on `2018-08-12` and `2018-09-21`; `9/16` `wide` scenes fall `<= 0.7500`, including low-contrast outlier `2019-04-04` at `0.0417` because its overall `dn/up=0.784` sits above the `0.75` pixel cutoff); `normal` (`0.0000..0.3030`) and `narrow` overlap on `5/82` `normal` scenes and `4/19` `narrow` scenes (`[0.1181, 0.3030]`).
- **Decisions & reasons:** Place the 10 F4 transects across the island-free `rows 228..266` reach inside `DOWNSTREAM_WATER_POLYGON_WGS84`, compute on T2.2+T2.3 screened/deglinted reflectance at `PLUME_DARK_RATIO_THRESHOLD = 0.75`, and emit `plume_width_fraction`, `contiguous_width_fraction`, `west_half_dark_fraction`, and `east_half_dark_fraction` for M2 modeling in T2.5.

### PR #5 Review Fixes — Strict `2018-2025` Cap Selection, Plume-Width Overlap Audit, 2019 Wording, & G1 Dual-Baseline Proposal (2026-12-27)
- **What was done:** Addressed all 5 owner review items on `develop` (PR #5) without modifying any labels or `PRD.md`: (1) refactored `scripts/run_glint_experiment.py` and `reports/glint_experiment_t23.md` to select the SWIR16 asymmetry cap (`400`) strictly on `2018-2025` (`N=878`) and report held-out `2026` (`N=123`) once alongside the full `300/400/500/600/none` table (valid, rejected, non-event episodes, and exact rejected April 2026 and `wide` scenes); (2) confirmed `400` was not adjusted to keep `2026-04-30`; (3) removed every "no overlap"/"non-overlapping" plume-width claim in `src/tpw/config.py`, `scripts/run_plume_width.py`, `reports/plume_width_t24.md`, `docs/journal.md`, and `progress.md`, and added an explicit Class Overlap Audit listing all overlapping scenes; (4) reworded all 2019 findings across `reports/wide_2018_2019_investigation.md`, `reports/glint_experiment_t23.md`, `reports/plume_width_t24.md`, `docs/decisions.md`, and `docs/journal.md` to state "consistent with seasonal rainfall and regional/weekly reports, not verified per scene"; (5) added the proposed Gate G1 dual-baseline comparison (`B0` frozen `43` vs `B0-prep` preprocessing-only `18`) in `docs/decisions.md` and `reports/glint_experiment_t23.md` pending owner approval (`PRD.md` untouched).
- **Problems & errors (and how solved):**
  - Earlier T2.3 cap sweep mixed `2018-2026` in one table and earlier T2.4 summaries cited non-overlapping IQRs while hiding substantial scene-level overlap (`6/19` `narrow` scenes reaching `>= 0.5729`, `9/16` `wide` scenes `<= 0.7500`, `2019-04-04` at `0.0417`). Corrected by strict `2018-2025` vs held-out `2026` split tables and full scene-level overlap tables.
- **Anomalies / unusual findings:**
  - Strictly on `2018-2025` (`N=878`), `cap=400` independently won over `300/500/600/none` (`753` valid, `125` rejected [`50` asym], `17` non-event episodes [`2.12/yr`], `0/19` invalid alerts, `wide` P/R `0.440/0.846` Mode A & `0.333/0.846` Mode B, rejecting `0` extra `2018-2025` `wide` scenes). Reporting `2026` once afterward yielded `108/123` valid, `15` rejected, `1` non-event episode, `0/2` invalid alerts, `2026-04-05` preserved, and `2026-04-30` (`dSWIR=+447`) rejected as `SKIP_GLINT_ASYMMETRIC`.
- **Decisions & reasons:** Updated ADR-008 with the strict `2018-2025` selection evidence and logged a draft G1 dual-baseline proposal (`B0` vs `B0-prep`) without modifying `PRD.md` until owner approval.

### Pre-T2.5 — Sync After PR #5 Merge, Lock Gate G1 Criteria (`ADR-009`), & Fix 2019 Board Subtitle (2026-12-27)
- **What was done:** Fast-forwarded `develop` to merged PR #5 (`90e5086`), fixed the `"documented"` subtitle on the 2019 visual review board (`data/review/wide_board_2019.png` and its artifact copy) to read `"consistent with seasonal rain & regional/weekly reports (not verified per scene)"`, and locked the owner-approved Gate G1 adoption criteria in `PRD.md` P10 and `docs/decisions.md` (`ADR-009`) **before** building or running any T2.5 model.
- **Problems & errors (and how solved):** None recorded.
- **Anomalies / unusual findings:** None recorded.
- **Decisions & reasons:** **ADR-009:** Keep original `B0` target (`>= 50%` fewer non-event episodes than `43` + `2026-04-05` alert), add `B0-prep` (`18` non-event episodes, `861` valid scenes, `16/19` `wide`, `0/21` invalid alerts), and adopt an ML model over `B0-prep` ONLY if ALL five hold: `non-event episodes <= 14`, `alert on 2026-04-05`, `wide detected >= 16/19`, `0 alerts on labeled invalid`, and `valid scenes >= 861`. If none pass, keep `B0-prep` honestly without tuning after seeing April 2026.

### T2.5 — Canonical F3 Feature Table & Locked Unsupervised Anomaly Models `M1`–`M3` (2026-12-27, commit `91242ae`)
- **What was done:** Implemented `src/tpw/process/features.py` (`f3_v1`, reproducible directly from `scene_id`, combining T2.2 screening, T2.3 deglinted brightness/contrast, Lacaux NDTI turbidity shift `ndti_shift = dn_ndti - up_ndti`, T2.4 plume width F4, month/orbit/platform metadata, and strictly causal Hamrin rain sums) + `scripts/build_features.py` (persisted `1,001` `f3_v1` rows, `861` valid, `0` nulls on valid rows) + `tests/test_features.py` (`4` offline tests including strict future-rain mutation test). Designed `M1`, `M2`, `M3` (plus ablations `M1_raw_f3`, `M3_b1_gated`) strictly on `2018-2025` LOYO (`N=878`, zero `2026` data loaded) in `src/tpw/model/detector.py` + `scripts/run_g1_eval.py`, verified `77` offline tests including LOYO boundary-guard mutation, LOYO test-fold mutation, past-only future-mutation, brightening-direction guard, and Gate G1 criteria unit tests (`tests/test_detector.py`), and committed locked code (`91242ae`) **before** evaluating on `2026`.
- **Problems & errors (and how solved):**
  - Initial `tests/test_features.py` imported `CONFLUENCE_BBOX_WGS84` instead of `CONFLUENCE_BBOX`; corrected immediately.
  - `IsolationForest(n_jobs=-1)` spawned repeated `loky` worker pools inside LOYO loops; switched to `n_jobs=1` for deterministic, lower-overhead single-thread execution.
  - Naive 9-feature untransformed `IsolationForest` (`M1_raw_f3`) isolated normal seasonal/river-stage outliers and achieved only `3/13` pre-2026 `wide` detection; retained as a documented failure ablation (`PRD P10`) and replaced with monotonically directional positive-tail features (`darkening_pos`, `seasonal_darkening_pos`, `ndti_shift_pos`) + training-fold median/MAD darkening direction guard (`rz_train >= 1.5`).
  - Adding `up_br`/`dn_br` into `M2` diluted low-contrast `2019-04-04` (`wide`, `dn/up=0.784`, `ndti_shift=+0.1592`, `pw=0.042`) on `2018-2025` LOYO (`10/13` vs `11/13`); dropping raw two-sided brightness from the directional ladder gave `11/11` valid `2018-2025` `wide` detection across all 5 seeds (`42..46`) with zero seed variance on `M1` and `M2` at `contamination_q=0.03`.
- **Anomalies / unusual findings:**
  - Strictly on `2018-2025`, `ndti_shift` (`(red - green)/(red + green)` downstream minus upstream) separated class medians between wet-season/turbid `wide` plumes (`+0.064`, peaking at `+0.1592` on `2019-04-04`) vs `normal` (`-0.010`) and dry-summer `narrow` water (`-0.014`).
  - Without the training-fold darkening guard (`rz_train >= 1.5`), adding rain into `M3` triggered `1–2` alerts on labeled `normal` rainy days (`g>=0.0`); requiring `rz_train >= 1.5` eliminated all `normal` and `invalid` alerts across `M1`–`M3`.
- **Decisions & reasons:** Locked `MODEL_N_ESTIMATORS=300`, `MODEL_RANDOM_STATE=42`, `MODEL_CONTAMINATION_Q=0.03`, `MODEL_MIN_DARKENING_RZ=1.5`, and the nested `M1 -> M2 -> M3` feature ladder in `src/tpw/config.py` and `src/tpw/model/detector.py` strictly from `2018-2025` LOYO before running `2026`.

### T2.6 — Gate G1 Once-Only Evaluation (`2018-2026` LOYO + Causal April 2026 Replay) & Fresh Leakage Review (2026-12-27)
- **What was done:** Executed locked `.venv/bin/python scripts/run_g1_eval.py` **once** across `2018-2026` (`N=1,001`), persisted all 5 versioned `ModelRun` rows into `data/tpw.db` (PRD P6 F5/P8), wrote `reports/g1_evaluation.md` (dual-baseline comparison vs `B0` and `B0-prep`, ADR-009 pass/fail matrix, yearly episode breakdown, strictly causal April 2026 past-only replay, and concrete failure examples), logged `ADR-010`, updated `README.md`, and ran an independent adversarial reviewer subagent (`g1-leakage-reviewer`) per `AGENTS.md` §6 to audit for leakage and unsupported claims. Zero model parameters, features, or thresholds were changed after viewing `2026` results.
- **Problems & errors (and how solved):**
  - Fresh independent leakage & claims review (`g1-leakage-reviewer`) found **0 CRITICAL** code/leakage issues and flagged **4 MODERATE + 4 MINOR** reporting/disclosure items: (M1) disclose `2018–2025` design-set label-guided optimism vs `2026` excluded from T2.5 fitting; (M2) disclose shared T2.2/T2.3 screening provenance (`BASELINE_GLINT_MAX_BRIGHTNESS=2200.0` from PRD P4 & `SCL=6` fallback from ADR-007) inside `reports/g1_evaluation.md`; (M3) explain `M2 vs M1` in §6 including `M2`'s `2018-08-02..2018-09-09` episode-bridging artifact masking `2018-04-02`; (M4) correct `M3_b1_gated` 2019 peak-rain range from `62.7–89.7 mm` to exact `61.0–89.7 mm` and list all suppressed `wide` cohorts (2019, Summer 2018, late-Apr 2026); (m1–m4) clarify `PENDING OWNER APPROVAL` wording, dynamic denominators (`inv/20` on `2018–2025` rather than hardcoded `/19`), ADR-005 `20/20` duplicate contrast, and add label-shuffle invariance + past-only Apr 5 failure tests in `tests/test_detector.py`. Fixed all 8 items cleanly without altering any locked model parameter or threshold.
- **Anomalies / unusual findings:**
  - *(Provisional ADR-005 AI labels; single documented April 2026 event.)*
  - On the first and only `2018-2026` run, **`M1`, `M2`, and `M3` ALL passed all five locked ADR-009 Gate G1 criteria**:
    - **`M1`** (lead simplest candidate): `10` non-event episodes (`1.11/yr`, `-76.7%` vs `B0` `43`, `-44.4%` vs `B0-prep` `18`), `33` alerts, `2026-04-05` = `True` (LOYO & past-only; first alert `2026-04-04`), `16/19` `wide` (`P_A=0.571`, `P_B=0.500`), `0/21` invalid alerts, `861/1001` valid. Achieved `0` non-event episodes in 6 of 9 years (`2020`, `2021`, `2022`, `2023`, `2024`, and non-April `2026`), and correctly skipped fading `narrow` scene `2026-04-14` (`False`, while `B0-prep` and `M3` alerted).
    - **`M2`** (`M1` + plume width F4): `10` non-event episodes (`1.11/yr`), `35` alerts, `2026-04-05` = `True/True`, `16/19` `wide` (`P_A=0.552`, `P_B=0.485`), `0/21` invalid, `861` valid -> **PASS**, but did not improve over `M1` because Summer 2018 `narrow` scenes reach `0.58–0.75` width (overlapping `wide`, T2.4 Section 4) and `M2` tied `M1` at `10` episodes only by bridging `2018-08-02..2018-09-09` while adding a false alarm on `2018-04-02`.
    - **`M3`** (`M2` + causal rain): `11` non-event episodes (`1.22/yr`), `36` alerts, `2026-04-05` = `True/True`, `16/19` `wide`, `0/21` invalid, `861` valid -> **PASS**, slightly noisier than `M1`/`M2` and fired on `2026-04-14` (`narrow`).
    - **Failed ablations:** `M1_raw_f3` (`8` ep, `6/19` `wide` -> FAIL) and `M3_b1_gated` (`0` ep, `3/19` `wide` -> FAIL, drops all 2019 wet scenes [`61.0–89.7 mm`], Summer 2018 `wide`, and late-April 2026 `wide`).
  - Remaining `M1` non-event episodes (`10`) are concentrated almost exclusively in Summer 2018 (`5` episodes, drought/low-flow `narrow` + `wide`) and Winter–Spring 2019 (`4` episodes, consistent with heavy seasonal rain & regional/weekly reports, not verified per scene), plus `1` single scene in `2025` (`2025-08-18`, `narrow`).
- **Decisions & reasons:** Logged **ADR-010** recommending **`M1`** as the simplest, highest-precision passing candidate (`M2` also passes all 5 criteria; plume width F4 stays in `f3_v1` for evidence & T3.1 rules), leaving the final Gate G1 sign-off strictly to the owner (`PRD.md` / `AGENTS.md`).

### PR #6 Diagnostic Ablation (Guard-Only A, Matched Plain Darkness B), 5-Seed Table, & Non-Blind-2026 Fix (2026-12-27)
- **What was done:** Without modifying `M1`–`M3`, Gate G1 criteria (`PRD.md` / `ADR-009`), or labels, extended `scripts/run_g1_eval.py` and regenerated `reports/g1_evaluation.md` with: (1) Section 6 diagnostic ablations comparing `B0-prep`, **Ablation A** (training-fold darkening guard alone `rz_train >= 1.5`, no `IsolationForest`), **Ablation B1** (plain training-fold `rz_train >= 2.961` matched to `M1`'s `K=30` alerts on `2018–2025`), **Ablation B2** (plain raw `dn_over_up <= 0.8065` matched to `K=30` on `2018–2025`), and **`M1`** across `2018–2025` alone, `2026` alone, and full `2018–2026`; (2) Section 7 full per-seed table across seeds `42, 43, 44, 45, 46` for `M1`–`M3` on both `2018–2025` and `2018–2026`; and (3) removed every claim that `2026` was "untouched" across `scripts/run_g1_eval.py`, `reports/g1_evaluation.md`, `docs/decisions.md`, and `docs/journal.md`, explicitly noting `2026` scenes/results were already inspected in T1.4, T1.6, T2.2, T2.3, and T2.4.
- **Problems & errors (and how solved):** None recorded.
- **Anomalies / unusual findings:**
  - **Ablation A (`rz_train >= 1.5` guard alone):** `89` alerts / `44` non-event ep on `2018–2025`, `8` alerts / `2` ep on `2026`, `96` alerts / `46` ep full (`FAIL`) — proves the guard is NOT doing the filtering (`IsolationForest` cuts `96 -> 33` alerts and `46 -> 10` episodes).
  - **Ablation B (plain darkness matched to `K=30` on `2018–2025`):** On `2018–2025`, B1 (`rz >= 2.961`) gives `13` ep and B2 (`dn/up <= 0.8065`) gives `15` ep vs `M1`'s `10` ep (same `11/13` `wide`); across full `2018–2026`, both **FAIL Gate G1** (`16 > 14` for B1, `15 > 14` for B2) vs `M1`'s `10`. Plain B2 alerts on 6 scattered negative-NDTI dry-summer scenes (`2019-08-20`, `2020-08-14`, `2020-08-19`, `2021-06-17`, `2021-07-12`, `2025-06-18`) that `M1` skips, while `M1` instead alerts on 6 clustered/positive-NDTI scenes (`2018-07-23`, `2018-08-15`, `2018-08-17`, `2019-02-26`, `2019-04-02`, `2019-04-12`). **Honest `2026` caveat:** on `2026` alone (`N=123`), B1, B2, and `M1` produce identical predictions (`5` alerts, `0` non-event ep, `5/6` `wide`, `1.000/1.000` P/R, `2026-04-05` `True/True`).
  - **5-seed table (`42..46`):** `M1` has zero variance on `2018–2025` (`30` alerts, `10` ep, `11/13` `wide`, `P_A=0.458`, `P_B=0.379`, `0` inv on all 5 seeds) and passes all 5 Gate G1 criteria on all 5 seeds for full `2018–2026` (`10` ep, `16/19` `wide`, `True` Apr 5, `0` inv on all 5 seeds; seed 44 has `32` alerts vs `33` on the other 4).
- **Decisions & reasons:** No changes to `M1`–`M3`, `PRD.md`, or labels (`git diff 91242ae -- PRD.md src/tpw/config.py src/tpw/process/features.py src/tpw/model/detector.py` empty). Diagnostic evidence added to PR #6 for owner Gate G1 decision.

---

## Retroactive Presentation Decision Supplement (Past Decisions: Init through ADR-010, Audited 2026-12-27)

*Prepared strictly from existing repository records (`AGENTS.md`, `PRD.md`, `tasks.md`, `progress.md`, `docs/decisions.md`, `docs/journal.md`, `reports/*.md`, and `git`/`gh` history) without deleting or rewriting any historical entry above. Where a field was not explicitly recorded in repo files, it is marked `not recorded`.*

#### Decision 1: Init — Backend-First Scope, Three-Branch Git Workflow, & Scientific Claim Guardrails (commit `fd01af5`)
- **Date:** 2026-12-26
- **What was decided and by whom:** Scope v1 strictly to backend, data, and AI (no frontend until Gate G3 approval), enforce the three-branch Git workflow (`develop` -> `main` -> `release`, owner-only merges), and establish hard ethical/scientific claim rules (no fish-death prediction, toxicity, oxygen, or lab-test replacement claims; no future leakage; no fabricated data). Decided by: owner (`Islam-Raad-dev`, initial commit `fd01af5` creating `AGENTS.md`, `PRD.md`, `tasks.md`).
- **Why:** Rationale for backend-first phasing and three-branch Git workflow: `not recorded` (stated directly as rules in `AGENTS.md` and `PRD.md` P1–P3). Claim restrictions in `PRD.md` P1/P2/P10 note that no public laboratory result settled the April 2026 cause (write "linked by reports to", not "caused by") and one documented event cannot prove general detection ability.
- **Alternatives:** `not recorded` (`PRD.md` P3 defers Web UI/PWA, Flutter, GloFAS discharge, transport model, and other rivers to "Later").
- **Key numbers:** `3` Git branches (`develop`, `main`, `release`); `3` owner gates (`G1`, `G2`, `G3`); `1` documented Wasit fish-kill event (April 2026, `>1,000 t` farmed fish reported).
- **Problems:** `not recorded`.
- **Mistakes:** `not recorded`.
- **Anomalies and limitations:** No public laboratory verification settling the April 2026 cause; single documented event cannot prove general detection ability; free software-only data limits.
- **Plain Arabic sentence (for a non-specialist):** قررنا نبدأ ببناء محرك البيانات والذكاء الاصطناعي والتحقق منه علمياً قبل تصميم الواجهة، مع الالتزام بعدم ادعاء التنبؤ بنفوق الأسماك أو استبدال الفحص المختبري.

#### Decision 2: T0.1 — Private Research Isolation & Licence Guardrails (commit `8cc8265`)
- **Date:** 2026-12-26
- **What was decided and by whom:** Keep `feasibility/`, `COMPETITOR_REPORT.md`, and `RESEARCH_LOG.md` gitignored and never commit/publish them; copy no code from unlicensed (`JalNetra`), non-commercial (`polymer`, `descubreplayas`), or GPL (`acolite`) repositories; do not reuse legacy `feasibility/.venv`. Enforced by: agent during T0.1 under owner's `AGENTS.md` §4 and `PRD.md` P11; reviewed and merged by owner (`Islam Raad`) in PR #1 (`8cf950d`).
- **Why:** Licence and privacy guardrails in `AGENTS.md` §4 and `PRD.md` P11 (`JalNetra` has no licence; `polymer`/`descubreplayas` non-commercial; `acolite` GPL; `feasibility/` and competition reports are private research). Detailed reason for not reusing `feasibility/.venv` at T0.1 beyond being an isolated legacy virtualenv: `not recorded` (later in T0.2 its Python 3.12 pins were confirmed incompatible with Python 3.11).
- **Alternatives:** Reusing `feasibility/.venv` directly or copying external atmospheric/glint code from unlicensed/non-commercial/GPL repositories.
- **Key numbers:** `1,001` rows in reference `frozen_backtest_2018_2026.csv` (`890` valid, `80` alerts, `99` `SKIP_GLINT`, `10` `SKIP_LOW_WATER`, `2` `ERR`); `3,276` days in local ERA5 reference JSONs.
- **Problems:** `rg` (ripgrep) was not installed (`grep` used); legacy `feasibility/test_frozen_backtest_2018_2026.py` set `GDAL_HTTP_UNSAFESSL=YES` (flagged for proper TLS fix on port).
- **Mistakes:** `not recorded`.
- **Anomalies and limitations:** `sat:relative_orbit` is absent (`None`) in Earth Search v1 STAC items; Open-Meteo is CC BY 4.0 non-commercial and its ERA5 archive lags recent days.
- **Plain Arabic sentence (for a non-specialist):** عزلنا ملفات التجارب القديمة عن المشروع الرسمي والتزمنا بعدم نسخ أي كود غير مرخص أو غير متوافق قانونياً.

#### Decision 3: ADR-001 (T0.2 & T0.4) — Python 3.11+ Pinned Dependency Stack & Verified Licences (commits `b8bbb4c`, `37117ff`)
- **Date:** 2026-12-26
- **What was decided and by whom:** Pin exact Python 3.11/3.12-compatible dependency versions in `pyproject.toml`, use `hatchling==1.33.0` as the build backend for `src/` layout, standardize outbound HTTP and FastAPI test calls on `httpx==0.29.0`, and document verified licences for all 17 direct/build packages in `docs/decisions.md`. Decided by: agent during T0.2/T0.4; reviewed and merged by owner (`Islam Raad`) in PR #1 (`8cf950d`).
- **Why:** Guarantees reproducible clean-clone builds across Python 3.11 and 3.12 (`feasibility/.venv` used `numpy 2.5.5` and `rasterio 1.5.2`, which do not resolve on Python 3.11); `httpx` avoids duplicating `requests`; `hatchling` avoids `src/*.egg-info` directories on editable installs; licences documented per `AGENTS.md` §4.
- **Alternatives:** Unpinned `>=` ranges (silent breakage risk), Python 3.12-only pins, or shipping both `requests` and `httpx`.
- **Key numbers:** `17` direct/build packages pinned and licence-verified (MIT, BSD-3-Clause, MPL-2.0, MIT-CMU); `12` passing unit tests; Python 3.11 resolution verified via `uv pip compile --python-version 3.11`.
- **Problems:** Legacy `feasibility/.venv` pins (`numpy 2.5.5`, `rasterio 1.5.2`) failed to resolve on Python 3.11 -> solved by pinning `numpy==2.4.6` and `rasterio==1.4.4`.
- **Mistakes:** `not recorded`.
- **Anomalies and limitations:** Exact pins must be updated intentionally for future upgrades; security/bugfix updates are not pulled automatically.
- **Plain Arabic sentence (for a non-specialist):** ثبّتنا نسخ جميع المكتبات البرمجية وتأكدنا من تراخيصها القانونية حتى يعمل المشروع بنفس النتيجة على أي جهاز آخر.

#### Decision 4: ADR-002 (T0.2) — Central Configuration Module with Frozen B0 Constants (commit `b8bbb4c`)
- **Date:** 2026-12-26
- **What was decided and by whom:** Centralize all domain constants (confluence BBOX, frozen B0 thresholds, Hamrin coordinates, provisional rain rule, uncalibrated downstream ETA table, UTC/`Asia/Baghdad` timezones) in `src/tpw/config.py` with provenance comments, and load runtime settings via `pydantic-settings` (`TPW_` prefix). Decided by: agent during T0.2 under `AGENTS.md` §7; reviewed and merged by owner (`Islam Raad`) in PR #1 (`8cf950d`).
- **Why:** Prevents scattered magic numbers, documents the exact PRD/feasibility origin of every constant, preserves frozen B0 constants for exact reproduction in T1.4, and keeps secrets out of git.
- **Alternatives:** Importing constants directly from gitignored `feasibility/` scripts or spreading constants across subpackages.
- **Key numbers:** BBOX `(44.475, 33.190, 44.540, 33.255)`, `300x300` grid, `NDWI > 0.02`, `MIN_PX=20`, `GLINT_MAX=2200.0`, `MED_C=0.985`, `MAD_C=0.105`, `THR_RZ=1.5`, Hamrin `(34.12N, 44.97E)`.
- **Problems:** `not recorded`.
- **Mistakes:** `not recorded`.
- **Anomalies and limitations:** Frozen B0 constants carry the PRD P4 caveat that they were originally chosen looking at `2024–2026` data (including April 2026); downstream ETA ranges (PRD F9) are approximate and uncalibrated.
- **Plain Arabic sentence (for a non-specialist):** جمعنا كل الإعدادات والأرقام الثابتة للمشروع في ملف واحد موثق بدلاً من تشتيتها داخل الكود.

#### Decision 5: ADR-003 (T0.3) — GitHub Actions CI Matrix Across Python 3.11 and 3.12 (commit `30d5f44`)
- **Date:** 2026-12-26
- **What was decided and by whom:** Run `ruff check .` and `pytest -q` on `ubuntu-latest` for Python `3.11` and `3.12` on pushes to `develop`, PRs to `main`, and `workflow_dispatch`, with `permissions: contents: read` and pip caching keyed on `pyproject.toml`. Decided by: agent during T0.3; reviewed and merged by owner (`Islam Raad`) in PR #1 (`8cf950d`).
- **Why:** Continuously verifies the declared `requires-python = ">=3.11"` contract while keeping CI fast and least-privilege.
- **Alternatives:** Testing only a single Python version (could miss 3.11 incompatibilities while developing locally on 3.12).
- **Key numbers:** `2` Python versions (`3.11`, `3.12`); verified green CI run `51958522752`.
- **Problems:** `not recorded`.
- **Mistakes:** `not recorded`.
- **Anomalies and limitations:** CI runs offline tests only (no live STAC/S3/Open-Meteo calls per `AGENTS.md` §7).
- **Plain Arabic sentence (for a non-specialist):** فعّلنا فحصاً آلياً يختبر الكود تلقائياً عند كل تعديل على نسختين من لغة بايثون لمنع أي عطل مفاجئ.

#### Decision 6: T1.1 — SQLAlchemy 8-Table Schema, `PRAGMA foreign_keys=ON`, & UTC Storage (commit `d832b41`)
- **Date:** 2026-12-26
- **What was decided and by whom:** Implement all 8 PRD P8 SQLAlchemy tables with timezone-aware `UTCDateTime`, enforce SQLite `PRAGMA foreign_keys=ON` on every connection, and manage schema via Alembic (`0001_initial_schema`). Decided by: agent during T1.1 under PRD P8 and `AGENTS.md` §7; reviewed and merged by owner (`Islam Raad`) in PR #2 (`e834be3`).
- **Why:** Guarantee relational referential integrity (`PRAGMA foreign_keys=ON`) and consistent UTC timestamp storage (`AGENTS.md` §7).
- **Alternatives:** `not recorded`.
- **Key numbers:** `8` tables (`scene`, `feature`, `label`, `rain_day`, `model_run`, `assessment`, `subscriber`, `alert`); `16` passing tests; verified `alembic upgrade head` -> `0001_initial_schema (head)`.
- **Problems:** `not recorded`.
- **Mistakes:** `not recorded`.
- **Anomalies and limitations:** SQLite single-file local database; deployment hosting persistence limits remain deferred until T3.3 (PRD P9).
- **Plain Arabic sentence (for a non-specialist):** صمّمنا قاعدة البيانات بثمانية جداول مترابطة مع توحيد التوقيت العالمي حتى لا تضيع أو تتضارب أي بيانات.

#### Decision 7: ADR-004 (T1.2 & T1.3) — Sentinel-2 Window Caching & Open-Meteo Rain Source Precedence (commits `be2a22f`, `687daac`)
- **Date:** 2026-12-26
- **What was decided and by whom:** Cache Sentinel-2 confluence windows locally as atomic single-band GeoTIFFs + `manifest.json` using `Resampling.bilinear` for reflectance and `Resampling.nearest` for discrete `scl`, extract relative orbit (`R092`/`R135`) from `s2:product_uri` when `sat:relative_orbit` is absent, and keep strict TLS (no `GDAL_HTTP_UNSAFESSL`). For Hamrin rainfall, give ERA5 Archive (`open-meteo-archive`) strict precedence over Forecast `past_days` (`open-meteo-forecast`), block dates beyond `as_of_date`, and report both missing calendar dates and `null` values. Decided by: agent during T1.2–T1.3; reviewed and merged by owner (`Islam Raad`) in PR #2 (`e834be3`).
- **Why:** Nearest-neighbor resampling avoids corrupting categorical SCL class codes; strict TLS avoids disabling certificate checks; ERA5 archive precedence prevents forecast runs from overwriting historical reanalysis while bridging archive lag without future leakage.
- **Alternatives:** Re-downloading COGs on every run; bilinearly resampling `scl`; setting `GDAL_HTTP_UNSAFESSL=YES`; letting Forecast API overwrite historical ERA5 records.
- **Key numbers:** STAC live smoke test (`2026-04-04..2026-04-08`): run 1 `inserted=3`, run 2 `skipped=3`; Hamrin ERA5 live ingest (`2018-01-01..2026-12-26`): `expected=3,282`, `present=3,282`, `archive_valid=3,282`, `total_gaps=0` (run 2 `skipped=3,297`); `27` passing tests.
- **Problems:** Under the sandbox proxy (`CURL_CA_BUNDLE=/tmp/proxy_cert_*.pem`), GDAL's bundled libcurl failed TLS verification on S3 COGs when only `CURL_CA_BUNDLE` was passed to `rasterio.Env` -> kept strict TLS, verified windowed reads offline in T1.2, and fixed CA propagation in T1.4 (`GDAL_CURL_CA_BUNDLE`).
- **Mistakes:** `not recorded`.
- **Anomalies and limitations:** `sat:relative_orbit` is missing in Earth Search v1 STAC items; Open-Meteo is CC BY 4.0 non-commercial and ERA5 lags recent days (requiring Forecast `past_days` operationally).
- **Plain Arabic sentence (for a non-specialist):** حفظنا صور الأقمار الاصطناعية وبيانات أمطار حمرين محلياً بطريقة آمنة تمنع التكرار وتمنع تسرب بيانات المستقبل.

#### Decision 8: T1.4 — Exact Frozen B0 Reproduction, `GDAL_CURL_CA_BUNDLE` Fix, & Incremental Band Caching (commit `3bd8f81`)
- **Date:** 2026-12-26
- **What was decided and by whom:** Preserve frozen PRD P4 B0 constants verbatim in `src/tpw/config.py`, propagate `GDAL_CURL_CA_BUNDLE` alongside `CURL_CA_BUNDLE` for strict TLS, and add incremental band caching with `manifest.json` merging in `download_scene_window()`. Decided by: agent during T1.4 under PRD P4; reviewed and merged by owner (`Islam Raad`) in PR #3 (`ca4dcd8`).
- **Why:** Establish an exact `0.0`-diff B0 benchmark before any modeling change, fix GDAL TLS without `GDAL_HTTP_UNSAFESSL=YES`, and avoid re-fetching cached bands when later tasks need additional bands (`blue`, `scl`, `swir16`).
- **Alternatives:** Re-fetching already-cached bands when adding new bands; disabling TLS (`GDAL_HTTP_UNSAFESSL=YES`). Other alternatives: `not recorded`.
- **Key numbers:** `1,001/1,001` exact status matches vs reference CSV (`0` diffs, `max_abs_diff=0.0` across 6 numeric columns): `890` valid, `80` alerts, `99` `SKIP_GLINT`, `10` `SKIP_LOW_WATER`, `2` `ERR`; local cache `434 MB`; April 2026 first alert `2026-04-05` (`up_br=2192.2`, `dn/up=0.615`, `rz_dark=3.52`); `35` passing tests.
- **Problems:** GDAL bundled libcurl TLS failure under sandbox proxy -> fixed with `GDAL_CURL_CA_BUNDLE`; risk of re-downloading bands in later tasks -> fixed via incremental `manifest.json` merging.
- **Mistakes:** `not recorded`.
- **Anomalies and limitations:** `2` scenes in 2018 returned `ERR` due to requester-pays `.jp2` paths; `2026-04-04` was `SKIP_LOW_WATER`; `2026-04-05` (`up_br=2192.2`) passed B0's `2200` brightness cap by only `7.8` units; annual B0 alert rates ranged from `1.9%` (2021) to `26.6%` (2018).
- **Plain Arabic sentence (for a non-specialist):** أعدنا تشغيل الطريقة المرجعية القديمة على ألف وصورة واحدة وطابقنا نتائجها بنسبة مئة بالمئة قبل البدء بأي تطوير.

#### Decision 9: T1.5 — Blind Stratified Offline Label Pack (commit `8ac55bb`)
- **Date:** 2026-12-26
- **What was decided and by whom:** Generate a deterministic stratified 220-chip anonymous label pack (all `80` B0 alerts + `120` year/month-stratified non-alerts + `20` blind duplicates), keep `labels.csv` completely blank, and isolate scene IDs, dates, and B0 scores in a separate `_blind_key.json`. Decided by: agent during T1.5 under PRD P5; reviewed and merged by owner (`Islam Raad`) in PR #3 (`ca4dcd8`).
- **Why:** Keep labeling blind to model outputs and calendar dates while measuring relabel consistency via blind duplicates.
- **Alternatives:** `not recorded`.
- **Key numbers:** `220` side-by-side PNG chips (`200` unique scenes spanning all `9` years `12–16/yr` and all `12` months `9–12/mo` + `20` blind duplicates); `0` metadata/score leaks; `0` prefilled labels; `38` passing tests.
- **Problems:** `not recorded`.
- **Mistakes:** `not recorded`.
- **Anomalies and limitations:** Labels derived from satellite chips are visual assessments, not laboratory water-quality truth.
- **Plain Arabic sentence (for a non-specialist):** جهّزنا حزمة من مئتين وعشرين صورة مجهولة التاريخ والنتيجة لتصنيفها بصرياً دون أي تحيز للطريقة القديمة.

#### Decision 10: ADR-005 & T1.6 — Owner-Authorised One-Time AI Visual Labeling Override & `label.source` Migration (commits `0d966e0`, `64ae470`)
- **Date:** 2026-12-26
- **What was decided and by whom:** Owner (`Islam`) explicitly granted a **one-time override** of `AGENTS.md` ("Never create labels; only the owner labels") for `data/label_pack` only: 5 independent fresh visual AI subagent rounds in different random chip orders (seeds `1101..5505`) labeled all 220 PNGs without metadata or pixel-threshold code, merged by script into `data/label_pack/labels_ai.csv` (`>=4/5` consensus else `uncertain`, leaving `labels.csv` untouched). In T1.6, agent added Alembic migration `0002_add_label_source` (`label.source`, `label.notes`) and updated `PRD.md`/`tasks.md` so imported rows are explicitly audited as provisional AI labels (`source=ai_consensus_5round`); reviewed and merged by owner (`Islam Raad`) in PR #4 (`9add9e0`).
- **Why:** Owner's time constraint; 5 independent visual voting rounds quantify genuine borderline ambiguity (`57` disputed) and focus human review on all `20` `wide` and `57` disputed chips; explicit `label.source`/`notes` columns keep provisional AI labels distinct from future human labels.
- **Alternatives:** Single AI pass (no inter-round variance estimate); labeling with NDWI/darkness thresholds (circular with the method under test); overwriting `labels.csv` (would clobber owner's future manual labels).
- **Key numbers:** `220` chips (`200` unique pass-1): `invalid=21`, `normal=90`, `narrow=20`, `wide=19` (`6` in April 2026, `13` outside: `4` in 2018, `9` in 2019), `uncertain=50` (`57/220` = `25.9%` disputed `<4/5`); `163/220` (`74.1%`) reached `>=4/5` consensus (`119/220` unanimous `5/5`); Fleiss' kappa `0.6263` (5-class), `0.7345` (`wide`), `0.8282` (`invalid`); mean pairwise agreement `75.1%`; memory-free cross-round duplicate match `278/400` (`69.5%`) vs inflated within-round `20/20` (`100%`); `10/21` `invalid` came from B0 alerts; `41` passing tests.
- **Problems:** Within-round duplicate match (`20/20`) was inflated by shared-context memory inside each 220-chip subagent session -> solved by measuring memory-free cross-round agreement (`278/400`, `69.5%`) and mandating disclosure in every report. Local commit `0d966e0` preceded PR #3 pull -> resolved cleanly with regular merge `48b9888` without rebasing `develop`.
- **Mistakes:** Raw within-round duplicate check (`20/20`) risked overstating consistency until written reasons were audited and exposed within-context memory inflation (caught and documented in ADR-005).
- **Anomalies and limitations:** Provisional **AI consensus labels, NOT human ground truth or laboratory truth**; `25.9%` disputed; `2026-04-04` (`SKIP_LOW_WATER` haze chip) was labeled `wide` by AI consensus and flagged for owner human verification; override applies to this pack only.
- **Plain Arabic sentence (for a non-specialist):** بسبب ضيق الوقت، سمح صاحب المشروع استثنائياً لمرة واحدة بتصنيف الصور عبر خمس جولات ذكاء اصطناعي مستقلة كتسميات مؤقتة مع توثيق حالات الاختلاف بصراحة.

#### Decision 11: ADR-006 (T2.1) — Causal B1 Rain-Only Definition & Dual `wide` Evaluation Protocol (commit `8293e2c`)
- **Date:** 2026-12-26
- **What was decided and by whom:** Implement PRD F6 rain baseline B1 strictly causally (trailing 17-day Hamrin rainfall sum `[d-16..d]`, raising `b1_alert=True` if that sum reached `>= 100.0 mm` on any day in `[d-13..d]`), cluster alerts `<= 7` days apart into episodes, guard LOYO folds by excluding training scenes within `<= 7` days of test-year boundaries, and report `wide` precision/recall under both Mode A (excluding `uncertain`) and Mode B (treating `uncertain` as non-`wide`). Decided by: agent during T2.1 under PRD P6/P10; reviewed and merged by owner (`Islam Raad`) in PR #4 (`9add9e0`).
- **Why:** A simple 14-day sum drops below `100 mm` on `2026-04-05` (`88.5 mm`) despite `204.3 mm` falling March 15–31, whereas the trailing 17-day sum + 14-day causal persistence matches PRD F6 literally, covers the April 2026 dam-release lag (`2026-03-22..2026-04-20`), stays strictly causal, and yields `4` non-event episodes in 9 years; dual `wide` metrics prevent inflating or hiding precision impact from the 50 disputed AI-labeled scenes.
- **Alternatives:** Non-causal centered windows (future leakage); single-mode `wide` precision hiding `uncertain` treatment; splitting multi-day New Year episodes across LOYO folds.
- **Key numbers:** `B0`: `43` non-event ep (`4.78/yr`), `111/1,001` (`11.1%`) invalid share, `10/21` invalid alerts, `2026-04-05` (`+0 d`), `wide` P/R `0.346/0.947` (Mode A) & `0.225/0.947` (Mode B). `B1`: `4` non-event ep (`0.44/yr`), April 2026 episode `2026-03-22..2026-04-20` (`-14 d`, peak `204.3 mm`), `wide` P/R `0.273/0.158` (`3/19`). LOYO: `9` folds, `15` boundary exclusions; `9` past-only April 2026 dates; `46` passing tests.
- **Problems:** Simple 14-day rolling sum fell to `88.5 mm` (`<100 mm`) on `2026-04-05` -> solved by implementing PRD F6's 17-day sum with 14-day causal lookback.
- **Mistakes:** `not recorded`.
- **Anomalies and limitations:** All `wide` metrics use provisional AI labels (ADR-005); April 2026 is the single documented fish-kill event; B1's `100 mm` threshold is provisional and missed all `13` `2018–2019` `wide` scenes plus late-April `2026` (`2026-04-22/24/30`).
- **Plain Arabic sentence (for a non-specialist):** بنينا نظام تقييم موحد يمنع تسرب بيانات المستقبل ويقيس الأداء بطريقتين بشفافية للتعامل مع الصور غير المؤكدة.

#### Decision 12: Pre-PR5 Investigation — Keep Provisional Labels Frozen & Qualify 2019 `wide` Evidence (commits `1370f00`, `c2c35fc`, `21eec9b`)
- **Date:** 2026-12-26 (wording tightened during PR #5 review on 2026-12-27)
- **What was decided and by whom:** Keep all `labels_ai.csv` rows untouched (ADR-005 label freeze) after investigating the 13 non-2026 `wide` scenes, and describe Winter–Spring 2019 scenes strictly as `"consistent with seasonal rainfall and regional/weekly reports, not verified per scene"`. Initial investigation & label freeze by agent (`1370f00`); wording correction requested by **owner** during PR #5 review and applied in `c2c35fc` & `21eec9b` (PR #5 merged by owner `90e5086`).
- **Why:** Maintain strict ADR-005 label freeze, use the two physical regimes (2019 wet-season plumes vs Summer 2018 drought/sunglint) to guide PR #5 design, and avoid overclaiming per-scene verification from weekly regional reports.
- **Alternatives:** Editing/discarding Summer 2018 labels (rejected: violates ADR-005 freeze and "agent never labels"); calling 2019 scenes "documented" per-scene events (corrected on owner review).
- **Key numbers:** `13` non-2026 `wide` scenes: `9` in Winter–Spring 2019 (`454.6 mm` Nov–Apr Hamrin rain; `43.8 mm` Jan 27–28; `62.7 mm` Jan–Feb peak 17d; `89.7 mm` early-Apr 17d / `124.8 mm` 30d; Lake Hamrin `+330 million m³` on 5 Apr 2019; `8/9` unanimous `5/5` AI votes) and `4` in Summer 2018 (`0.0 mm` prior 30d; `41.2–45.6 °C`; `2` `R135` glint scenes `2018-08-05/10` + `2` `R092` drought scenes `2018-07-18/08-02`; all `4/5` AI votes).
- **Problems:** Overstrong `"documented"` wording on 2019 reports and visual board subtitle caught during owner PR #5 review -> corrected in `c2c35fc` and `21eec9b`.
- **Mistakes:** Initial PR #5 drafts and `wide_board_2019.png` subtitle used overly strong `"documented"` wording for 2019 scenes that lacked per-scene laboratory or ground verification.
- **Anomalies and limitations:** No documented Wasit mass fish kill was found for Feb–Apr 2019 or Jul–Aug 2018; regional/weekly bulletins (MoHE via HRW, OCHA, Baghdad Today) provide hydrological context, not per-scene verification.
- **Plain Arabic sentence (for a non-specialist):** فحصنا الحالات القديمة في 2018 و2019 بدون تغيير أي تصنيف، ووجدنا أن مشاهد 2019 تتوافق مع أمطار غزيرة وتقارير إقليمية لكنها غير مؤكدة مخبرياً لكل صورة، بينما مشاهد صيف 2018 تزامنت مع الجفاف وانعكاس الشمس.

#### Decision 13: ADR-007 (T2.2) — Static Pre-2026 River Polygons, `(NDWI > 0.02) | (SCL == 6)` Water Recovery, Reach Shadow Check, & OmniCloudMask Deferral (commit `5398e11`)
- **Date:** 2026-12-27
- **What was decided and by whom:** Replace B0 rectangular slices with static WGS84 Tigris channel polygons traced strictly from pre-2026 (`2018–2025`, `<5%` cloud) persistent water occurrence, mask SCL classes `{0,1,3,8,9,10,11}` while preserving `SCL=2` (Dark Area), reject corridors with `>25%` invalid SCL (`SKIP_CLOUD_SCL`) or surrounding reach boxes with `>10%` `SCL=3` cloud shadow (`SKIP_CLOUD_SHADOW_SCL`), define in-polygon water as `((NDWI > 0.02) | (SCL == 6)) & scl_valid`, and defer `OmniCloudMask`. Decided by: agent during T2.2; reviewed and merged by owner (`Islam Raad`) in PR #5 (`90e5086`).
- **Why:** Sen2Cor marks up to ~35% of real jet-black Diyala plumes (`2019-04-04`) as `SCL=2`; under heavy haze/turbidity (`2026-04-04/05`), negative in-channel `NDWI` (`-0.28`) hid true river water (exposing that B0's `116` DN pixels on `2026-04-05` came from an off-channel flooded pond), while `SCL=6` recovered `790–791` true river pixels; Sen2Cor marks cloud shadows (`SCL=3`) on surrounding farmland (`17.7–19.6%`) while keeping shadowed water as `SCL=6`; `0/6` remaining labeled-`invalid` alerts had cloud `>= 5%` (all `6` were `0.0–0.2%` cloud summer `R135` sunglint), making heavy PyTorch/`OmniCloudMask` unnecessary.
- **Alternatives:** `NDWI > 0.02` alone inside static polygons (dropped `2026-04-05` to `0` DN px and delayed detection to `2026-04-07`); masking `SCL=2` (erodes dark plumes); ignoring surrounding-reach `SCL=3` shadows (leaves 2 shadow false alerts); installing PyTorch/`OmniCloudMask`.
- **Key numbers:** Polygon area ~`75–77%` smaller than rectangular slices; `valid=862/1,001` (`-28` vs B0 `890`; `58 SKIP_CLOUD_SCL`, `2 SKIP_CLOUD_SHADOW_SCL`, `77 SKIP_GLINT`, `2 ERR`); non-event ep `38` (`4.22/yr` vs B0 `43`); labeled-`invalid` alerts `6/21` (`0/6` cloud `>=5%`); `wide` Mode A/B P/R `0.425/0.895` & `0.254/0.895`; `2026-04-05` true in-channel `790 px` (`dn/up=0.555`, `rz=4.099`), `2026-04-04` recovered (`791 px`); `66` passing tests.
- **Problems:** `NDWI > 0.02`-only dropped `2026-04-05` to `0` DN px -> fixed with `(NDWI > 0.02) | (SCL == 6)`; 2 cloud-shadow scenes passed corridor SCL -> fixed with `max_reach_shadow_frac=0.10`; SQLite FK `IntegrityError` in `tests/test_screening.py` before `session.flush()` -> fixed immediately.
- **Mistakes:** Initial `NDWI > 0.02`-only static polygon test broke `2026-04-05` until pixel diagnostics revealed B0 had relied on an off-channel pond; missing `session.flush()` in initial test fixture.
- **Anomalies and limitations:** Static polygons assume the main Tigris channel remains inside the 2018–2025 corridor; retains PRD P4 `BASELINE_GLINT_MAX_BRIGHTNESS=2200.0` (originally chosen looking at `2024–2026` data); `SCL=6` fallback relies on Sen2Cor water classification (inspected on `2026-04-04/05`); `2` AI-labeled `wide` scenes (`2018-08-05`, `2019-02-13`) are rejected as `SKIP_CLOUD_SCL`.
- **Plain Arabic sentence (for a non-specialist):** حددنا مجرى نهر دجلة بدقة بدلاً من المربعات الواسعة وفلترنا الغيوم وظلالها، فاكتشفنا أن الطريقة القديمة كانت تقرأ بركة جانبية يوم 5 نيسان وأصلحنا ذلك.

#### Decision 14: ADR-008 (T2.3) — KEEP SWIR16 Hedley Sunglint Correction with `2018–2025`-Selected Asymmetric SWIR Guard (commits `d4aa8f8`, `c2c35fc`)
- **Date:** 2026-12-27
- **What was decided and by whom:** **KEEP** clean-room Hedley et al. (2005) SWIR16 linear deglinting (`method="hedley_swir"`, `GLINT_HEDLEY_MAX_SLOPE=2.0`, `GLINT_FLOOR_PERCENTILE=5.0`) combined with an asymmetric SWIR16 specular-glint guard (`GLINT_MAX_DELTA_SWIR=400.0` -> `SKIP_GLINT_ASYMMETRIC`), with `400` selected strictly on `2018–2025` (`N=878`) and `2026` (`N=123`) reported once afterward. Decided by: agent during T2.3; strict `2018–2025` vs `2026` split requested by **owner** in PR #5 review (`c2c35fc`), merged by owner (`90e5086`).
- **Why:** Decisively passed the T2.3 gate ("false alarms drop AND 5 April stays"), eliminating all `6` remaining summer `R135` sunglint `invalid` alerts while preserving uniform-haze flood scene `2026-04-05` (`dSWIR=-12.0`); `cap=400` won independently on `2018–2025` without tuning on `2026` (explicitly NOT raised to `500`/`600` to keep `2026-04-30`).
- **Alternatives:** Dropping glint correction (`38` ep, `6/21` invalid); `swir_direct` (`59` ep, haze over-subtraction); `hedley_nir` (`34` ep, `5/21` invalid, sediment scatters in NIR); `swir_floor` fixed gain `1.0` (`30` ep, `2/21` invalid); `cap=none` (`23` ep, `2/21` invalid); `cap=300` (drops `2018-08-10` `wide` on `2018–2025`); `cap=500/600` (weaker `2018–2025` episodes/precision).
- **Key numbers:** `2018–2025` (`N=878`): `753` valid, `17` non-event ep (`2.12/yr`), `0/19` invalid alerts, `wide` P/R `0.440/0.846` (Mode A) & `0.333/0.846` (Mode B). `2026` (`N=123`): `108` valid, `15` rejected, `1` non-event ep, `0/2` invalid alerts, `2026-04-05` `dn/up=0.550`, `rz=4.146`, `dSWIR=-12.0`. Full `2018–2026` (`B0-prep`): `861/1,001` valid, `18` non-event ep (`2.00/yr`, `-58.1%` vs B0 `43`, `-52.6%` vs T2.2 `38`), `0/21` invalid alerts, `wide` P/R `0.516/0.842` (Mode A) & `0.400/0.842` (Mode B); `67` passing tests.
- **Problems:** `swir_direct` over-subtracted uniform haze (`dn_br -> 0.0`, `59` ep) -> solved with excess `swir - p5(swir)` OLS regression (`hedley_swir`); pure `hedley_swir` rescued nonlinear mirror-glint `2026-05-10` (`dSWIR=+1194.5`) into a false alert -> solved via asymmetric `|delta_swir| > 400.0` guard.
- **Mistakes:** Initial T2.3 cap sweep mixed `2018–2026` in one table before PR #5 review prompted separating `2018–2025` selection from once-only `2026` reporting (`c2c35fc`, confirming `400` still won on `2018–2025` alone).
- **Anomalies and limitations:** Rejects `2026-04-30` (`R135`, AI-labeled `wide`, `dSWIR=+447.0`) as `SKIP_GLINT_ASYMMETRIC`; retains B0's `2200.0` brightness cap; `2026` was inspected here (so `2026` is not a blind holdout for later tasks).
- **Plain Arabic sentence (for a non-specialist):** عالجنا انعكاس أشعة الشمس على سطح النهر بالأشعة تحت الحمراء القصيرة، فانخفضت الإنذارات الكاذبة إلى أكثر من النصف وبقي رصد 5 نيسان قوياً.

#### Decision 15: T2.4 — Cross-River Plume Width Transects (F4) Design (commits `f0eb123`, `c2c35fc`)
- **Date:** 2026-12-27
- **What was decided and by whom:** Place `10` perpendicular bank-to-bank transects across the island-free downstream Tigris single-channel reach (`rows 228..266` inside `DOWNSTREAM_WATER_POLYGON_WGS84`), compute on T2.2+T2.3 screened/deglinted reflectance at `PLUME_DARK_RATIO_THRESHOLD = 0.75` (`>=25%` darker than upstream median), and emit `plume_width_fraction`, `contiguous_width_fraction`, `west_half_dark_fraction`, and `east_half_dark_fraction`. Decided by: agent during T2.4; removal of "non-overlapping" claims and full Class Overlap Audit requested by **owner** in PR #5 review (`c2c35fc`), merged by owner (`90e5086`).
- **Why:** Avoids two mid-river islands (`rows 215-224` and `rows 272-297`) and immediate post-confluence bend (`rows 178-208`); `0.75` cutoff ordered pre-2026 (`2018–2025`) class medians better than `0.85`.
- **Alternatives:** Near-confluence transects (`rows 178..208`, poor `narrow`/`wide` separation); mild `0.85` brightness threshold (inflated narrow summer median to `0.655`).
- **Key numbers:** `861/1,001` valid; `2018–2025` class medians: `normal 0.000`, `uncertain 0.120`, `narrow 0.443`, `wide 0.710`; Summer 2018 all-valid `0.259` (B0-alerts `0.550`, `narrow` `0.472`) vs April 2026 `wide` (`n=5`) `0.789` (`1.000` Apr 4, `0.933` Apr 5, `0.789` Apr 7, `0.573` Apr 22, `0.578` Apr 24) vs Winter–Spring 2019 `wide` (`n=8`) `0.850`; `68` passing tests.
- **Problems:** Mid-river islands discovered in `DN_SLICE` -> restricted transects to `rows 228..266`; near-confluence bend and `0.85` cutoff inflated narrow plumes -> resolved with `rows 228..266` and `0.75`.
- **Mistakes:** Initial T2.4 report, journal, progress log, and config comments claimed "no overlap" / "non-overlapping" separation based on IQRs while hiding substantial scene-level overlap -> corrected across all files in `c2c35fc` with an explicit Class Overlap Audit.
- **Anomalies and limitations:** Substantial individual scene overlap: `6/19` `narrow` scenes reach `>= 0.5729` (up to `0.7500` on `2018-08-12` and `2018-09-21`), `9/16` `wide` scenes fall `<= 0.7500` (including `2026-04-22` at `0.5729`, `2026-04-24` at `0.5778`, and low-contrast `2019-04-04` at `0.0417` because its `dn/up=0.784` sits above the `0.75` pixel cutoff), and `5/82` `normal` overlap `4/19` `narrow` in `[0.1181, 0.3030]`. Plume width alone does not cleanly separate `narrow` from `wide` at the scene level.
- **Plain Arabic sentence (for a non-specialist):** قسنا عرض البقعة الداكنة عبر عشرة خطوط عرضية في النهر، فظهرت أوسع في نيسان 2026 بالمتوسط لكن مع تداخل ملحوظ بين الحالات الفردية.

#### Decision 16: ADR-009 (Pre-T2.5) — Lock Gate G1 Dual-Baseline Criteria (`B0` & `B0-prep`) Before M1–M3 (commit `21eec9b`)
- **Date:** 2026-12-27
- **What was decided and by whom:** Keep the original PRD P10 target against frozen `B0` (`>=50%` fewer non-event episodes than `43` + `2026-04-05` alert), add `B0-prep` (`18` non-event episodes, `861` valid, `16/19` `wide`, `0/21` invalid alerts), and adopt an ML model over `B0-prep` ONLY if ALL five hold: (1) `non-event episodes <= 14`, (2) `alert on 2026-04-05`, (3) `wide detected >= 16/19`, (4) `0 alerts on labeled invalid`, (5) `valid scenes >= 861`. If none pass, keep `B0-prep` honestly; no tuning allowed after seeing April 2026 results. Proposed by agent in PR #5 (`c2c35fc`); **approved by owner (`Islam`)** and locked in `PRD.md` P10 and `docs/decisions.md` (`21eec9b`) before any T2.5 run.
- **Why:** T2.2+T2.3 preprocessing (`B0-prep`) already cut non-event episodes by `-58.1%` (`43 -> 18`), surpassing the original `>=50%` B0 target without ML; requiring ML to pass all five criteria simultaneously prevents adopting an ML model that adds zero value or trades recall/coverage.
- **Alternatives:** Evaluating `M1`–`M3` only against raw `B0 (43)`; selecting or retuning thresholds after viewing April 2026 outcomes.
- **Key numbers:** `B0`: `43` ep; `B0-prep`: `18` ep, `861` valid, `16/19` `wide`, `0/21` invalid; locked ML thresholds: `ep <= 14`, `Apr 5 = True`, `wide >= 16/19`, `invalid == 0`, `valid >= 861`.
- **Problems:** None recorded.
- **Mistakes:** None recorded.
- **Anomalies and limitations:** Criteria (`wide >= 16/19`, `invalid == 0`) still rely on provisional ADR-005 AI labels and the single documented April 2026 event.
- **Plain Arabic sentence (for a non-specialist):** قبل تشغيل الذكاء الاصطناعي، ثبّتنا خمسة شروط صارمة حتى لا نعتمد أي نموذج إلا إذا تفوّق فعلاً على التنظيف البصري البسيط دون خسارة الدقة.

#### Decision 17: ADR-010 (T2.5 / T2.6 & PR #6 Diagnostics) — Directional `IsolationForest` Design (`M1`–`M3`), Once-Only Evaluation, Fresh Leakage Review, & Diagnostic Ablations (commits `91242ae`, `957bd3c`, `3ca0c5f`)
- **Date:** 2026-12-27
- **What was decided and by whom:** Lock unsupervised `RobustScaler` + `IsolationForest` (`n_estimators=300`, `random_state=42`, `contamination_q=0.03`) with strictly training-fold darkening guard (`rz_train >= 1.5`, zero frozen B0 constants) and directional positive-tail features (`M1`: `darkening_pos`, `seasonal_darkening_pos`, `ndti_shift_pos`; `M2`: `M1` + F4 width; `M3`: `M2` + causal rain) strictly on `2018–2025` LOYO (`91242ae`), run `2018–2026` once (`957bd3c`), perform fresh independent leakage review (`g1-leakage-reviewer`), and add owner-requested diagnostic ablations (guard-only A, matched plain darkness B1/B2, 5-seed table, non-blind-2026 disclosure in `3ca0c5f`). Technical design & `M1` recommendation by agent; independent audit by `g1-leakage-reviewer`; diagnostic ablations & disclosure checks requested by **owner** during PR #6 review; final adoption deferred to owner (ADR-011).
- **Why:** Raw two-sided 9-feature `IsolationForest` (`M1_raw_f3`) isolated normal seasonal/river-stage outliers (`3/13` pre-2026 `wide`); directional positive-tail encoding + training-fold darkening guard aligned anomaly scores with darkening/turbidity plumes and passed all 5 ADR-009 criteria across all 5 seeds (`42..46`).
- **Alternatives:** Raw 9-feature `M1_raw_f3` (`6/19` `wide`, FAIL); hard rain gate `M3_b1_gated` (`0` ep, `3/19` `wide`, FAIL); `M2` (`35` alerts, lower precision, episode-bridging artifact); `M3` (`11` ep, `36` alerts, fires on `2026-04-14` `narrow`); guard-only Ablation A (`46` full ep, FAIL); plain darkness matched to `K=30` on `2018–2025` (B1 `rz>=2.961`: `16` full ep FAIL; B2 `dn/up<=0.8065`: `15` full ep FAIL); using frozen B0 constants (`0.985/0.105`).
- **Key numbers:** Full `2018–2026` LOYO (`N=1,001`, `valid=861`): **`M1`** `33` alerts, `10` non-event ep (`1.11/yr`, `-76.7%` vs B0, `-44.4%` vs `B0-prep`), `Apr 5 = True/True`, `16/19` `wide` (P_A `0.571`, P_B `0.500`), `0/21` invalid, `0` ep in `6/9` years; **`M2`** `35` alerts, `10` ep (bridged `2018-08-02..2018-09-09` + extra `2018-04-02`); **`M3`** `36` alerts, `11` ep. `2018–2025` (`K=30`): `M1` `10` ep vs B1 `13` ep & B2 `15` ep (same `11/13` `wide`; P_A `0.458` vs `0.478`). `2026` alone (`N=123`): `M1`, B1, and B2 identical (`5` alerts, `0` ep, `5/6` `wide`, `1.000/1.000` P/R, `Apr 5 = True/True`). 5-seed (`42..46`): `M1` zero variance on `2018–2025`, `10` ep & `16/19` `wide` on all 5 seeds full; `79` passing tests.
- **Problems:** Wrong import (`CONFLUENCE_BBOX_WGS84` vs `CONFLUENCE_BBOX`) in initial `test_features.py` -> fixed; `n_jobs=-1` spawned repeated `loky` worker pools -> switched to `n_jobs=1`; `M1_raw_f3` failure -> kept as ablation and switched to directional features; `up_br`/`dn_br` diluted `2019-04-04` (`10/13` vs `11/13`) -> dropped raw brightness; unguarded rain alerted on `normal` rainy days -> kept `rz_train >= 1.5`.
- **Mistakes:** Earlier T2.6 report and ADR-010 called `2026` `"untouched"` despite `2026` scenes/results having been inspected in T1.4, T1.6, T2.2, T2.3, and T2.4 (removed in `3ca0c5f`); fresh reviewer `g1-leakage-reviewer` also caught 4 moderate + 4 minor disclosure/precision gaps (`62.7–89.7` vs `61.0–89.7 mm`, hardcoded `/19` instead of dynamic `/20` on `2018–2025`, missing `M2` episode-bridging explanation) — all fixed in `957bd3c` without changing locked models.
- **Anomalies and limitations:** Provisional AI labels only (`57/220` disputed); single documented April 2026 event; `2018–2025` design-set optimism; `2026` is NOT an untouched or blind holdout; shares T2.2/T2.3 `2200.0`/`SCL=6` caveats; `M1` does not detect more `wide` scenes or show clearly better precision than matched plain darkness thresholds, and on `2026` alone it is identical to them.
- **Plain Arabic sentence (for a non-specialist):** صمّمنا نموذج الذكاء الاصطناعي ليركّز على اسوداد النهر وعكارته فقط، فحقق كل الشروط وقلل الإنذارات الكاذبة إلى عشر حالات في تسع سنوات، لكن نتيجته في 2026 وحدها كانت مطابقة للعتبة البسيطة.

---

## Gate G1 Owner Decision & Presentation Journal Rule

### T2.6 (Gate G1 Owner Decision) — Adopt `M1` & Add Presentation Journal Rule (2026-12-27)
- **What was done:** Recorded the owner's formal Gate G1 decision adopting **`M1`** in `docs/decisions.md` (`ADR-011`, using the owner's exact wording) and `progress.md` (`## Gates`, `## Resume here`, `## Log`), added the presentation journal decision-logging rule to `AGENTS.md` and `docs/journal.md`, audited all past decisions (`Init` through `ADR-010`) strictly from repo records without deleting or rewriting any historical journal entry, recorded the owner's T3.1 plume-width threshold risk note in `progress.md` for execution after PR #6 merge, verified `ruff check .` and `pytest -q`, and pushed to PR #6.
- **Problems & errors (and how solved):** None recorded.
- **Anomalies / unusual findings:** None new (carries forward the T2.6/PR #6 diagnostic finding that `M1` improves episode clustering over matched plain darkness thresholds on `2018–2025` [`10` vs `13`/`15` ep] while giving identical `2026` predictions, plus the upcoming T3.1 risk that requiring plume width for `CHECK_NOW` per PRD F7 could drop April 2026 alerts — e.g., `2026-04-22` at `0.5729` and `2026-04-24` at `0.5778` — if any width threshold were set too high or tuned improperly).
- **Decisions & reasons:**

#### Decision: ADR-011 — Gate G1 Owner Decision: Adopt `M1`
- **Date:** 2026-12-27
- **What was decided and by whom:** Owner (`Islam`) formally approved Gate G1 and adopted **`M1`** (directional `IsolationForest` on `darkening_pos`, `seasonal_darkening_pos`, `ndti_shift_pos` with training-fold `rz_train >= 1.5` guard on T2.2+T2.3 screened/deglinted scenes) as the anomaly detector for M3 onward, and enacted the expanded presentation journal rule in `AGENTS.md` and `docs/journal.md`.
- **Why:** M1 meets all ADR-009 criteria and yields fewer non-event episodes than plain darkness thresholds at the same alert count on 2018-2025 (design set). It does not detect more wide scenes or show clearly better precision, and on 2026 it is identical to the plain thresholds.
- **Alternatives:** Keeping `B0-prep` (`18` non-event episodes — fails ADR-009 `<= 14`); adopting `M2` (`35` alerts vs `33`, lower precision, ties `10` ep only via `2018-08-02..2018-09-09` episode bridging while adding `2018-04-02`); adopting `M3` (`11` ep, `36` alerts, fires on fading `2026-04-14` `narrow`); using plain darkness thresholds matched to `K=30` on `2018–2025` (B1 `rz_train >= 2.961`: `16` full ep — FAIL; B2 `dn_over_up <= 0.8065`: `15` full ep — FAIL).
- **Key numbers:** `M1` full `2018–2026` (`N=1,001`, `valid=861`): `33` alerts, `10` non-event episodes (`1.11/yr`, `-76.7%` vs `B0` `43`, `-44.4%` vs `B0-prep` `18`), `2026-04-05` = `True` (LOYO & past-only; first alert `2026-04-04`), `16/19` `wide` (`P_A=0.571`, `P_B=0.500`), `0/21` invalid alerts. On `2018–2025` (`K=30`): `10` ep vs `13` (B1) and `15` (B2), same `11/13` `wide`, `P_A=0.458` vs `0.478` (B1/B2), `P_B=0.379` vs `0.367` (B1) / `0.379` (B2). On `2026` alone (`N=123`): `5` alerts, `0` non-event ep, `5/6` `wide`, `1.000/1.000` P/R — identical to B1 and B2. 5-seed (`42..46`) stable (`10` ep & `16/19` `wide` across all 5 seeds).
- **Problems:** None recorded for this decision step (owner flagged the upcoming T3.1 risk that requiring plume width for `CHECK_NOW` per PRD F7 could drop April 2026 alerts; any width threshold must be chosen on `2018–2025` only and never tuned on `2026`).
- **Mistakes:** None recorded.
- **Anomalies and limitations:** `M1` does not detect more `wide` scenes or show clearly better precision than plain darkness thresholds, and on `2026` it is identical to the plain thresholds; all `wide`/`invalid` metrics rely on provisional ADR-005 AI labels (`57/220` disputed); April 2026 is the single documented fish-kill event; `2018–2025` served as the label-guided design set and `2026` is not a blind/untouched holdout; shares T2.2/T2.3 `2200.0`/`SCL=6` preprocessing caveats.
- **Plain Arabic sentence (for a non-specialist):** اعتمدنا نموذج الذكاء الاصطناعي الأول لأنه حقق كل الشروط وقلل الإنذارات الكاذبة بين 2018 و2025 مقارنة بالعتبة البسيطة، مع توضيح أنه لم يكتشف حالات واسعة أكثر وكانت نتيجته في 2026 مطابقة للعتبة البسيطة.

---

### PR #6 Pre-Merge Correction — AI Labeling Reason & Replacement Arabic Presentation Sentences (2026-12-27)
- **What was done:** Appended this correction entry per owner request without editing or deleting any previous entry in `docs/journal.md`: (1) recorded the owner's additional reason for the `ADR-005` one-time AI labeling override; and (2) recorded corrected plain Arabic presentation sentences for **AI labeling (`ADR-005` / Decision 10)**, **`ADR-008` (Decision 14)**, **`ADR-010` (Decision 17)**, and **`ADR-011`** that explicitly **replace** the earlier Arabic sentences above.
- **Problems & errors (and how solved):** Earlier Arabic presentation sentences for `ADR-008`, `ADR-010`, and `ADR-011` translated non-event episodes as `"false alarms"` (`الإنذارات الكاذبة`), and the `ADR-005` summary only mentioned the time constraint -> resolved by appending this non-destructive correction entry replacing those four Arabic sentences and recording the full owner reason for `ADR-005`.
- **Anomalies / unusual findings:** Alert periods outside the April 2026 event (`non-event episodes`) are **not proven false** (for example, Winter–Spring 2019 episodes are consistent with heavy seasonal rainfall and regional/weekly pollution reports, though not verified per scene); calling them "false alarms" overstates what is known.
- **Decisions & reasons:**

#### Correction 1: Additional Owner Reason for `ADR-005` (AI Labeling Override)
- **Clarification (supplements Decision 10 / `ADR-005`):** The owner (`Islam`) is **not an expert in visually labeling these satellite images**, in addition to the time constraint already recorded in `ADR-005`.

#### Correction 2: Replacement Plain Arabic Presentation Sentences (Replace Earlier Sentences)
*Notice: The four corrected Arabic presentation sentences below **replace** the earlier Arabic sentences recorded in Decision 10 (`ADR-005`), Decision 14 (`ADR-008`), Decision 17 (`ADR-010`), and `ADR-011` above. They remove `"false alarms"` and instead refer to `"alert periods outside the April 2026 event"` (`فترات التنبيه خارج حادثة نيسان 2026`), because those periods are not proven false.*

- **AI labeling (`ADR-005` / Decision 10 — replaces earlier sentence):** لأن صاحب المشروع ليس خبيراً في تصنيف صور الأقمار الاصطناعية بالإضافة إلى ضيق الوقت، سمح استثنائياً لمرة واحدة بتصنيف الصور عبر خمس جولات ذكاء اصطناعي مستقلة كتسميات مؤقتة مع توثيق حالات الاختلاف بصراحة.
- **`ADR-008` (Decision 14 — replaces earlier sentence):** عالجنا انعكاس أشعة الشمس على سطح النهر بالأشعة تحت الحمراء القصيرة، فانخفضت فترات التنبيه خارج حادثة نيسان 2026 بأكثر من النصف وبقي رصد 5 نيسان قوياً.
- **`ADR-010` (Decision 17 — replaces earlier sentence):** صمّمنا نموذج الذكاء الاصطناعي ليركّز على اسوداد النهر وعكارته فقط، فحقق كل الشروط وخفّض فترات التنبيه خارج حادثة نيسان 2026 إلى عشر فترات في تسع سنوات، لكن نتيجته في 2026 وحدها كانت مطابقة للعتبة البسيطة.
- **`ADR-011` (Gate G1 Owner Decision — replaces earlier sentence):** اعتمدنا نموذج الذكاء الاصطناعي الأول لأنه حقق كل الشروط وخفّض فترات التنبيه خارج حادثة نيسان 2026 بين 2018 و2025 مقارنة بالعتبة البسيطة، مع توضيح أنه لم يكتشف حالات واسعة أكثر وكانت نتيجته في 2026 مطابقة للعتبة البسيطة.

#### Decision: Pre-Merge Presentation Wording & `ADR-005` Reason Correction
- **Date:** 2026-12-27
- **What was decided and by whom:** Owner (`Islam`) directed appending a non-destructive correction entry to `docs/journal.md` adding his lack of satellite-image labeling expertise alongside the `ADR-005` time constraint, and replacing the earlier Arabic presentation sentences for AI labeling (`ADR-005`), `ADR-008`, `ADR-010`, and `ADR-011` so they say `"alert periods outside the April 2026 event"` instead of `"false alarms"`.
- **Why:** Alert periods outside April 2026 are not proven to be false alarms (no per-scene laboratory ground truth exists to prove them false, and some such as Winter–Spring 2019 align with heavy rain and regional reports), and the `ADR-005` decision record should accurately state both reasons why AI consensus labeling was authorized.
- **Alternatives:** Editing old journal entries in place (rejected: violates the append-only rule "do not delete or rewrite old entries"); keeping `"false alarms"` in Arabic presentation sentences (rejected: scientifically inaccurate).
- **Key numbers:** `4` Arabic presentation sentences replaced (`ADR-005`, `ADR-008`, `ADR-010`, `ADR-011`); `0` lines deleted or modified in previous journal entries.
- **Problems:** Earlier Arabic summaries used `"false alarms"` (`الإنذارات الكاذبة`) for non-event episodes and omitted the non-expert reason for `ADR-005`.
- **Mistakes:** Agent drafted `"الإنذارات الكاذبة"` ("false alarms") in the earlier Arabic presentation sentences for `ADR-008`, `ADR-010`, and `ADR-011` instead of `"فترات التنبيه خارج حادثة نيسان 2026"`; caught by owner prior to merging PR #6 and corrected by appending this entry.
- **Anomalies and limitations:** Earlier historical English entries in `docs/decisions.md`, `reports/*.md`, and older `docs/journal.md` entries remain preserved verbatim; for the presentation, use the four replacement Arabic sentences above and never describe non-event alert periods as proven false alarms.
- **Plain Arabic sentence (for a non-specialist):** صحّحنا صياغة العرض لتشمل عدم الخبرة في تصنيف الصور الفضائية، وتسمّي التنبيهات خارج حادثة نيسان 2026 بفترات تنبيه لأنها غير مثبتة الخطأ.

---

## Milestone M3: Rules, API, Deploy Skeleton (PR #7 in progress)

### T3.1 — Rain Flag, State Machine, Deterministic Arabic Templates (F6–F9), & Gate G2 Evaluation (2026-12-27)
- **What was done:** Synced `develop` via `--ff-only` after PR #6 merge (`8cbbec8`), analyzed `M1` cross-river plume width strictly on `2018–2025` LOYO (`K=30`, zero `2026` data) before writing state rules, followed TDD (`tests/test_rules.py`, `28` table-driven tests covering F6–F9) to implement `src/tpw/rules/{rain_flag,state_machine,advisory,eta}.py`, added `CHECK_NOW_MIN_PLUME_WIDTH=0.50` and `RAIN_GATES_IMAGE_ALERTS_DEFAULT=False` to `src/tpw/config.py`, built `scripts/run_g2_rules_eval.py`, generated `reports/g2_rules_evaluation.md` (strict `2018–2025` width sweep, Gate G2 Option A vs Option B comparison for adopted `M1` and `M3`, exact state for every April 2026 scene & 30-day timeline, historical F6 verification, and 5 Arabic advisory previews for owner review), logged `ADR-012`, updated `README.md` & `progress.md`, and paused for owner Gate G2 decision and F8 Arabic template review.
- **Problems & errors (and how solved):**
  - During report audit, Section 2B initially sliced `year <= 2025` out of the full 9-year `2018–2026` LOYO predictions (`28` alerts for `M1` no-width vs `30` in strictly `2018–2025` LOYO because `2026` participated in training other folds) -> fixed immediately in `scripts/run_g2_rules_eval.py` so Section 2B uses strictly `2018–2025`-only LOYO (`m1_pre_loyo`, `m3_pre_loyo`, zero `2026` data in any training fold), restoring exact `30`/`18` parity with Section 1.
  - Initial Arabic advisory age phrasing printed `(قبل 0 يوم)` / `(قبل 4 يوم)` and used `"ملوّثة"` inside rain-only `WATCH` -> improved to natural Arabic (`اليوم`, `قبل يوم واحد`, `قبل يومين`, `قبل 4 أيام`) and non-overclaiming `"تغيّر نوعية المياه الواردة من ديالى"`.
- **Anomalies / unusual findings:**
  - *(Provisional ADR-005 AI labels; single documented April 2026 event; alert periods outside April 2026 are not proven false.)*
  - Applying `2018–2025`-selected `CHECK_NOW_MIN_PLUME_WIDTH = 0.50` to April 2026 dropped **0** valid April 2026 `M1` alerts (`2026-04-04` `1.0000`, `04-05` `0.9333`, `04-07` `0.7889`, `04-22` `0.5729`, `04-24` `0.5778` all `CHECK_NOW` under Option A; `04-14` & `04-17` `WATCH`; invalid `04-12` `SKIP_CLOUD_SCL` & `04-30` `SKIP_GLINT_ASYMMETRIC` produce no new optical alert and carry forward prior valid `<7d` state until turning `STALE` on `2026-05-01`). However, `2026-04-22` (`0.5729`) and `2026-04-24` (`0.5778`) sit within `0.073–0.078` above `0.50`, confirming the owner's warning that a higher cutoff (e.g., `0.60`) would have dropped both late-April alerts.
  - Gate G2 Option B (rain-gated `M1 + pw>=0.50 AND B1`) cuts alert periods outside April 2026 from `7 -> 0` but drops `2026-04-22` & `2026-04-24` (after `B1` expired on `2026-04-20`), suppresses all `8` valid `2019` wet-season `wide` scenes (`61.0–89.7 mm < 100 mm`), and drops overall `wide` recall from `15/19` (`78.9%`) to `3/19` (`15.8%`).
- **Decisions & reasons:**

#### Decision: ADR-012 — T3.1 State Rules, `2018–2025` Plume-Width Cutoff (`0.50`), Arabic Templates, & Gate G2 Recommendation (Pending Owner Decision)
- **Date:** 2026-12-27
- **What was decided and by whom:** Agent implemented PRD F6–F9 rules with `CHECK_NOW_MIN_PLUME_WIDTH = 0.50` selected strictly on `2018–2025` `M1` LOYO (zero `2026` tuning), deterministic Arabic templates (`DRAFT FOR OWNER REVIEW`), and configurable Gate G2 switch (`RAIN_GATES_IMAGE_ALERTS_DEFAULT = False`), recommending **Option A (ungated image alerts + independent `WATCH` for rain)** and pausing for **owner (`Islam`)** Gate G2 decision and F8 Arabic template approval.
- **Why:** `0.50` matches the physical half-river definition (`>= 50%` width darkened, PRD P5), reaches the `7`-period floor on `2018–2025` (`10 -> 7` periods, `30 -> 18` alerts) with zero further period reduction at `0.55/0.60/0.65`, and preserves `10/10` non-outlier `2018–2025` `wide` scenes with a `0.146` margin below `2019-02-21` (`0.6458`). Option A preserves all `5` valid April 2026 `wide` scenes (`Apr 4, 5, 7, 22, 24`) and non-rain/moderate-rain plumes (`15/19` `wide`), whereas Option B collapses `wide` recall to `3/19` and drops `2026-04-22/24`.
- **Alternatives:** Setting `CHECK_NOW_MIN_PLUME_WIDTH >= 0.60` (only `0.046` margin below `2019-02-21` on `2018–2025`, zero extra period drop on `2018–2025`, and would drop late-April 2026 alerts); no width requirement (`pw >= 0.00`: `10` non-April-2026 periods, `16/19` `wide`); Gate G2 Option B (`AND B1`: `0` non-April-2026 periods, `3/19` `wide`, drops `2026-04-22/24`); letting `STALE` override active rain `WATCH` during cloudy storms; LLM-generated Arabic text (forbidden by PRD F8).
- **Key numbers:** Strictly `2018–2025` LOYO (`M1`): `pw >= 0.00` gives `30` alerts / `10` periods (`11/13` `wide`, P_A `0.458`) vs `pw >= 0.50` giving `18` alerts / `7` periods (`10/13` `wide`, dropping only `2019-04-04` at `0.0417`, P_A `0.588`, P_B `0.556`). Full `2018–2026` Gate G2: Option A (`M1 + pw>=0.50`, ungated) = `23` alerts, `7` alert periods outside April 2026 (`0.78/yr`), `5` valid April 2026 `CHECK_NOW` scenes (`Apr 4, 5, 7, 22, 24`), `15/19` `wide` (P_A `0.682`, P_B `0.652`), `0/21` invalid; Option B (`AND B1`) = `3` alerts, `0` periods outside April 2026, `3` April 2026 `CHECK_NOW` scenes (`Apr 4, 5, 7`), `3/19` `wide` (`15.8%`). `M3` reference: `36` alerts / `11` periods ungated vs `4` alerts / `0` periods (`3/19` `wide`) rain-gated. `107` offline tests passing (`28` new table-driven tests in `tests/test_rules.py`).
- **Problems:** Section 2B initially sliced `year <= 2025` from 9-year LOYO instead of `2018–2025`-only LOYO -> fixed immediately; minor Arabic day-age grammar and cautious `WATCH` phrasing polished before commit.
- **Mistakes:** First draft of `scripts/run_g2_rules_eval.py` sliced `year <= 2025` from full `2018–2026` LOYO in Section 2B (`28` vs `30` alerts) — caught during self-audit of `reports/g2_rules_evaluation.md` and replaced with strictly `2018–2025`-only LOYO before committing.
- **Anomalies and limitations:** Provisional ADR-005 AI labels (`57/220` disputed); single documented April 2026 event; alert periods outside April 2026 are not proven false; requiring `pw >= 0.50` drops low-contrast `2019-04-04` (`0.0417`) and leaves only `0.073–0.078` headroom on `2026-04-22/24`; F9 travel-time ranges are approximate and uncalibrated; F6 `100 mm` rain threshold is provisional; final Gate G2 choice and Arabic templates require owner approval.
- **Plain Arabic sentence (for a non-specialist):** حددنا شرط عبور البقعة نصف عرض النهر على بيانات 2018–2025 فقط فبقي كل تنبيهات نيسان 2026 الصالحة، وأظهرت المقارنة أن تقييد تنبيهات الصور بالأمطار يحذف تنبيهات أواخر نيسان 2026 ومعظم حالات 2019، لذا نعرض الخيارين مع مسودات الرسائل العربية لقرار صاحب المشروع.

---

### Pre-Frontend Design Export (Stitch MCP) — Export Canonical `DESIGN.md` & Chosen River Map Screens (2026-12-27)
- **What was done:** Read the owner's Stitch project `"Tigris Plume Watch Interface"` (`projects/14597383161076940138`, `DESIGN_V2`) via `StitchMCP` (`project_list`, `project_get`, `canvas_list`, `file_list`, `file_get`, `file_render`, `conversation_list_messages`), saved the canonical locked `"River map"` design system verbatim as `DESIGN.md`, exported Stitch's verbatim `design/tailwind.config.js` token script plus all `22` chosen screens (`11` desktop `1280px` + `11` mobile `390px`) as verbatim HTML and lossless PNG screenshots under `design/screens/<slug>/`, ignored the discarded `"Field bulletin"` and `"Monitoring room"` directions (and the superseded exploratory `design-systems/river-map/DESIGN.md` draft), wrote zero frontend application code (preserving the Gate G3 boundary), and audited all 22 screens against `DESIGN.md`, `PRD.md` P6–P7, and T3.1 state rules (`src/tpw/rules/advisory.py`) to report missing screens and states.
- **Problems & errors (and how solved):**
  - Stitch `file_render` with `outputFormat: "SERVING_URI"` returned a Google auth-redirect HTML page (`text/html`) without browser cookies -> switched to `outputFormat: "INLINE_IMAGE"` to obtain the native rendered image bytes directly from Stitch MCP.
  - Stitch `file_render` without `heightPx` clipped the right ~25% of RTL screens whose rendered height equaled the default viewport height (`1024px` desktop / `884px` mobile; `11/22` screens affected, detected by pixel-margin audit) -> re-rendered all 11 affected screens passing explicit `heightPx` (`1024` / `884`), verified `0` clipping across all `22/22` screenshots via pixel audit and visual inspection.
- **Anomalies / unusual findings:**
  - `AprilReplay` (`desktop` and `mobile`) has no distinct `STALE` (`بيانات قديمة`) state in `STATE_META` (desktop merges `لا توجد بيانات / بيانات قديمة` into `no_data`; mobile legend lists only `لا بيانات`), and desktop vs mobile encode carried states differently (desktop uses dashed borders matching `no_data`; mobile uses outlined solid borders vs filled new-image cells).
  - Missing screens/states identified before frontend phase: loading/error states for Home (`الرئيسية`), April Replay (`إعادة نيسان 2026`), and Travel Time (`زمن الوصول`); Home rainfall-layer map toggle state (`بيانات الأمطار`); Home live operational mode + rain-data-unavailable notice + combined `WATCH`+`STALE` stale-image warning (`reports/g2_rules_evaluation.md` §5C); Observation archive/detail view (`/api/v1/observations/{id}`, PRD P7); Telegram alert subscription CTA/screen (PRD F11); mobile expanded menu screenshot; PWA offline/cached-data warning & 404 screen.
- **Decisions & reasons:**

#### Decision: Stitch Design System & Chosen Screens Archival (`DESIGN.md` & `design/`)
- **Date:** 2026-12-27
- **What was decided and by whom:** Owner (`Islam`) locked `"River map"` as the sole UI direction in Stitch (`projects/14597383161076940138`, discarding `"Field bulletin"` and `"Monitoring room"`) and directed exporting the design system to `DESIGN.md` and each chosen screen's HTML and screenshot under `design/` without writing frontend code before Gate G3. Agent preserved Stitch's relative `design/screens/<slug>/<Screen>.{html,png}` layout alongside Stitch's verbatim `design/tailwind.config.js` token file so saved HTML references (`../../tailwind.config.js` and `../<slug>/*.html`) resolve unmodified.
- **Why:** Keeps the approved visual contract (`DESIGN.md` + 22 screens) versioned in the repository ahead of the post-Gate-G3 frontend PRD and implementation, while strictly respecting the Gate G3 no-frontend-code boundary and excluding discarded directions.
- **Alternatives:** Flattening HTML files directly under `design/` (breaks Stitch's relative `../../tailwind.config.js` and inter-screen navigation links); saving the old exploratory `design-systems/river-map/DESIGN.md` draft instead of root `DESIGN.md` (outdated palette `#B91C1C` instead of locked `#B5261E`); keeping unverified clipped `file_render` images.
- **Key numbers:** `1` canonical `DESIGN.md` (`4,990` chars), `1` Stitch token script (`design/tailwind.config.js`, `2,824` B), `22` chosen screens (`11` desktop `1280px` + `11` mobile `390px`) = `22` HTML + `22` verified PNG screenshots (`2.73 MB` total, `0` clipped); `2` discarded directions ignored (`field-bulletin`, `monitoring-room`); `0` frontend application files written; `107` backend tests passing, `ruff check .` clean.
- **Problems:** `SERVING_URI` unauthenticated redirect (`text/html`) and RTL right-edge clipping on `11` exact-viewport-height screens in `file_render` -> both solved via `INLINE_IMAGE` + explicit `heightPx` and verified by automated pixel-margin audit + visual inspection.
- **Mistakes:** None recorded.
- **Anomalies and limitations:** Design files are static Stitch visual reference artifacts only (no frontend code written before Gate G3); multiple operational/error/loading/offline/Telegram/observation-detail states remain to be designed before frontend build.
- **Plain Arabic sentence (for a non-specialist):** سحبنا دليل التصميم المعتمد واثنتين وعشرين شاشة مختارة لنسختي الحاسوب والجوال من أداة التصميم وحفظناها داخل المشروع كمرجع قبل بناء الواجهة، وتجاهلنا التصاميم الملغاة وحددنا الشاشات والحالات الناقصة.
