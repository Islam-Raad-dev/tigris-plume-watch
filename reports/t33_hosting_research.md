# T3.3 Hosting, Persistence, Cache Cap, CORS, and API Resource Research

- **Date:** 2026-12-28
- **Status:** Research only — **no deployment performed, no accounts created, no hosting/DB dependencies added yet**. Waiting on owner decision before writing `Dockerfile`, deploy skeleton, and persistence wiring.
- **Constraints respected (`PRD.md` P9/P11, `ADR-015`–`ADR-017`):** Free services only (zero credit card preferred); reproducible from a clean clone; read-only `/api/v1`; native 10 m true-color previews in separate `data/preview_cache/` (never touching `data/sentinel2_cache/` or `f3_v1`); compatible with daily unattended GitHub Actions runs (`T4.1` / `F12`, where CI runners wipe their disk between runs); no frontend code until Gate G3; no Firebase; no plume outline.

---

## 1. Measured API Memory, Disk Footprint, and Response Time

Measured directly on this workspace against real `data/tpw.db` (`1,001` scenes, `861` valid `f3_v1`, `3,282` Hamrin rain days, `6` model runs) in a single Python 3.12 process (live S3 COG fetch rendered to a temp directory; `data/sentinel2_cache/` untouched):

### 1.1 Storage & Image Footprint
- `data/tpw.db`: **`4.80 MB`** (expected annual growth `< 1 MB/year` for ~`73` scenes + `365` rain days).
- Installed Python runtime packages (`.venv/lib/python3.12/site-packages`): **`583.4 MB`** (dominated by `rasterio`/GDAL, `scikit-learn`, `scipy`, `numpy`, `pandas`, `pyproj`). A `python:3.12-slim` Docker image will be roughly `~700–850 MB`, fitting comfortably on `>= 2 GB` container disks.
- Native 10 m WGS84-aligned true-color preview PNG (`609x718` px, `ADR-017`, `n=6` real scenes): **`854.6–946.3 KiB`**, mean **`891.9 KiB` (`0.913 MB`)**.

### 1.2 Measured Process RSS & Endpoint Latencies (Single Worker, Local CPU)

| Step / Endpoint | Median (ms) | Max (ms) | Response Size | VmRSS (MB) | Peak RSS (MB) | Operational Note |
|---|---:|---:|---:|---:|---:|---|
| Bare Python 3.12 | — | — | — | `13.3` | — | Process start |
| Import `tpw.api.app` | `4,472.0` | `4,472.0` | — | `230.3` | `230.0` | Cold startup import cost (`sklearn`/`pandas`/`rasterio`) |
| `GET /api/v1/health` | `127.7` | `256.8` | `479 B` | `245.9` | `245.6` | Loads `f3_v1` rows to count authoritative valid scenes |
| `GET /api/v1/eta` | `8.6` | `17.2` | `1.7 KB` | `245.9` | `245.6` | Pure in-memory table |
| `GET /api/v1/geometry/river` | `5.0` | `11.9` | `1.7 KB` | `245.9` | `245.6` | Static pre-2026 polygons (no plume outline) |
| `GET /api/v1/observations?limit=50` | `180.8` | `258.1` | `24.2 KB` | `247.2` | `246.9` | Filters `f3_v1` validity in Python |
| `GET /api/v1/observations/{id}` | `10.8` | `20.0` | `1.8 KB` | `247.2` | `246.9` | Primary-key lookup |
| `GET /api/v1/rain?from=2026-03-15&to=2026-04-30` | `13.3` | `16.9` | `4.5 KB` | `247.2` | `246.9` | Causal rolling 17d + availability check |
| `GET /api/v1/status` | **`1,253.4`** | `1,359.3` | `3.2 KB` | `256.7` | `256.2` | Fits `1` `IsolationForest(300)` per request today |
| `GET /api/v1/replay/april-2026` (cold) | **`7,307.2`** | `7,307.2` | `164.5 KB` | `257.6` | `257.3` | Fits `8` causal `IsolationForest(300)` folds once |
| `GET /api/v1/replay/april-2026` (cached) | `297.3` | `361.3` | `164.5 KB` | `258.5` | `258.3` | Overhead is SHA-256 hashing `~900` JSON blobs |
| `GET /api/v1/observations/{id}/preview` (cold `MISS`) | **`22,454.8`** | `22,454.8` | `892.1 KB` | `296.2` | **`305.0`** | Sequential 3-band live S3 COG read + WGS84 warp |
| `GET /api/v1/observations/{id}/preview` (cached `HIT`) | `14.0` | `16.3` | `892.1 KB` | `296.2` | **`305.0`** | Instant disk read from `data/preview_cache/` |

