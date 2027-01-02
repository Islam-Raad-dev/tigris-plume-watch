# Tigris Plume Watch — Web Frontend (`web/`)

Arabic (RTL) specialist monitoring website for **Tigris Plume Watch (مرصد بقعة دجلة)**, built with React 19, Vite 6, strict TypeScript, React Router 7, Leaflet 1.9, plain CSS variables (`design/DESIGN.md`), and self-hosted `IBM Plex Sans Arabic` (`ADR-022`, `ADR-023`, `ADR-024`).

> **Scope & safety note:** This v1 website is for water and environment specialists and ships **without alerts or notifications**. It displays the approved backend farmer advisory unchanged under `"الإرشاد الموجه للمربي"`, uses native 10 m Sentinel-2 true-color previews from the backend with **zero third-party map tiles** and **zero plume outlines**, and never certifies water safety or predicts fish deaths. **Not deployed yet** (`ADR-019`, `FRONTEND_PRD.md` §3).

---

## 1. Prerequisites
- **Node.js 20+** and **npm 10+** (verified on Node `v20.20.2`, npm `10.8.2`).
- Running local backend API (`backend/`, default `http://127.0.0.1:8000`) for live data, previews, and Playwright E2E tests. See [backend/README.md](../backend/README.md).

Install dependencies:

```bash
cd web
npm ci
```

---

## 2. Running Locally

### Option A — Vite dev proxy (recommended for local development)
1. Start the read-only FastAPI backend from the repository root:

```bash
uvicorn tpw.api.app:app --host 127.0.0.1 --port 8000
```

2. In a second terminal, start the Vite dev server (proxies `/api/*` -> `http://127.0.0.1:8000` with no CORS setup needed):

```bash
cd web
cp .env.example .env
npm run dev
```

Open `http://localhost:5173`.

### Option B — Direct API base URL (testing CORS locally)
1. Start the backend with `TPW_CORS_ORIGINS` allowing the Vite origin:

```bash
TPW_CORS_ORIGINS="http://localhost:5173" uvicorn tpw.api.app:app --host 127.0.0.1 --port 8000
```

2. Set `VITE_API_BASE_URL=http://127.0.0.1:8000` in `web/.env`, then run `npm run dev`.

### Previewing the production build locally

```bash
cd web
npm run build
VITE_DEV_PROXY_TARGET=http://127.0.0.1:8000 npm run preview
```

Open `http://localhost:4173`.

---

## 3. Environment Variables

All client-side variables prefixed with `VITE_` are compiled into static browser bundles. **Never place secrets, tokens, or database credentials in `web/.env` or any `VITE_*` variable.**

| Variable | Scope | Default | Purpose |
|---|---|---|---|
| `VITE_API_BASE_URL` | Build / runtime client (`web/.env`) | `""` (same-origin `/api/...`) | Base URL of the read-only FastAPI backend (e.g., `https://api.example.com` in production, or empty locally to use the Vite `/api` proxy). Trailing slashes are stripped automatically. |
| `VITE_DEV_PROXY_TARGET` | Local Vite `dev` & `preview` server only | `http://127.0.0.1:8000` | Target backend URL for Vite's local `/api` proxy (`web/vite.config.ts`). Not embedded in browser code. |
| `PW_PREVIEW_PORT` | Playwright E2E runner only | `4174` | Local port used by `web/playwright.config.ts` when starting `vite preview`. |
| `F4_SCREENSHOT_DIR` | Playwright `responsive.spec.ts` only | `""` (disabled) | Optional directory outside the repo where `responsive.spec.ts` writes `360`/`390`/`1440 px` PNG screenshots and corridor ON/OFF captures. |

---

## 4. CORS Requirements (`ADR-018`, `Q-04`)

The backend CORS middleware (`backend/src/tpw/api/app.py`) is intentionally locked down:
- `TPW_CORS_ORIGINS` defaults to `""` (closed). Set it to the exact comma-separated frontend origin(s), with **no trailing slash** and **no wildcard `*`** (for example: `TPW_CORS_ORIGINS="https://tigris-plume-watch.pages.dev"`).
- Allowed method: strictly **`GET`** (`allow_credentials=False`, `allow_headers=[]`).
- Exposed response headers (`6`): `X-TPW-Scene-Id`, `X-TPW-Acquired-At`, `X-TPW-Preview-Source`, `X-TPW-Image-Width`, `X-TPW-Image-Height`, `X-TPW-Plume-Outline`.
- **Frontend guardrail:** `web/src/api/client.ts` sends strictly simple `GET` requests with **zero custom request headers** (`X-Requested-With`, `Authorization`, non-safelisted `Cache-Control`, etc. are forbidden) so browser requests never trigger rejected CORS preflight `OPTIONS` calls.

---

## 5. Testing, Type Checks, & Build Commands

Run all commands inside `web/`:

