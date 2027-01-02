# Tigris Plume Watch — Backend (`backend/`)

Python 3.11+ data pipeline, optical screening, locked `M1` anomaly detector, Gate G2 operational rules & deterministic Arabic advisories, read-only `/api/v1` FastAPI service, Alembic migrations, and daily automation.

## Layout
- `src/tpw/` — core package (`config.py`, `ingest/`, `process/`, `model/`, `rules/`, `api/`, `db/`, `pipeline/`)
- `tests/` — offline pytest suite (`174` tests, zero network calls)
- `scripts/` — CLI runners (ingestion, baselines, evaluation, OpenAPI export, precompute, daily job)
- `pyproject.toml` — pinned Python 3.11/3.12 dependencies, Ruff, and pytest configuration
- `alembic.ini` — Alembic database migrations configuration
- `Dockerfile` / `.dockerignore` — single-worker container image for Render Free (`512 MB` RAM, `ADR-018`)

## Common commands (run from repository root)
Local `data/` and `.env` stay at the repository root:

```bash
pip install -e "./backend[dev]"
alembic -c backend/alembic.ini upgrade head
ruff check --config backend/pyproject.toml backend
pytest -c backend/pyproject.toml backend/tests
uvicorn tpw.api.app:app --host 127.0.0.1 --port 8000
```

Or inside `backend/` (pass `TPW_DATABASE_URL` when running Alembic/API outside the repo root):

```bash
cd backend
pip install -e ".[dev]"
ruff check .
pytest -q
```

Docker build from repository root:

```bash
docker build -f backend/Dockerfile -t tigris-plume-watch-backend backend
```

## Related docs
- [Root README](../README.md)
- [Backend PRD](../docs/PRD.md)
- [Backend Tasks](../docs/tasks.md)
- [OpenAPI contract](../docs/openapi.json)
- [Architecture decisions](../docs/decisions.md)