### 1.3 Key Resource Takeaways for `512 MB` Free Containers
1. **Single worker is mandatory (`--workers 1`):** Peak RSS is **`305.0 MB`** (`~207 MB` headroom inside `512 MB`, `~195 MB` inside `500 MB`). Running `2` workers would OOM immediately (`~460–610 MB`).
2. **Guard concurrent preview renders & GDAL cache:** Setting `GDAL_CACHEMAX=32` (MB) and bounding concurrent uncached preview renders (e.g., `Semaphore(1)` or `(2)`) prevents simultaneous GDAL warps from spiking above `512 MB`.
3. **CPU bottleneck on `0.1 vCPU` hosts (Koyeb/Render):** On `0.1 vCPU`, uncached `/status` (`1.25 s` locally) and cold `/replay/april-2026` (`7.3 s` locally) could take `5–10 s` and `20–40 s` respectively. Caching `/status` in memory per `(as_of_date, latest_scene_id, latest_rain_date, counts)` and replacing `/replay/april-2026`'s full-JSON SHA-256 fingerprint with lightweight DB counts/max-timestamps cuts warm `/status` and `/replay` to `< 20 ms`. (In `T4.1`, `/status` can also read persisted daily `Assessment` rows.)
4. **Cold preview latency (`22.5 s`):** Fits inside standard proxy timeouts (Render ~`100 s`, Koyeb ~`60 s`, Railway `5 min`), and fetching the 3 RGB COG bands across 3 worker threads (optional small improvement) can roughly halve uncached preview latency to `~8–10 s`.

---

## 2. Free Backend Hosting Comparison (Verified Current Limits)

Verified from current provider documentation and pricing pages (`2026-12-28`):

