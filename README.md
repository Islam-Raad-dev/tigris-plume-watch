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

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
alembic upgrade head
```

Quality checks, processing, and evaluation:

```bash
ruff check .
pytest -q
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
uvicorn tpw.api.app:app --reload
```

Daily automation (GitHub Actions -> Neon PostgreSQL; `PRD.md` F12, `ADR-019`, `ADR-020`):
- Workflow: `.github/workflows/daily-pipeline.yml` runs daily at `15:17 UTC` (`18:17 Asia/Baghdad`, ~7 h after the `07:36–08:16 UTC` Sentinel-2 confluence overpasses, off the `:00` cron peak) plus manual `workflow_dispatch` (optional `as_of_date` input).
- Required GitHub Actions repository secret: `TPW_DATABASE_URL` (Neon PostgreSQL connection string; add under **Settings → Secrets and variables → Actions → New repository secret**; never commit or echo it).
- Writes directly to Neon with zero dependency on the public web service or local cache files, records every run (`started_at`, `finished_at`, `status`, `counts`, redacted `error_reason`) in `job_run`, never writes a false `NORMAL` on source/partial errors, and exits non-zero on failure so GitHub sends built-in workflow failure emails to the repository owner.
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
