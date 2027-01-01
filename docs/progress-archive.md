# Progress Log Archive

Older task log entries moved from `progress.md` per `AGENTS.md` §8.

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

### T1.6 Import provisional AI labels, relabel agreement, and wide date spread (2026-12-26)
- Done: Added migration `0002_add_label_source` (`label.source`, `label.notes`), updated `PRD.md` & `tasks.md` for provisional ADR-005 AI labels, implemented `labels.py` + `scripts/import_labels.py`, and imported 220 rows from `data/label_pack/labels_ai.csv` (`source=ai_consensus_5round`) into `data/tpw.db`.
- Files: `PRD.md`, `tasks.md`, `src/tpw/db/models.py`, `src/tpw/db/migrations/versions/0002_add_label_source.py`, `src/tpw/process/{__init__,labels}.py`, `scripts/import_labels.py`, `tests/test_{db,labels_import}.py`, `reports/labels_summary.md`, `progress.md`
- Verified by: `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest -v` -> `41 passed`; `scripts/import_labels.py` -> run 1 `inserted=220`, run 2 `inserted=0 updated=0`; pass-1 counts `invalid=21, normal=90, narrow=20, wide=19, uncertain=50`; cross-round duplicate match `278/400 (69.5%)`; `wide` split: `6` in April 2026, `13` outside (`2018: 4`, `2019: 9`).
- Problems / open: Provisional AI labels only (not human ground truth; 57/220 disputed; `2026-04-04` `SKIP_LOW_WATER` haze chip marked `wide` by AI — flagged for owner review).

### T1.5 Blind offline label pack generator (2026-12-26)
- Done: Implemented stratified PRD P5 sampler (`label_pack.py`, `scripts/build_label_pack.py`), incrementally cached `blue` band for 200 unique scenes, and generated `data/label_pack/` (220 side-by-side RGB + water-contrast PNG chips: 80 alerts + 120 year/month-stratified non-alerts + 20 blind relabels, blank `labels.csv`, separate `_blind_key.json`, `README_LABELING.md`).
- Files: `src/tpw/process/{__init__,label_pack}.py`, `scripts/build_label_pack.py`, `tests/test_label_pack.py`, `progress.md`
- Verified by: `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest -v` -> `38 passed`; audit script confirmed 220 chips, all 9 years (12–16/yr), all 12 months (9–12/mo), 0 leaks, 0 prefilled labels; visually checked `chip_001.png`.
- Problems / open: Waiting on owner to merge PR #3 and complete offline labeling in `data/label_pack/labels.csv` for T1.6.

### T1.4 Reproduce frozen baseline B0 (2026-12-26)
- Done: Fixed `GDAL_CURL_CA_BUNDLE` strict TLS and incremental band caching in `sentinel2.py`, ported frozen B0 baseline into `src/tpw/process/baseline.py` and `scripts/reproduce_baseline.py`, and cached + processed all 1,001 scenes (`2018-01-02`..`2026-12-23`) in `data/sentinel2_cache` (434M) and `data/tpw.db`.
- Files: `src/tpw/config.py`, `src/tpw/ingest/{__init__,sentinel2}.py`, `src/tpw/process/{__init__,baseline}.py`, `scripts/reproduce_baseline.py`, `tests/test_baseline.py`, `tests/test_sentinel2_ingest.py`, `reports/baseline_reproduction.md`, `progress.md`
- Verified by: `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest -q` -> `35 passed`; `scripts/reproduce_baseline.py` -> `ref_valid=890 ref_alerts=80 | rep_valid=890 rep_alerts=80 | status_matches=1001/1001 diffs=0` (`max_abs_diff=0.0` across all 6 numeric columns).
- Problems / open: None. (2 `ERR` rows are 2018 requester-pays `.jp2` paths matching reference CSV.)

### T1.3 Rain history and recent rain with gap reporting (2026-12-26)
- Done: Verified Open-Meteo Forecast `past_days` parameters live, implemented `rain.py` + `scripts/ingest_rain.py` with ERA5 archive-over-forecast precedence, future-date guard, missing/null gap analysis, and ADR-004.
- Files: `src/tpw/ingest/{__init__,rain}.py`, `scripts/ingest_rain.py`, `tests/test_rain_ingest.py`, `docs/decisions.md`, `progress.md`
- Verified by: `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest -v` -> `27 passed`; live `scripts/ingest_rain.py --start 2018-01-01 --end 2026-12-26 --past-days 14` -> `expected=3282 present=3282 archive_valid=3282 total_gaps=0` (run 2 `skipped=3297`).
- Problems / open: Waiting for owner to review and merge PR #2 before starting T1.4.