| Option | Free Compute & Disk | Sleep / Cold Start | Region | Credit Card? | Billing / Overage Risk | Notes & Verdict |
|---|---|---|---|---|---|---|
| **H1. Koyeb Free (`Eco`)** ([docs](https://www.koyeb.com/docs/run/instances), [pricing](https://www.koyeb.com/pricing)) | `512 MB` RAM, `0.1 vCPU`, `2 GB` ephemeral NVMe, `1` web service, native Dockerfile | Sleeps after **1 hour** idle; fast **~1–5 s** microVM wake (+`~4.5 s` Python = **~6–10 s**) | **Frankfurt (DE)** or Washington D.C. | **No** *(anti-fraud checks may rarely ask for verification)* | None (hard caps) | **Strongest all-round free web host:** closest region to Iraq (Frankfurt), longest idle window (`1 h`), fast wake, no monthly credit burn. Needs external DB (Neon/Turso) + `--workers 1` + `/status` cache. |
| **H2. Railway Free Plan** ([pricing](https://railway.com/pricing)) | **`0.5 GB` (`500 MB`) RAM**, **`1 vCPU`** (10× Koyeb/Render CPU), `1` project / up to `3` services, **`0.5 GB` persistent volume** + `10 GB` bucket; **`$5/mo` free usage credit** | Sleeps after **5–10 min** idle (`0` compute charge while asleep), wakes automatically | US / EU regions | **No** (for Free Plan) | None (pauses when `$5` credit exhausted; volume data preserved) | **Best CPU performance (`1 vCPU`):** `IsolationForest` & GDAL run fast; includes `0.5 GB` persistent volume. Trade-offs: sleeps quickly (`5–10 min`), `500 MB` RAM (`12 MB` tighter than `512 MB`), and pauses if `$5/mo` credit runs out under heavy traffic. |
| **H3. Render Free Web Service** ([docs](https://render.com/docs/free)) | `512 MB` RAM, `0.1 vCPU`, ephemeral disk, `750` instance hrs/mo, limited free outbound bandwidth (`~5 GB`/mo on Hobby) | Sleeps after **15 min** idle; slow **~30–60 s** cold start | US / EU (Frankfurt) | **No** | None (suspends if no card) | **Reliable backup**, but `15 min` sleep + `30–60 s` cold starts give noticeably worse UX than Koyeb/Railway. **Never use Render Free Postgres** (auto-deleted after 30 days). |
| **H4. Hugging Face Spaces (Docker)** ([pricing](https://huggingface.co/pricing)) | `16 GB` RAM, `2 vCPU`, `50 GB` ephemeral | 48 h idle sleep | Global | **Paid PRO (`$9/mo`) required** for Docker SDK (`HTTP 402` on free accounts) | Paid subscription | **Disqualified** — Docker Spaces are no longer free on personal free accounts (violates PRD P11 free-only). |
| **H5. Fly.io** ([pricing](https://fly.io/docs/about/pricing/)) | Up to 3 Machines, `$5/mo` credit | Configurable | Global | **Yes** (after `$1` / 7-day trial) | **Auto-switches to Pay-As-You-Go past `$5`** | **Disqualified** — requires credit card and bills overages automatically. |
| **H6. Oracle Cloud / GCP / AWS** | Varies (e.g., OCI Always Free ARM, GCP Cloud Run) | Always-on / serverless | Global | **Yes** (upfront card mandatory) | Potential overage risk | **Disqualified** unless owner explicitly opts to attach a card. |

---

## 3. Database Persistence Comparison (Critical for Ephemeral Hosts + `T4.1` Daily Job)

Both free web containers (Koyeb/Render) and GitHub Actions runners (`T4.1`, PRD P9) wipe local disks between runs. Even on Railway's `0.5 GB` persistent volume, a GitHub Actions runner cannot mount that volume directly.

| Option | Verified Free Quotas | Pause / Expiry Rule | Credit Card? | Direct Write from GitHub Actions (`T4.1`)? | Code & Licence Impact | Verdict |
|---|---|---|---|---|---|---|
| **D1. Neon Free PostgreSQL** ([docs](https://neon.com/docs/manage/free-plan)) | **`1 GB`** storage/project (`4.8 MB` DB = `< 0.5%`), **`100 CU-hrs/mo`** (~`400` active hrs at `0.25 CU`), `5 GB` egress/mo, `10` branches | Scales to zero after `5 min` idle (auto-wakes transparently on query); **never expires, no 7-day manual pause** | **No** (suspends on cap, zero billing) | **Yes** — standard TLS PostgreSQL URL shared by API + `T4.1` | Keep SQLite default locally & in tests; add pure-Python **`pg8000`** (`BSD-3-Clause`, zero C/libpq bloat) or `psycopg` (`LGPL-3.0`). Verify Alembic migrations `0001`–`0003` on Postgres. | **RECOMMENDED** |
| **D2. Turso Free (`libSQL`)** ([pricing](https://turso.tech/pricing)) | **`5 GB`** storage, `500M` row reads/mo, `10M` row writes/mo, up to `100` DBs | **No inactivity pause** | **No** | **Yes** | Add **`sqlalchemy-libsql`** (`MIT`, SQLAlchemy 2.0 + Alembic + Python 3.12). Keeps SQLite dialect, but smaller SQLAlchemy/Alembic ecosystem than Postgres (needs migration compatibility check). | **Strong alternative** |
| **D3. Supabase Free PostgreSQL** ([pricing](https://supabase.com/pricing)) | `500 MB` DB, `5 GB` egress, `1 GB` file storage | **Pauses after 7 days of inactivity** (requires manual dashboard resume; `0` backups) | **No** | Yes (until paused) | Same Postgres driver as Neon | **Not recommended** (Neon offers 2× storage without manual 7-day pause) |
| **D4. Render Free PostgreSQL** | `1 GB` | **Permanently deleted after 30 days** | No | Yes (until deleted) | Same | **Disqualified** |
| **D5. Local SQLite on Railway `0.5 GB` Volume** | `500 MB` persistent volume (shared with `$5/mo` credit) | Persists across sleep/redeploy | No | **No** — requires running `T4.1` as a Railway Cron Job instead of GitHub Actions (and managing concurrent SQLite write locking / shared volume) | Zero DB driver change | **Viable only if owner chooses Railway + Railway Cron over GitHub Actions** |

---

## 4. Preview Cache Size Cap (`data/preview_cache/`)

Based on measured production native 10 m PNG sizes (`ADR-017`: **`891.9 KiB` / `0.913 MB` mean**, `854.6–946.3 KiB` range):

| Cap Setting (`TPW_PREVIEW_CACHE_MAX_BYTES`) | Approx. Cached Native 10 m Scenes | Share of `2 GB` Ephemeral Container Disk | Coverage Assessment |
|---|---:|---:|---|
| `50 MB` | ~`54` scenes | `2.5%` | Covers all `9` April 2026 scenes (`~8.2 MB`) + `~45` viewed scenes |
| **`100 MB` (Recommended default)** | **~`109` scenes** | **`5.0%`** | Covers all `9` April 2026 scenes + `~100` viewed historical/recent scenes with ample disk safety margin |
| `250 MB` | ~`273` scenes | `12.5%` | Generous if disk >= `2 GB`, still wiped on container restart/sleep |

**Recommended cap mechanism (to implement once approved):**
- Add `TPW_PREVIEW_CACHE_MAX_BYTES` (default `100 * 1024 * 1024` = `100 MB`) to `Settings`.
- On every cache `HIT`, touch file `mtime` (`os.utime`) for LRU recency; after every cache `MISS` atomic write, evict oldest-`mtime` `*_10m_rgb.png` files until total bytes in `preview_cache_dir <= max_bytes` (strictly isolated from `data/sentinel2_cache/`).
- Pair with existing HTTP `Cache-Control: public, max-age=86400` so user browsers also cache viewed previews locally.
- Keep `data/preview_cache/` on ephemeral container disk (zero paid object storage, zero credit card); restarts wipe it cleanly and re-render on first view without impacting DB or non-preview endpoints.

---

## 5. Same-Origin vs CORS for the Future Website (Post-Gate-G3)

| Approach | How It Works | Pros | Cons / Trade-offs |
|---|---|---|---|
| **W1a. Same-Origin via FastAPI Static Mount** | FastAPI serves built frontend assets at `/` and API at `/api/v1` from the same container | Zero CORS config; single host; zero extra account; simple PWA scope | **Poor cold-start UX:** when the free backend sleeps, users wait `6–60 s` on a blank screen instead of seeing the Arabic UI shell & loading skeleton immediately; consumes backend bandwidth for static assets |
| **W1b. Same-Origin via Frontend Edge Proxy** | Static PWA on **Netlify** (`_redirects` proxy) or **Cloudflare Pages** (Pages Function worker) proxies `/api/v1/*` to backend | Instant UI shell from edge CDN; zero CORS preflights; single browser origin | Netlify caps free bandwidth at **`~15 GB/mo`** (`300 credits/mo` at `20 credits/GB`); Cloudflare Pages static `_redirects` does not proxy external origins (requires maintaining a Worker proxy with 10 ms CPU/req limit and proxy timeout nuances for `22 s` cold previews) |
| **W2. Cross-Origin Read-Only CORS Allowlist + Cloudflare Pages Static PWA (Recommended)** | Static PWA on **Cloudflare Pages** (unlimited static bandwidth, `$0`, no card) calls backend `/api/v1/*` directly; FastAPI enables `CORSMiddleware` from explicit `TPW_CORS_ORIGINS` env var | **Instant UI shell** even while API wakes (`FE-01` loading state works cleanly); **unlimited** free static bandwidth; zero proxy layer; read-only `GET`-only with `allow_credentials=False` has minimal attack surface; still 100% compatible with W1a/W1b later | Must configure `TPW_CORS_ORIGINS` to exact frontend origin(s) (default `[]` = closed) AND explicitly set `expose_headers=["X-TPW-Bounds-WGS84", "X-TPW-Width-Px", "X-TPW-Height-Px", "X-TPW-Resolution-M", "X-TPW-Band-Composition", "X-TPW-Cache-Status"]` so browser `fetch()` can read preview bounds headers |

---

## 6. Summary Recommendation for Owner Decision

1. **Database Persistence:** **Neon Free PostgreSQL** (`D1`) with pure-Python `pg8000` (`BSD-3-Clause`), keeping SQLite as the local/test default. Works seamlessly with both stateless free API containers and `T4.1` GitHub Actions daily runs, requires no credit card, never expires, and never pauses after 7 days.
2. **Backend API Host (pick one):**
   - **Primary pick — Koyeb Free (`H1`, Frankfurt):** Best latency to Iraq, longest awake window (`1 h`), fast `~6–10 s` cold start, `512 MB` RAM, no card, zero monthly credit depletion risk. Pair with lightweight in-memory `/status` caching and fast `/replay` fingerprinting so `0.1 vCPU` stays responsive.
   - **Strong alternative — Railway Free (`H2`):** If you prefer **`1 vCPU` (10× faster CPU for `M1` & native 10 m warps)** over `1 h` awake time (accepting `5–10 min` sleep and the `$5/mo` credit ceiling). Still pair with Neon so `T4.1` can run in GitHub Actions (or switch `T4.1` to Railway Cron if you want single-vendor SQLite on Railway's `0.5 GB` volume).
3. **Preview Cache Cap & Memory Guardrails:** Default `TPW_PREVIEW_CACHE_MAX_BYTES = 100 MB` (~`109` native 10 m PNGs) with LRU eviction + `--workers 1` + `GDAL_CACHEMAX=32` + bounded preview-render concurrency (`Semaphore(1)`/`(2)`).
4. **Future Frontend Networking:** Enable configurable read-only **`GET`-only `TPW_CORS_ORIGINS`** (default `[]`, `allow_credentials=False`, `expose_headers` for `X-TPW-*`) targeting **Cloudflare Pages** for the post-Gate-G3 static PWA (keeping same-origin proxy optional later).
5. **Small Performance Improvements (can be included in T3.3 if approved):** Cache `/status` per DB freshness/date, use lightweight SQL fingerprint for `/replay/april-2026`, and optionally parallelize the 3 RGB COG band reads inside `fetch_native_10m_rgb_window` to cut cold preview latency from `~22 s` to `~8–10 s`.
