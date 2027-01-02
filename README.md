# Tigris Plume Watch | راصد موجة دجلة

Monitoring of sewage-pollution plumes at the Diyala–Tigris confluence using free satellite and weather data for water and environment specialists. The v1 website ships without alerts and displays deterministic Arabic advisory text (including the unchanged farmer-directed text under `"الإرشاد الموجه للمربي"`); a dedicated farmer app comes later (`ADR-015`, `ADR-016`).

> **Status: live prototype (end-to-end verified `2027-01-02`; Backend & Modeling Gate G3 and Frontend Gate FG approved).** Deployed for specialist inspection and university presentation only — **not validated for operational decision-making**. Automated daily scheduled monitoring (`T5.4`: `3` consecutive unattended runs) is still in progress (`0/3` scheduled runs observed so far; `3` manual runs passed).

## Live links
- **Specialist website (Netlify Free, branch `release`):** https://tigris-plume-watch.netlify.app
- **Read-only API (Render Free + Neon Free PostgreSQL, branch `release`):** https://tigris-plume-watch-api.onrender.com (health check: https://tigris-plume-watch-api.onrender.com/api/v1/health)

*Hosting note:* The Render Free backend spins down after `15` minutes without external requests (`23.6 s` measured cold-start wake after `19m 56s` idle / `4m 56s` spun down; `~0.19–0.24 s` warm; Render notes cold wakes can reach `50 s+`). The API is strictly read-only (`GET`-only) with CORS locked to `https://tigris-plume-watch.netlify.app`.

## Why
In April 2026, more than 1,000 tonnes of farmed fish died in Wasit, Iraq. Reports linked the losses to polluted Diyala water entering the Tigris after Hamrin Dam releases.

## Approach
1. Watch rainfall in the upstream Hamrin basin (Open-Meteo ERA5 archive + recent forecast).
2. Screen Sentinel-2 L2A images of the Diyala–Tigris confluence (static pre-2026 river polygons, SCL cloud/shadow screening, Hedley SWIR16 sunglint correction, plume-width measurement).
3. Detect unusual, wide dark plumes with directional `IsolationForest` anomaly detection (`M1`, `ADR-011`) and independent rain `WATCH` (`ADR-013`), compared against frozen baselines (`B0`, `B0-prep`, `B1`).
4. Display deterministic Arabic advisories for field checks on the specialist website (v1 ships without alerts and shows the unchanged farmer-directed advisory under `"الإرشاد الموجه للمربي"`; farmer push notifications come in a later dedicated app only after a responsible person approves, per `ADR-015`/`ADR-016`).

## What it does not do & known limitations
- **Does not predict fish deaths, measure toxicity or dissolved oxygen, or replace laboratory water testing.** `NORMAL` explicitly carries `"هذا لا يعني أن الماء آمن."` (`This does not mean the water is safe`).
- **Single documented event:** Only one documented Wasit fish-kill event (April 2026) is available for evaluation; `2026` is not a blind holdout (`ADR-010`).
- **Provisional AI visual labels (`ADR-005`):** Model and rule evaluation uses 5-round AI visual consensus labels (`57/220` disputed), not human-verified ground truth.
- **Uncalibrated travel times:** Downstream arrival-time ranges (`Suwaira`–`Kut`) are approximate, uncalibrated hours-only estimates (date-level expiry on carried `CHECK_NOW`, `ADR-014`).
- **Missing rainfall & optical limits:** Missing/`NaN` rain days contribute `0.0 mm` to rolling sums (mitigated by `>= 80%` coverage / `<= 2`-day freshness rules and sticky-active `WATCH`, `ADR-014`); clouds, sunglint, and 2–5 day Sentinel-2 revisit intervals can delay or block optical detection (`STALE` after `7` days).
- **No alerts in v1 website:** No Telegram, web push, WhatsApp, or Firebase notifications exist in v1 (`ADR-015`/`ADR-016`).
- **Accepted frontend & hosting limits (`ADR-027`–`ADR-029`):** Playwright WebKit is not run on the Linux dev host lacking `libavif16` (`ENV-01`); native 10 m lossless PNG previews (`~0.9 MB`) remain lossless by design (`PERF-01`, `ADR-017`); Render Free spins down after `15` minutes idle and has a `5 GB/month` Hobby outbound bandwidth limit (`$0.15/GB` overage with no hard bandwidth spend cap); unattended scheduled daily runs (`T5.4`) are `0/3` so far.

## Repository layout (monorepo, `ADR-023`)
- `backend/` — Python 3.11+ pipeline, models, rules, read-only `/api/v1` FastAPI app, tests, scripts, `pyproject.toml`, `alembic.ini`, `Dockerfile` ([backend/README.md](backend/README.md))
- `web/` — Arabic RTL specialist web frontend (React + Vite + TypeScript + Leaflet; [web/README.md](web/README.md))
- `docs/` — PRDs, task boards, architecture decisions (`docs/decisions.md`), engineering journal (`docs/journal.md`), API needs, and `docs/openapi.json`
- `design/` — canonical design system (`design/DESIGN.md`) and Stitch screen exports (`design/screens/`)
- `reports/` — evaluation, hosting, and QA reports
- `data/` — local gitignored SQLite DB and caches (stays at repository root; never committed)

## Setup and commands
Requires Python 3.11+. Run backend commands from the repository root so local `data/` and `.env` are resolved consistently.

### 1. Clean-clone setup & offline checks

