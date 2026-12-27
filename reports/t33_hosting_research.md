# T3.3 Hosting, Persistence, Cache Cap, CORS, Precomputation, and API Resource Research

- **Date:** 2026-12-28 (corrected and re-verified from official provider pages per owner review)
- **Status:** **Owner decision locked (`ADR-018`)** — **Render Free Web Service (Frankfurt) + Neon Free PostgreSQL (AWS Europe Frankfurt `aws-eu-central-1`)**, SQLite kept default locally and in tests, `100 MB` LRU preview cache cap, read-only `GET`-only CORS allowlist, single worker (`--workers 1`), precomputed status / April 2026 replay / April + latest previews persisted in Neon, and `T3.3` shipped in its own PR (`PR8a`; `T4.1` follows in `PR8b`).
- **Constraints respected (`PRD.md` P9/P11, `ADR-015`–`ADR-018`):** Free services only (stop immediately if a credit card or payment is required); reproducible from a clean clone; read-only `/api/v1`; native 10 m true-color previews in separate `data/preview_cache/` (never touching `data/sentinel2_cache/` or `f3_v1`); compatible with daily unattended GitHub Actions runs (`T4.1` / `F12`, where CI runners wipe their disk between runs); no data files or secrets committed to Git; no frontend code until Gate G3; no Firebase; no plume outline.

---

## 1. Measured API Memory, Disk Footprint, and Response Time

Measured directly on this workspace against real `data/tpw.db` (`1,001` scenes, `861` valid `f3_v1`, `3,282` Hamrin rain days, `6` model runs) in a single Python 3.12 process (live S3 COG fetch rendered to a temp directory; `data/sentinel2_cache/` untouched):