```bash
# Verify generated TypeScript API types match ../docs/openapi.json
npm run check:api-types

# Regenerate TypeScript API types only after an approved OpenAPI change
npm run gen:api-types

# Lint (0 warnings allowed) and strict TypeScript check
npm run lint
npm run typecheck

# Unit & contract tests (Vitest + Testing Library + jsdom, offline — 65 tests)
npm run test

# Production build (TypeScript check + Vite code-split bundle -> web/dist/)
npm run build

# Dependency vulnerability audit
npm audit --omit=optional
```

### End-to-End, Accessibility, Responsive, & Live Data Checks (Playwright)

1. Install Playwright browser binaries once (on Ubuntu/Debian, WebKit also requires system library `libavif16`):

```bash
cd web
npx playwright install chromium firefox webkit
# Optional on Linux hosts if WebKit reports missing libavif16:
# sudo apt-get install libavif16
```

2. Start the local backend against `data/tpw.db` with an isolated preview cache directory (from repo root):

```bash
TPW_PREVIEW_CACHE_DIR="$(mktemp -d)" uvicorn tpw.api.app:app --host 127.0.0.1 --port 8015
```

3. Build `web/dist/` and run the Playwright suite (`a11y.spec.ts`, `dataCheck.spec.ts`, `e2e.spec.ts`, `perfHealth.spec.ts`, `responsive.spec.ts`):

```bash
cd web
npm run build
PW_PREVIEW_PORT=4175 VITE_DEV_PROXY_TARGET=http://127.0.0.1:8015 npm run test:e2e:chromium
# Or Chromium + Firefox (42 tests):
PW_PREVIEW_PORT=4175 VITE_DEV_PROXY_TARGET=http://127.0.0.1:8015 npx playwright test --project=chromium --project=firefox
# Or WebKit (requires libavif16 on Linux):
PW_PREVIEW_PORT=4175 VITE_DEV_PROXY_TARGET=http://127.0.0.1:8015 npx playwright test --project=webkit
```

*(If running in a shell with an `HTTP_PROXY`/`HTTPS_PROXY` set, unset proxy variables for `127.0.0.1` and export `NO_PROXY="127.0.0.1,localhost"` before launching Playwright.)*

---

## 6. Deployment Notes (Not Deployed Yet)

Public deployment is intentionally deferred to Final Deployment after **Gate FG** owner approval and pre-deploy pricing/limit checks (`ADR-019`, `FRONTEND_PRD.md` §3). When deploying `web/` to a free static host (such as Cloudflare Pages, Netlify Free, or Render Static Site):

1. **Build settings:**
   - Root / working directory: `web`
   - Install command: `npm ci`
   - Build command: `npm run build`
   - Publish directory: `web/dist`
   - Build-time environment variable: `VITE_API_BASE_URL=https://<your-backend-domain>` (no trailing slash).
2. **SPA client-side routing rewrite (mandatory):**
   - Configure a single-page application fallback so non-file paths rewrite to `/index.html` with HTTP `200` (e.g., `/* /index.html 200` on Cloudflare Pages `_redirects` / Netlify, or a rewrite rule on Render Static Site).
   - This enables direct URL loading and browser refreshes on `/evidence`, `/evidence/:sceneId`, `/replay`, `/eta`, and `/about`, while unknown paths render the built-in Arabic `404` page (`NotFoundPage.tsx`).
3. **Backend CORS & cold-wake expectations:**
   - Set `TPW_CORS_ORIGINS="https://<your-frontend-domain>"` on the backend host (never `*`).
   - On Render Free, the backend sleeps after ~15 minutes of inactivity and takes ~30–60 seconds on cold wake (`ADR-018`); the frontend shows a calm Arabic slow-wake notice after 4 seconds without ever showing `NORMAL`.
   - Before adding a payment card or activating Render deployment, re-check Render's current free-tier pricing and outbound bandwidth overage limits per `ADR-019`.
4. **Caching & offline policy (`ADR-023`):**
   - Serve `index.html` with `Cache-Control: no-cache` and hashed `/assets/*` files (`js`, `css`, `.woff2`) with long-term immutable caching.
   - No Service Worker API caching is enabled by design (`ADR-023`), so a stale cached `NORMAL` response can never masquerade as live river status; the built-in `OfflineBanner` warns users whenever browser connectivity drops.
5. **Native 10 m preview image transfer note (`ADR-017`, `PERF-01`):**
   - Previews are served by the backend as native 10 m lossless PNGs (`~900 KB`, fetched strictly on demand for the currently viewed scene only). No third-party basemap tiles are requested.

---

## 7. Related Documentation
- [Root README](../README.md)
- [Backend README](../backend/README.md)
- [Frontend PRD](../docs/FRONTEND_PRD.md)
- [Frontend Tasks](../docs/FRONTEND_TASKS.md)
- [Frontend Audit Report](../reports/frontend_audit.md)
- [Frontend QA Report](../reports/frontend_qa.md)
- [Design System](../design/DESIGN.md)
- [OpenAPI Contract](../docs/openapi.json)
- [Architecture Decisions](../docs/decisions.md)