```bash
git clone https://github.com/Islam-Raad-dev/tigris-plume-watch.git
cd tigris-plume-watch
python3 -m venv .venv
source .venv/bin/activate
pip install -e "./backend[dev]"
cp .env.example .env
alembic -c backend/alembic.ini upgrade head
ruff check --config backend/pyproject.toml backend
pytest -c backend/pyproject.toml backend/tests
```

### 2. Clean-clone reproduction: real April 2026 data sample, evaluation & API
Reproduces a real sample from free public sources (Open-Meteo ERA5 + Element 84 Earth Search Sentinel-2 COGs) into a fresh SQLite DB without any local-only files:

```bash
# 1) Fetch 41 days of Hamrin ERA5 rainfall covering the April 2026 event
python backend/scripts/ingest_rain.py --start 2026-03-01 --end 2026-04-10 --past-days 0

# 2) Run frozen baseline B0 on April 1-10, 2026 Sentinel-2 scenes
python backend/scripts/reproduce_baseline.py --start 2026-04-01 --end 2026-04-10 --output-csv data/sample_b0.csv

# 3) Add swir16 + scl bands incrementally and build canonical f3_v1 features
python backend/scripts/ingest_sentinel2.py --start 2026-04-01 --end 2026-04-10 --bands green red nir swir16 scl
python backend/scripts/build_features.py

# 4) Run PRD P10 baseline evaluation harness (B0 & B1) on the sample
python backend/scripts/run_eval.py --output data/sample_eval.md

# 5) Precompute API snapshots (omit --skip-previews to also cache native 10 m PNGs)
python backend/scripts/precompute_cache.py --as-of-date 2026-04-10 --skip-previews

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
Requires ingesting the full `2018-01-01..2026-12-26` Sentinel-2 + Open-Meteo archive (`~1,001` scenes, `~623 MB` local raster cache) and importing visual labels (`backend/scripts/import_labels.py`):

```bash
python backend/scripts/run_eval.py
python backend/scripts/run_screening.py
python backend/scripts/run_glint_experiment.py
python backend/scripts/run_plume_width.py
python backend/scripts/build_features.py
python backend/scripts/run_g1_eval.py
python backend/scripts/run_g2_rules_eval.py
python backend/scripts/export_openapi.py
python backend/scripts/precompute_cache.py --upgrade
python backend/scripts/run_daily_job.py --as-of-date 2027-01-01
```

Daily automation (GitHub Actions -> Neon PostgreSQL; `docs/PRD.md` F12, `ADR-019`, `ADR-020`):
- Workflow: `.github/workflows/daily-pipeline.yml` runs daily at `15:17 UTC` (`18:17 Asia/Baghdad`, ~7 h after the `07:36–08:16 UTC` Sentinel-2 confluence overpasses, off the `:00` cron peak) plus manual `workflow_dispatch` (optional `as_of_date` input).
- Required GitHub Actions repository secret: `TPW_DATABASE_URL` (Neon PostgreSQL connection string; add under **Settings → Secrets and variables → Actions → New repository secret**; never commit or echo it).
- Writes directly to Neon with zero dependency on the public web service or local cache files, records every run (`started_at`, `finished_at`, `status`, `counts`, redacted `error_reason`) in `job_run`, never writes a fresh `NORMAL` assessment on upstream/scene errors (preview-only S3 errors still fail visibly as `partial_failure`), and exits non-zero on failure so GitHub sends built-in workflow failure emails to the repository owner.
- Note: GitHub scheduled workflows and `workflow_dispatch` on the default branch become active only after the workflow is merged to `main`.

Deployment preparation (Render Free + Neon Free PostgreSQL; SQLite stays default locally and in tests):

```bash
# Copy local read-only data/tpw.db (including precomputed artifacts/previews) into Neon:
TPW_TARGET_DATABASE_URL="postgresql://..." python backend/scripts/copy_sqlite_to_postgres.py --dry-run
TPW_TARGET_DATABASE_URL="postgresql://..." python backend/scripts/copy_sqlite_to_postgres.py

# Local container build (single worker, 100 MB LRU preview cache):
docker build -f backend/Dockerfile -t tigris-plume-watch-backend backend
```

## Documents
- [Product requirements (backend)](docs/PRD.md)
- [Backend tasks](docs/tasks.md)
- [Frontend PRD](docs/FRONTEND_PRD.md)
- [Frontend tasks](docs/FRONTEND_TASKS.md)
- [Design system](design/DESIGN.md)
- [Backend README](backend/README.md)
- [Web frontend README](web/README.md)
- [Frontend QA report](reports/frontend_qa.md)
- [Agent rules](AGENTS.md)
- [Progress](progress.md)
- [Architecture decisions](docs/decisions.md)
- [OpenAPI contract](docs/openapi.json)

## Branches
`develop` (work) → `main` (reviewed) → `release` (deployed).

## Data
Contains modified Copernicus Sentinel data. Weather data by [Open-Meteo.com](https://open-meteo.com/) (CC BY 4.0).

## ملخص
نموذج أولي منشور وقيد التحقق التشغيلي (`https://tigris-plume-watch.netlify.app`) يراقب موجات التلوث عند ملتقى ديالى ودجلة لمختصي المياه والبيئة، ويعرض نصوص الإرشاد الموجهة للمربي دون إرسال تنبيهات في الموقع الحالي (تطبيق المربين يأتي لاحقاً). غير معتمد للقرار التشغيلي، وما يتنبأ بالنفوق ولا يقيس السمية أو الأكسجين ولا يعوض فحص الماء المختبري.

## Author
Islam Raad Fathi, AI Engineering student, University of Mosul.

## License
[MIT](LICENSE)
