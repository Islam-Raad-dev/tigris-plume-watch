# Progress
## Resume here
- Task: T1.5  | Status: READY
- Last done step: Completed T1.4 — reproduced frozen B0 baseline across all 1,001 scenes (`890` valid, `80` alerts, `1001/1001` status matches, `max_abs_diff=0.0` across all metrics, report written to `reports/baseline_reproduction.md`).
- Next exact step (with command): Write failing tests in `tests/test_label_pack.py` (TDD RED) for PRD P5 stratified sampling (all 80 alerts + 120 non-alerts + 20 blind relabel duplicates, shuffled, zero model scores), implement `src/tpw/process/label_pack.py` + `scripts/build_label_pack.py`, and generate the offline label pack in `data/label_pack/`.
- Uncommitted or running: T1.4 files ready to commit
- Waiting on owner: Nothing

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
| T1.4 | DONE | 2026-12-26 | pending | PR3 |
| T1.5 | TODO | - | - | PR3 |

## Available tools, skills & MCP servers (M0)
- **CLI tools verified**: `python3` (3.12.3), `uv`, `git`, `gh` (logged in as `Islam-Raad-dev`, scopes `repo`, `workflow`). `rg` is not installed (`grep` available).
- **MCP servers available (relevant)**: `context7_context7` (library docs for rasterio/FastAPI/scikit-learn), `parallel_parallel-search` (web docs/free-tier checks). No GitHub MCP server attached (use `git` + `gh`).
- **Skills available (relevant)**: `verification-before-completion`, `test-driven-development`, `systematic-debugging`, `context7-mcp`, `code-review`, `requesting-code-review`.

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

## Gates
| Gate | Decision | Date |
|---|---|---|
