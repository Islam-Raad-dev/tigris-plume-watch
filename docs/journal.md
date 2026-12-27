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