### 1.1 Storage, Egress & Image Footprint
- `data/tpw.db` (core tables): **`4.80 MB`** (`scene.assets_json` = `1.04 MB`, `feature(f3_v1)` = `0.93 MB`; expected annual growth `< 1 MB/year` for ~`73` scenes + `365` rain days).
- Precomputed payloads stored in DB (`precomputed_artifact` + `precomputed_preview` for all `9` April 2026 scenes + `2026-03-28` pre-April carry scene + `2026-12-23` latest scene = `11` native 10 m PNGs + status + April replay JSON): **`~10.2 MB`** total -> combined Neon DB size **`~15–18 MB`** (`< 2%` of Neon's `1 GB` Free storage).
- Installed Python runtime packages (`.venv/lib/python3.12/site-packages`): **`583.4 MB`** (dominated by `rasterio`/GDAL, `scikit-learn`, `scipy`, `numpy`, `pandas`, `pyproj`; adding pure-Python `pg8000` adds `< 1 MB`).
- Native 10 m WGS84-aligned true-color preview PNG (`609x718` px, `ADR-017`, `n=6` real scenes): **`854.6–946.3 KiB`**, mean **`891.9 KiB` (`0.913 MB`)**.

### 1.2 Measured Process RSS & Endpoint Latencies Before Precomputation (Single Worker, Local CPU)

| Step / Endpoint | Median (ms) | Max (ms) | Response Size | VmRSS (MB) | Peak RSS (MB) | Operational Note (Before Precomputation) |
|---|---:|---:|---:|---:|---:|---|
| Bare Python 3.12 | — | — | — | `13.3` | — | Process start |
| Import `tpw.api.app` | `4,472.0` | `4,472.0` | — | `230.3` | `230.0` | Cold startup import cost (`sklearn`/`pandas`/`rasterio`) |
| `GET /api/v1/health` | `127.7` | `256.8` | `479 B` | `245.9` | `245.6` | Previously loaded all `1,001` scenes + `f3_v1` (~`2.0 MB` DB read!) |
| `GET /api/v1/eta` | `8.6` | `17.2` | `1.7 KB` | `245.9` | `245.6` | Pure in-memory table |
| `GET /api/v1/geometry/river` | `5.0` | `11.9` | `1.7 KB` | `245.9` | `245.6` | Static pre-2026 polygons (no plume outline) |
| `GET /api/v1/observations?limit=50` | `180.8` | `258.1` | `24.2 KB` | `247.2` | `246.9` | Previously loaded all `1,001` scenes before slicing `50` |
| `GET /api/v1/observations/{id}` | `10.8` | `20.0` | `1.8 KB` | `247.2` | `246.9` | Primary-key lookup |
| `GET /api/v1/rain?from=2026-03-15&to=2026-04-30` | `13.3` | `16.9` | `4.5 KB` | `247.2` | `246.9` | Causal rolling 17d + availability check |
| `GET /api/v1/status` | **`1,253.4`** | `1,359.3` | `3.2 KB` | `256.7` | `256.2` | Fit `1` `IsolationForest(300)` per request (too slow on `0.1 CPU`) |
| `GET /api/v1/replay/april-2026` (cold) | **`7,307.2`** | `7,307.2` | `164.5 KB` | `257.6` | `257.3` | Fit `8` causal `IsolationForest(300)` folds (35–60 s on `0.1 CPU`) |
| `GET /api/v1/replay/april-2026` (cached) | `297.3` | `361.3` | `164.5 KB` | `258.5` | `258.3` | Overhead was SHA-256 hashing `~900` full JSON dicts |
| `GET /api/v1/observations/{id}/preview` (cold `MISS`) | **`22,454.8`** | `22,454.8` | `892.1 KB` | `296.2` | **`305.0`** | Sequential 3-band live S3 COG read + WGS84 warp |
| `GET /api/v1/observations/{id}/preview` (cached `HIT`) | `14.0` | `16.3` | `892.1 KB` | `296.2` | **`305.0`** | Instant disk read from `data/preview_cache/` |

### 1.3 Key Resource & Egress Takeaways for Render `0.1 CPU` / `512 MB` RAM + Neon `5 GB` Egress
1. **Single worker is mandatory (`--workers 1`):** Peak RSS during on-demand GDAL warp is **`305.0 MB`** (`~207 MB` headroom inside `512 MB`). Running `2` workers would OOM immediately (`~460–610 MB`).
2. **Guard concurrent on-demand preview renders & GDAL cache:** Set `GDAL_CACHEMAX=32` (MB), `OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, and serialize uncached S3/GDAL preview renders with `Semaphore(1)` so concurrent uncached historical preview requests never stack GDAL memory spikes above `512 MB`.
3. **Eliminate on-request ML & GDAL work for core user flows (`0.1 CPU`):** Precomputing `/status` (plus the latest valid scene's causal M1 score), `/replay/april-2026`, and all April 2026 + pre-April carry + latest native 10 m previews inside Neon removes `IsolationForest` fitting and S3/GDAL warping from the hot path completely while producing **identical** results (Section 7).
4. **Eliminate unnecessary full-table DB reads (`5 GB/mo` Neon egress):** Loading all `1,001` `Scene` + `Feature` rows (`~2.0 MB`) on every `/health`, `/status`, `/replay`, or `/observations` call would burn Neon's `5 GB/mo` egress quickly. Using precomputed rows + lightweight SQL aggregate fingerprints reduces `/health` to `< 2 KB`, `/status` to `< 5 KB`, and warm `/replay` to `< 1 KB` of Postgres egress.

---

## 2. Free Backend Hosting Comparison (Corrected & Re-Verified from Official Pages, 2026-12-28)

Re-verified directly against official provider pages and changelogs on `2026-12-28` (correcting earlier errors on Koyeb and Railway):

| Option | Verified Official Compute & Limits | Sleep / Cold Start | Region | Credit Card? | Billing / Overage Policy | Verdict |
|---|---|---|---|---|---|---|
| **H1. Render Free Web Service** — **CHOSEN (`ADR-018`)** ([free docs](https://render.com/docs/free), [pricing](https://render.com/pricing), [bandwidth](https://render.com/docs/outbound-bandwidth), [pipeline](https://render.com/docs/build-pipeline), [regions](https://render.com/docs/regions), [docker](https://render.com/hosting/docker), [FAQ](https://render.com/docs/faq)) | **`0.1 CPU`**, **`512 MB` RAM**, single instance, native **Dockerfile** (`runtime: docker`), **ephemeral filesystem only** (lost on every spin-down/restart/redeploy; no persistent disk, no SSH, no one-off jobs on Free). Workspace Hobby (`$0/mo`) quotas: **`750` Free instance hrs/mo** (consumed only while awake), **`5 GB/mo` outbound bandwidth** (updated from legacy `100 GB`), **`500` build pipeline mins/mo** (Starter `2 CPU / 8 GB` builder), up to `25` services, `2` custom domains + managed TLS. | Spins down after **`15 min`** without inbound HTTP/WS traffic; wakes in **`~1 min`** (`/robots.txt` while spun down returns `Disallow: /` without waking). Render may also restart Free services at any time. | **Frankfurt (DE)** (`frankfurt`), Oregon, Ohio, Virginia, Singapore *(fixed at creation)* | **Official docs/Docker/FAQ: No card required** (`render.com/hosting/docker`, `render.com/docs/your-first-deploy`). **Verified caveat:** Render's automated anti-abuse filter **sometimes** prompts new accounts for a `$1` reversible card check before first deploy (`community.render.com`). **Owner rule: do not add a card; stop immediately if prompted.** | **Without a payment method:** exceeding `5 GB` bandwidth or `750` hrs **suspends Free services** until next month (`0` charges); exceeding `500` build mins pauses new builds while existing deploys keep running. *(Adding a card enables `$0.15/GB` bandwidth overage billing — never add a card!)* | **SELECTED (`ADR-018`)** — Co-located in **Frankfurt** with Neon (`aws-eu-central-1`), predictable `750 h/mo` + `512 MB` RAM, native `Dockerfile` + `render.yaml`. Pair with **Neon precomputation** to overcome `0.1 CPU` and ephemeral disk. **Never use Render Free Postgres** (expires 30 days after creation). |
| **H2. Koyeb** ([pricing](https://www.koyeb.com/pricing), [Mistral AI transition blog, 2026-02-17](https://www.koyeb.com/blog/koyeb-is-joining-mistral-ai-to-build-the-future-of-ai-infrastructure)) | **Free/Starter plan is CLOSED to new users.** New signups must subscribe to **Pro (`$29/mo + compute`)**, Scale (`$299/mo + compute`), or Enterprise (`$1,000+/mo`). *(Older `/docs/faqs/pricing` text applies only to grandfathered legacy orgs; earlier research report missed the Feb 17, 2026 closure.)* | N/A | N/A | **Yes — mandatory payment method & paid plan** for new accounts | Paid subscription (`$29/mo+`) | **DISQUALIFIED** — Free plan closed to new users (violates PRD P11 free-only). |
| **H3. Railway Free Plan** ([pricing](https://railway.com/pricing), [free-plan docs](https://docs.railway.com/pricing/free-plan), [Changelog #0319, 2026-12-04](https://railway.com/changelog/2026-12-04-free-plan-5-dollars)) | **Important correction & nuance:** Historically (and still echoed in older guides, earlier Railway docs snippets, and Render's 2026 comparison), Railway's post-trial Free plan gave only **`$1/month`** after the one-time 30-day `$5` Trial. On **2026-12-04** (`Changelog #0319`), Railway updated its official Free plan page to `$5/mo` usage credit (resets monthly, no rollover). Free resource caps: `0.5 GB` (`500 MB`) RAM, `1 vCPU`, `1 GB` ephemeral disk, `0.5 GB` volume, `1` project / `3` services; **no region choice** (cannot pin Frankfurt), **no custom domains on container services**, **no cron jobs**, and unverified accounts fall into a **"Limited Trial"** with restricted network access. | Sleeps after **5–10 min** without outbound traffic (`0` compute charge while asleep) | Cannot choose region on Free | **No** (for Free / Trial) | Hard stop when monthly credit (`$1/mo` legacy / `$5/mo` Dec 2026 changelog) is exhausted; Trial volumes deleted 30 days after expiry if not transitioned | **Not chosen (`ADR-018`)** — Owner chose Render Free + Neon Free; Railway Free also lacks region selection (no Frankfurt pin), has tighter `500 MB` RAM, and historically offered only `$1/mo` post-trial credit. |
| **H4. Hugging Face Spaces (Docker)** ([pricing](https://huggingface.co/pricing)) | Paid PRO (`$9/mo`) required for Docker SDK (`HTTP 402` on free accounts) | 48 h | Global | **Yes** | Paid subscription | **DISQUALIFIED** — Not free for Docker Spaces. |
| **H5. Fly.io** ([pricing](https://fly.io/docs/about/pricing/)) | No ongoing free tier for new accounts; Pay-As-You-Go past trial | Configurable | Global | **Yes** | Auto-bills overages | **DISQUALIFIED** — Card required & pay-as-you-go billing. |
| **H6. Oracle Cloud / GCP / AWS** | Always-free tiers require upfront card verification | Varies | Global | **Yes** | Potential overage risk | **DISQUALIFIED** — Requires upfront credit card. |

---

## 3. Database Persistence Comparison (Verified Official Limits, 2026-12-28)

Both Render Free containers and GitHub Actions runners (`T4.1`, PRD P9) wipe local disks between runs, so durable relational data (and precomputed API artifacts/previews) must live in a managed free database reachable over TLS from both Render and GitHub Actions:

| Option | Verified Official Free Quotas | Pause / Expiry Rule | Credit Card? | Direct Write from GitHub Actions (`T4.1`)? | Code & Licence Impact | Verdict |
|---|---|---|---|---|---|---|
| **D1. Neon Free PostgreSQL** — **CHOSEN (`ADR-018`)** ([pricing](https://neon.com/pricing), [plans docs](https://neon.com/docs/introduction/plans), [regions](https://neon.com/docs/introduction/regions), [secure connect](https://neon.com/docs/connect/connect-securely)) | **`$0/month` permanent Free plan (not a trial):** **`1 GB`** Postgres storage/project (`20 GB` account total across up to `100` projects; our DB + 11 precomputed previews = `~16 MB` = `< 2%`), **`100 CU-hours/project/month`** (~`400` active hrs at `0.25 CU`; autoscales up to `2 CU` / `8 GB` RAM), **`5 GB/project/month`** public network egress, `10` branches/project, `6-hour` instant restore history, `1` manual snapshot. Region **`aws-eu-central-1` (AWS Europe — Frankfurt)** matches Render Frankfurt *(fixed at project creation)*. | **Scale to zero after `5 min` idle** (cannot disable on Free; `0` CU-hours accrued while suspended; wakes transparently on query). **Never expires; no 7-day manual dashboard pause.** *(Note: Azure regions are deprecated; use AWS Frankfurt `aws-eu-central-1`.)* | **Explicitly NO** (`neon.com/pricing`: *"The Free plan is permanent, not a trial, and doesn't require a credit card."*) | **Yes** — standard TLS PostgreSQL URL (pooled `-pooler` for Render API, direct unpooled URL for Alembic migrations & bulk copy). | Keep **SQLite default** locally and in tests; add pure-Python **`pg8000==1.31.8`** (`BSD-3-Clause`; Neon-verified SNI via `scramp==1.5.0` `MIT-0`), strict `certifi` `SSLContext` (`verify-full` equivalent) handling Neon's `?sslmode=require&channel_binding=require` URL automatically, plus `pool_pre_ping=True` & `pool_recycle=300`. | **SELECTED (`ADR-018`)** |
| **D2. Turso Free (`libSQL`)** ([pricing](https://turso.tech/pricing)) | `5 GB` storage, `500M` reads/mo, `10M` writes/mo | No inactivity pause | No | Yes | Smaller SQLAlchemy/Alembic ecosystem (`sqlalchemy-libsql`) | Not chosen (`ADR-018`) |
| **D3. Supabase Free PostgreSQL** ([pricing](https://supabase.com/pricing)) | `500 MB` DB, `5 GB` egress | **Pauses after 7 days inactivity** (manual resume required) | No | Yes (until paused) | Standard Postgres | Not recommended |
| **D4. Render Free PostgreSQL** ([free docs](https://render.com/docs/free)) | `1 GB` storage, `256 MB` RAM | **Expires 30 days after creation** (14-day grace, then deleted) | No | Yes (until expired) | Standard Postgres | **DISQUALIFIED** |

---

## 4. Preview Cache Size Cap (`data/preview_cache/`) — Locked at `100 MB` LRU (`ADR-018`)

Based on measured production native 10 m PNG sizes (`ADR-017`: **`891.9 KiB` / `0.913 MB` mean**, `854.6–946.3 KiB` range):
- **`TPW_PREVIEW_CACHE_MAX_BYTES = 104,857,600` (`100 MB` default, `ADR-018`):** holds **`~109`** native 10 m true-color PNGs on Render's ephemeral disk (`~5%` of a typical `2 GB` disk) — covering all `11` precomputed April + latest previews (`~10 MB`) plus `~98` ad-hoc viewed historical scenes.
- **LRU mechanism (`src/tpw/api/preview.py`):**
  - On every local disk `HIT`, refresh `mtime` via `os.utime(path, None)` so recently viewed previews stay hot.
  - After every atomic write (whether hydrated from Neon `precomputed_preview` or rendered on demand from S3), evict oldest-`mtime` `*_10m_rgb.png` files in `preview_cache_dir` until `total_bytes <= max_cache_bytes` (never deleting the newly written file and never touching `data/sentinel2_cache/`).
  - Serialize uncached S3/GDAL renders with `threading.Semaphore(1)` (`PREVIEW_MAX_CONCURRENT_RENDERS = 1`) and `GDAL_CACHEMAX=32` to protect `512 MB` RAM.
  - Retain `Cache-Control: public, max-age=86400` so browsers also cache viewed previews locally.

---

## 5. Cross-Origin Read-Only CORS Allowlist (`ADR-018`)

- Configured via `TPW_CORS_ORIGINS` (comma-separated explicit origins, e.g. `https://tigris-plume-watch.pages.dev`; **empty by default = CORS closed**).
- Enabled strictly read-only: `allow_methods=["GET"]`, `allow_credentials=False`, `allow_headers=[]`, and `expose_headers=["X-TPW-Bounds-WGS84", "X-TPW-Width-Px", "X-TPW-Height-Px", "X-TPW-Resolution-M", "X-TPW-Band-Composition", "X-TPW-Cache-Status"]` so a future post-Gate-G3 static PWA (e.g., Cloudflare Pages) can read georeferenced bounds headers directly while still showing its loading shell instantly during Render's ~1 min wake-up.

---

## 6. Precomputation Architecture for Render `0.1 CPU` & Survival Across Restarts (Zero Committed Data Files)

Because Render Free gives only **`0.1 CPU`** and wipes its local filesystem on every spin-down (`15 min` idle), restart, or redeploy, computing `IsolationForest(300)` or warping 3 Sentinel-2 COGs on demand for core screens would cause 10–60 s delays. At the same time, **no data files (`data/tpw.db`, rasters, or PNGs) may be committed to Git**.

**How precomputed data is stored and survives restarts cleanly (`ADR-018`):**
1. **Durable storage in Neon Free PostgreSQL (zero extra accounts, zero committed files):**
   Alembic migration `0004_add_precomputed_tables` adds two tables inside the existing database (`data/tpw.db` locally, copied into Neon PostgreSQL for deployment):
   - `precomputed_artifact(key PK, fingerprint, model_run_id, payload JSON, computed_at)` storing:
     - `health_summary`: authoritative `f3_v1` valid-scene count and latest valid timestamp keyed by fast SQL aggregates (`< 2 KB` Postgres egress per `/health`).
     - `status_snapshot`: exact precomputed `StatusResponse` JSON for `as_of_date`, **plus** the precomputed causal `M1` anomaly decision & score `(is_anomalous, anomaly_score)` for the latest valid scene and latest attempted scene.
       - On the precomputed date: `/api/v1/status` returns the exact snapshot in **< 10 ms** (**0** `IsolationForest` fits).
       - On **subsequent calendar days** before the next daily job runs (e.g., Render waking up 1–10 days later with unchanged scenes): `/api/v1/status` reuses the precomputed causal `M1` score from Neon, fetches only the last 31 days of `rain_day` (`< 1 KB`), and runs pure-Python `evaluate_rain_flag` + `assess_risk_state` + `render_arabic_advisory` + `serialize_eta_table` in **< 5 ms** — guaranteeing **0** `IsolationForest` fits AND **exact** `STALE` transition after 7 days, rain-staleness transition after 2 days, and ETA expiry (results never drift and never show stale `NORMAL`).
     - `april_2026_replay`: exact precomputed 30-day strictly causal `AprilReplayResponse` JSON (`~165 KB`), validated against a fast SQL freshness fingerprint (`< 1 KB`) and cached in process memory on first hit (**0** `IsolationForest` fits on request).
   - `precomputed_preview(scene_id PK FK->scene.id, png_bytes BYTEA/BLOB, width_px, height_px, resolution_m, bounds_wgs84 JSON, size_bytes, rendered_at)` storing native 10 m true-color PNGs for ONLY the curated high-traffic set:
     - All `9` April 2026 scenes (`2026-04-04, 05, 07, 12, 14, 17, 22, 24, 30`)
     - The last pre-April valid scene (`2026-03-28`, shown on Replay days Apr 1–3)
     - The latest valid & latest attempted scene (`2026-12-23`, shown on Home & Evidence)
     - Total: **`11` PNGs (`~10 MB`)** — `< 1%` of Neon's `1 GB` Free storage!
2. **Exact survival path across Render restarts:**
   - Local developer runs `scripts/precompute_cache.py` (which fills `precomputed_artifact` and `precomputed_preview` locally without touching `data/sentinel2_cache/` or `f3_v1`), then runs `scripts/copy_sqlite_to_postgres.py` to copy `data/tpw.db` (read-only source) safely into Neon PostgreSQL.
   - Later in `T4.1`, the daily GitHub Actions job will refresh `status_snapshot` and the latest scene's `precomputed_preview` in Neon automatically after each run.
   - When Render wakes from sleep with an **empty ephemeral disk (`data/preview_cache/` wiped)**:
     - `/api/v1/health`, `/api/v1/status`, and `/api/v1/replay/april-2026` read directly from Neon's `precomputed_artifact` (**0** ML fits, **identical** results to live computation).
     - `/api/v1/observations/{id}/preview` for any April or latest scene reads the precomputed PNG from Neon `precomputed_preview` (~`150 ms` Frankfurt-to-Frankfurt, **0** S3 reads, **0** GDAL RAM/CPU), hydrates Render's local `100 MB` LRU `data/preview_cache/` atomically (`X-TPW-Cache-Status: PRECOMPUTED`), and serves all subsequent hits from local disk in `~14 ms` (`X-TPW-Cache-Status: HIT`, `0` Neon egress).
     - Any other historical scene (the remaining `~988` scenes) remains strictly on-demand from Element 84 / S3 COGs into local `data/preview_cache/` (never written into Neon, keeping Neon `< 20 MB` forever).
     - If a database has no precomputed rows (e.g., fresh SQLite in tests or clean local clones), every endpoint transparently falls back to exact live computation with identical outputs.

### 6.1 Verified Post-Precomputation & `0.1 CPU / 512 MB` Docker Container Measurements (`2026-12-28`)

- **Local real-DB parity verification (`data/tpw.db` upgraded to `0004`, `11` curated previews = `10,051,758` B / `10.05 MB`, total `data/tpw.db` = `15 MB`, `data/sentinel2_cache/` untouched):**
  - `100%` byte-for-byte JSON parity between live computation and precomputed responses with `fit_plume_detector` and remote S3 fetching disabled (`0` ML fits, `0` S3 fetches):
  - `GET /api/v1/status` (`2026-12-28` `NORMAL`): `970.5 ms` live -> **`32.8 ms`** precomputed (`21.0 ms` on day-advanced `2026-12-30` `STALE`, `0` ML fits).
  - `GET /api/v1/replay/april-2026`: `6,920.9 ms` live -> **`31.0 ms`** precomputed (`0` ML fits).
  - Curated native 10 m previews (`11` scenes): `22,454.8 ms` live S3 -> **`14.1 ms`** median DB hydration (`PRECOMPUTED`), **`8.3 ms`** median local disk `HIT`.
  - Lazy-importing `rasterio`/`pyproj`/`PIL`/`pandas`/`scikit-learn` reduced bare `import tpw.api.app` RSS from `230.3 MB` (`4.47 s`) to **`72.4 MB` (`1.35 s`)**.
- **Real Docker container smoke test constrained to Render Free limits (`docker run --cpus=0.1 --memory=512m`, `python:3.12-slim` + `libexpat1`, `--workers 1`, `PORT=10000`, read-only mounted precomputed DB, empty `/tmp/tpw_preview_cache`):**
  - Docker image size: `950 MB` (build context `169 KB`–`1.02 MB`; zero `data/`, `.env`, or private files included).
  - Cold boot to `/api/v1/health` HTTP `200` on `0.1 CPU`: **`35.22 s`**.
  - Endpoint latencies on `0.1 CPU`: `/api/v1/health` **`297.0 ms`**, `/api/v1/status` **`308.4 ms`**, `/api/v1/replay/april-2026` **`397.7 ms`**, `2026-04-05` preview **`301.6 ms`** (`PRECOMPUTED`) -> **`99.0 ms`** (`HIT`), `2026-12-23` latest preview **`199.3 ms`** (`PRECOMPUTED`).
  - Live container memory (`docker stats`): **`77.32 MiB / 512 MiB` (`15.10%`)** — leaving **`~434 MiB`** headroom inside Render Free's `512 MB` limit. All on-demand ML/GIS libraries (`rasterio`, `pyproj`, `PIL`, `sklearn`, `pandas`, `pg8000`) verified importable inside the container (`libexpat1` added after initial slim-image smoke test caught `ImportError: libexpat.so.1`).
