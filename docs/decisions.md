# Architecture and Engineering Decisions

Non-obvious choices are recorded here with date, decision, reason, and rejected option (AGENTS.md section 7). Dependency licences are recorded per AGENTS.md section 4.

## ADR-001: Python 3.11+ pinned dependency stack and verified licences
- **Date:** 2026-12-26
- **Decision:** Pin exact versions compatible with both Python 3.11 and 3.12 in `pyproject.toml`, use `hatchling==1.33.0` as the build backend for `src/` layout, and standardize outbound HTTP + FastAPI test client calls on `httpx==0.29.0`.
- **Reason:** Guarantees reproducible clean-clone builds across Python 3.11 and 3.12 (the earlier `feasibility/.venv` on Python 3.12 used `numpy 2.5.5` and `rasterio 1.5.2`, which do not resolve on Python 3.11). Using `httpx` avoids duplicating `requests` alongside `httpx`, and `hatchling` avoids creating `src/*.egg-info` directories on editable installs.
- **Rejected option:** Unpinned `>=` ranges (risk silent breakage), Python 3.12-only pins, or shipping both `requests` and `httpx`.

### Verified direct dependency licences (from installed metadata / PyPI)
| Package | Version | Role | Licence |
|---|---|---|---|
| `hatchling` | `1.33.0` | Build backend | MIT |
| `alembic` | `1.20.1` | SQLite migrations | MIT |
| `certifi` | `2026.11.20` | TLS CA bundle for GDAL/HTTP | MPL-2.0 |
| `fastapi` | `0.168.5` | Read-only `/api/v1` service | MIT |
| `httpx` | `0.29.0` | HTTP client & FastAPI `TestClient` | BSD-3-Clause |
| `numpy` | `2.4.6` | Array processing | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 |
| `pandas` | `3.1.2` | Tabular backtest & evaluation | BSD-3-Clause |
| `pillow` | `13.0.0` | Label-pack image chips | MIT-CMU |
| `pydantic` | `2.14.4` | Typed schemas | MIT |
| `pydantic-settings` | `2.16.4` | `.env` / environment settings | MIT |
| `pyproj` | `3.7.2` | Coordinate transforms (WGS84 to UTM) | MIT |
| `rasterio` | `1.4.4` | Windowed Sentinel-2 COG reads | BSD-3-Clause (metadata: `BSD`) |
| `scikit-learn` | `1.9.1` | Unsupervised anomaly detection | BSD-3-Clause |
| `sqlalchemy` | `2.1.10` | ORM and DB engine | MIT |
| `uvicorn` | `0.58.0` | ASGI server | BSD-3-Clause |
| `pytest` | `9.2.0` | Test runner (dev) | MIT |
| `ruff` | `0.17.8` | Linter (dev) | MIT |

## ADR-002: Central configuration module with frozen B0 baseline constants
- **Date:** 2026-12-26
- **Decision:** Keep all domain constants (confluence BBOX, NDWI/brightness/MAD thresholds, Hamrin coordinates, provisional rain rule, uncalibrated downstream ETA table, UTC/Asia/Baghdad timezones) in `src/tpw/config.py` with provenance comments, and load runtime configuration via `pydantic-settings` with `TPW_` prefix.
- **Reason:** Prevents scattered magic numbers, documents the exact PRD/feasibility origin of every constant, preserves frozen B0 constants for baseline reproduction in T1.4, and keeps secrets out of git.
- **Rejected option:** Importing constants directly from gitignored `feasibility/` scripts or spreading constants across subpackages.

## ADR-003: GitHub Actions CI matrix across Python 3.11 and 3.12
- **Date:** 2026-12-26
- **Decision:** Run `ruff check .` and `pytest -q` on `ubuntu-latest` for Python `3.11` and `3.12` on pushes to `develop`, pull requests to `main`, and `workflow_dispatch`, with `permissions: contents: read` and pip caching keyed on `pyproject.toml`.
- **Reason:** Continuously verifies the declared `requires-python = ">=3.11"` contract while keeping CI fast and least-privilege.
- **Rejected option:** Testing only a single Python version (could miss 3.11 incompatibilities when developing locally on 3.12).

## ADR-004: Sentinel-2 window caching and Open-Meteo rain source precedence
- **Date:** 2026-12-26
- **Decision:** Cache Sentinel-2 confluence windows locally as atomic single-band GeoTIFFs plus `manifest.json` using `Resampling.bilinear` for reflectance bands and `Resampling.nearest` for discrete `scl` masks, extracting relative orbit (`R092`/`R135`) from `s2:product_uri` when `sat:relative_orbit` is absent, and keeping strict TLS enabled (no `GDAL_HTTP_UNSAFESSL`). For Hamrin rainfall, ingest Open-Meteo Archive (`open-meteo-archive`) with precedence over Forecast `past_days` (`open-meteo-forecast`), block dates beyond `as_of_date`, and report both missing calendar dates and `null` values.
- **Reason:** Nearest-neighbor resampling prevents corrupting categorical SCL class codes; strict TLS avoids silently disabling certificate checks; archive precedence prevents operational forecast runs from overwriting ERA5 reanalysis while still bridging recent archive lag without future leakage.
- **Rejected option:** Re-downloading COGs on every run, bilinearly resampling `scl`, setting `GDAL_HTTP_UNSAFESSL=YES`, or letting Forecast API overwrite historical ERA5 records.
