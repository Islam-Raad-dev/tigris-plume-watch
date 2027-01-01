# Tigris Plume Watch | راصد موجة دجلة

Monitoring of sewage-pollution plumes at the Diyala–Tigris confluence using free satellite and weather data for water and environment specialists. The v1 website ships without alerts and displays deterministic Arabic advisory text (including the unchanged farmer-directed text under `"الإرشاد الموجه للمربي"`); a dedicated farmer app comes later (`ADR-015`, `ADR-016`).

> **Status: in development.** Nothing here is validated or ready for operational use.

## Why
In April 2026, more than 1,000 tonnes of farmed fish died in Wasit, Iraq. Reports linked the losses to polluted Diyala water entering the Tigris after Hamrin Dam releases.

## Planned approach
1. Watch rainfall in the upstream basin.
2. Screen Sentinel-2 images of the confluence.
3. Detect unusual, wide dark plumes with machine-learning anomaly detection, compared against simple rules.
4. Display deterministic Arabic advisories for field checks on the specialist website (v1 ships without alerts; farmer push notifications come in a later app only after a responsible person approves, per `ADR-015`/`ADR-016`).

## What it does not do
It does not predict fish deaths, measure toxicity or oxygen, or replace water testing. Only one documented event is available for evaluation.

## Setup and commands
Requires Python 3.11+.

### 1. Clean-clone setup & offline checks

```bash
git clone https://github.com/Islam-Raad-dev/tigris-plume-watch.git
cd tigris-plume-watch
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
alembic upgrade head
ruff check .
pytest -q
```

### 2. Clean-clone reproduction: real April 2026 data sample, evaluation & API
Reproduces a real sample from free public sources (Open-Meteo ERA5 + Element 84 Earth Search Sentinel-2 COGs) into a fresh SQLite DB without any local-only files:

```bash
# 1) Fetch 41 days of Hamrin ERA5 rainfall covering the April 2026 event
python scripts/ingest_rain.py --start 2026-03-01 --end 2026-04-10 --past-days 0

# 2) Run frozen baseline B0 on April 1-10, 2026 Sentinel-2 scenes
python scripts/reproduce_baseline.py --start 2026-04-01 --end 2026-04-10 --output-csv data/sample_b0.csv

# 3) Add swir16 + scl bands incrementally and build canonical f3_v1 features
python scripts/ingest_sentinel2.py --start 2026-04-01 --end 2026-04-10 --bands green red nir swir16 scl
python scripts/build_features.py

# 4) Run PRD P10 baseline evaluation harness (B0 & B1) on the sample
python scripts/run_eval.py --output data/sample_eval.md

# 5) Precompute API snapshots (omit --skip-previews to also cache native 10 m PNGs)
python scripts/precompute_cache.py --as-of-date 2026-04-10 --skip-previews

# 6) Start the read-only FastAPI server and verify endpoints
uvicorn tpw.api.app:app --host 127.0.0.1 --port 8000
# In another terminal:
curl -fsS http://127.0.0.1:8000/api/v1/health
curl -fsS http://127.0.0.1:8000/api/v1/status
curl -fsS "http://127.0.0.1:8000/api/v1/observations?limit=5"
curl -fsS "http://127.0.0.1:8000/api/v1/rain?from=2026-04-01&to=2026-04-10"
curl -fsS http://127.0.0.1:8000/api/v1/eta
curl -fsS http://127.0.0.1:8000/api/v1/geometry/river
curl -fsS http://127.0.0.1:8000/api/v1/replay/april-2026
```

*Note:* On a small 2026-only sample (`< 10` prior valid scenes and `0` imported labels), `M1` logs an insufficient-history warning and `run_eval.py` reports `B0`/`B1` event-start dates with `0` labeled scenes.

### 3. Full 2018–2026 archive & Gate G1/G2 evaluation commands
Requires ingesting the full `2018-01-01..2026-12-26` Sentinel-2 + Open-Meteo archive (`~1,001` scenes, `~623 MB` local raster cache) and importing visual labels (`scripts/import_labels.py`):

```bash
python scripts/run_eval.py
python scripts/run_screening.py
python scripts/run_glint_experiment.py
python scripts/run_plume_width.py
python scripts/build_features.py
python scripts/run_g1_eval.py
python scripts/run_g2_rules_eval.py
python scripts/export_openapi.py
python scripts/precompute_cache.py --upgrade
python scripts/run_daily_job.py --as-of-date 2027-01-01
```

Daily automation (GitHub Actions -> Neon PostgreSQL; `PRD.md` F12, `ADR-019`, `ADR-020`):
- Workflow: `.github/workflows/daily-pipeline.yml` runs daily at `15:17 UTC` (`18:17 Asia/Baghdad`, ~7 h after the `07:36–08:16 UTC` Sentinel-2 confluence overpasses, off the `:00` cron peak) plus manual `workflow_dispatch` (optional `as_of_date` input).
- Required GitHub Actions repository secret: `TPW_DATABASE_URL` (Neon PostgreSQL connection string; add under **Settings → Secrets and variables → Actions → New repository secret**; never commit or echo it).
- Writes directly to Neon with zero dependency on the public web service or local cache files, records every run (`started_at`, `finished_at`, `status`, `counts`, redacted `error_reason`) in `job_run`, never writes a fresh `NORMAL` assessment on upstream/scene errors (preview-only S3 errors still fail visibly as `partial_failure`), and exits non-zero on failure so GitHub sends built-in workflow failure emails to the repository owner.
- Note: GitHub scheduled workflows and `workflow_dispatch` on the default branch become active only after the workflow is merged to `main`.

Deployment preparation (Render Free + Neon Free PostgreSQL; SQLite stays default locally and in tests):

```bash
# Copy local read-only data/tpw.db (including precomputed artifacts/previews) into Neon:
TPW_TARGET_DATABASE_URL="postgresql://..." python scripts/copy_sqlite_to_postgres.py --dry-run
TPW_TARGET_DATABASE_URL="postgresql://..." python scripts/copy_sqlite_to_postgres.py

# Local container build (single worker, 100 MB LRU preview cache):
docker build -t tigris-plume-watch .
```

## Documents
- [Product requirements](PRD.md)
- [Tasks](tasks.md)
- [Agent rules](AGENTS.md)
- [Progress](progress.md)
- [Architecture decisions](docs/decisions.md)
- [OpenAPI contract](docs/openapi.json)

## Branches
`develop` (work) → `main` (reviewed) → `release` (deployed).

## Data
Contains modified Copernicus Sentinel data. Weather data by [Open-Meteo.com](https://open-meteo.com/) (CC BY 4.0).

## ملخص
مشروع قيد التطوير يراقب موجات التلوث عند ملتقى ديالى ودجلة لمختصي المياه والبيئة، ويعرض نصوص الإرشاد الموجهة للمربي دون إرسال تنبيهات في الموقع الحالي (تطبيق المربين يأتي لاحقاً). ما يتنبأ بالنفوق ولا يعوض فحص الماء.

## Author
Islam Raad Fathi, AI Engineering student, University of Mosul.

## License
[MIT](LICENSE)