### T1.2 Sentinel-2 catalog search and cached windowed download (2026-12-26)
- Done: Added HTTP retry helper (`http.py`), STAC search with POST/GET pagination, orbit extraction (`R092`/`R135`), atomic local COG window cache (`nearest` for `scl`, `bilinear` for reflectance), idempotent DB ingest with failure recording & recovery, and CLI script.
- Files: `src/tpw/ingest/{__init__,http,sentinel2}.py`, `scripts/ingest_sentinel2.py`, `tests/test_sentinel2_ingest.py`, `progress.md`
- Verified by: `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest -v` -> `22 passed`; live `scripts/ingest_sentinel2.py --start 2026-04-04 --end 2026-04-08 --metadata-only` -> run 1 `inserted=3`, run 2 `skipped=3`.
- Problems / open: In this local sandbox proxy (`CURL_CA_BUNDLE=/tmp/proxy_cert_*.pem`), GDAL's bundled libcurl fails TLS verification on remote S3 COGs (we do not set `GDAL_HTTP_UNSAFESSL=YES`); `httpx` verifies S3 over TLS cleanly (note for T1.4 if remote COG fetch is run inside this sandbox).

### T1.1 Database schema and first migration (2026-12-26)
- Done: Implemented all 8 PRD P8 SQLAlchemy tables (`scene`, `feature`, `label`, `rain_day`, `model_run`, `assessment`, `subscriber`, `alert`) with `UTCDateTime`, SQLite `PRAGMA foreign_keys=ON`, and Alembic migration `0001_initial_schema`.
- Files: `alembic.ini`, `src/tpw/db/{__init__,models,session}.py`, `src/tpw/db/migrations/**`, `tests/test_db.py`, `README.md`, `progress.md`
- Verified by: `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest -v` -> `16 passed`; `alembic upgrade head` on empty SQLite -> `0001_initial_schema (head)`.
- Problems / open: None.

### T0.4 Progress tracker and decisions log (2026-12-26)
- Done: Created `docs/decisions.md` (ADR-001 to ADR-003 plus verified licence table for all 17 direct/build deps) and finalized `progress.md` per AGENTS.md template with `WAITING FOR MERGE: PR #1`.
- Files: `docs/decisions.md`, `progress.md`
- Verified by: `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest -q` -> `12 passed`; `git diff main..HEAD` audited for secrets/data.
- Problems / open: Waiting for owner to review and merge PR #1 before starting M1 (T1.1).

### T0.3 GitHub Actions CI workflow (2026-12-26)
- Done: Added `.github/workflows/ci.yml` running `ruff check .` and `pytest -q` on Python 3.11 and 3.12 for pushes to `develop`, PRs to `main`, and `workflow_dispatch`.
- Files: `.github/workflows/ci.yml`, `progress.md`
- Verified by: `gh run watch 51958522752 --exit-status` -> `completed` / `success` (both Python 3.11 and 3.12 jobs passed).
- Problems / open: None.

### T0.2 Repo layout, pinned dependencies, lint, and tests (2026-12-26)
- Done: Created PRD P9 package layout (`src/tpw/{ingest,process,model,rules,api,bot,db}`, `config.py`), pinned `pyproject.toml` (Python 3.11/3.12 compatible, licences verified), extended `.gitignore`, added `.env.example`, `README.md` commands, and `tests/test_config.py`.
- Files: `.gitignore`, `.env.example`, `pyproject.toml`, `README.md`, `src/tpw/**`, `tests/test_config.py`, `scripts/.gitkeep`, `reports/.gitkeep`, `progress.md`
- Verified by: `.venv/bin/pip install -e ".[dev]"` -> exit 0; `.venv/bin/ruff check .` -> `All checks passed!`; `.venv/bin/pytest -q` -> `12 passed`.
- Problems / open: None.

### T0.1 Workspace inventory (2026-12-26)
- Done: Inspected `feasibility/`, `frozen_backtest_2018_2026.csv`, STAC/Open-Meteo JSON schemas, `COMPETITOR_REPORT.md`, and `RESEARCH_LOG.md`; documented reusable items, caveats, and available tools/MCPs.
- Files: `progress.md`
- Verified by: `python3` summary script -> 1,001 CSV rows (890 valid, 80 alerts, 99 glint, 10 low-water, 2 err); `git check-ignore -v` confirms `feasibility/`, `COMPETITOR_REPORT.md`, `RESEARCH_LOG.md` are ignored.
- Problems / open: `sat:relative_orbit` is `None` in Earth Search v1 STAC items (note for T1.2/T2.5); `feasibility/test_frozen_backtest_2018_2026.py` sets `GDAL_HTTP_UNSAFESSL=YES` (fix on port).
