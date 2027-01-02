# Tigris Plume Watch: Frontend PRD

## 0. Sources of truth (in this order)
1. Owner decisions in `docs/decisions.md` and this file. Newer decision wins; report conflicts.
2. The real backend: API code (`backend/src/tpw/api/`) and its OpenAPI schema (`docs/openapi.json`). Never invent endpoints, fields or values.
3. `design/DESIGN.md` and the screens in `design/` (Stitch export) for visual design.
4. `docs/frontend_api_needs.md` and the FE-01..FE-13 tasks in `docs/tasks.md`.

Stitch screens are a visual reference, not a data source. Any text, number or chart in them that the API does not support is removed.

## 1. Product
A public Arabic website that lets **specialists** review possible pollution plumes downstream of the Diyala–Tigris confluence, using Sentinel-2 scenes and rainfall data. It supports judgement; it does not predict fish deaths or certify water safety.

## 2. Goals
- The current state is understood within 5 seconds.
- Every state is backed by evidence the specialist can open: scene, date, image quality, rainfall.
- Missing, old or rejected data is shown honestly.
- The site is demo-ready: April 2026 replay works end to end.

## 3. Out of scope
Alerts or notifications, Telegram, mobile app, accounts, admin panel, plume outline on the map, rain map layer, changing models, thresholds, gate criteria, labels or approved templates, and production deployment.

## 4. Screens
| Screen | Must show |
|---|---|
| Home ("River map" design) | Large map, narrow status column, current state only, scene date and age, data freshness, approved advisory text |
| Evidence | Latest scene, list of previous dates, image quality/rejection reason, rain chart |
| April 2026 replay | Step through dates; alert state is kept on rejected scenes, with a small rejected-image icon; clearly marked as past data |
| Arrival time | Travel-time range in hours only, Al-Suwaira to Kut |
| About | Method, data sources, limitations |
| 404 | Short explanation and link to Home |

## 5. States
| State | Color | Rule |
|---|---|---|
| Check now | #B5261E | Arrival windows appear on Home only here, and only while not expired |
| Watch | #8F5B08 | |
| Normal | #385B6E | Always keeps the "water is not necessarily safe" line |
| No recent image | #63696E | Shows the date of the last usable scene, if any |

Also required: loading, API error with retry, API slow to wake (free hosting sleeps), rain data unavailable, any state combined with an old image, empty observation list, replay first/last/rejected/missing day, map image failed to load.

## 6. Content rules
- Arabic, RTL. Western digits. Dates display in the correct order inside RTL text.
- Farmer advisory text is shown **unchanged**, as returned by the backend, under a heading that says it is addressed to the farmer.
- State is shown by icon and text, never color alone.
- Never write "false alarm" for a non-event period. Never write that water is safe.
- No claim that the plume is heading to cages. No invented data.
- About page states: labels were produced by AI and are not ground truth; only one documented event (April 2026); the April 2026 view is a replay.
- Every metric shown must come from the repo reports, with its dataset and period.

## 7. Visual design
Follow `design/DESIGN.md`. Core tokens: Brand #0B4F5C, Background #FFFFFF, Tint #EAF2F4, Text #141B20, plus the state colors above. Define all as CSS variables. Home uses the split map layout; other screens use a calm reading-page layout. Do not add headlines, cards, gradients or animation the design does not have.

## 8. Map
Interactive map on the backend's native 10 m true-color previews of real scenes, with zoom, pan, reset, and keyboard access. Show the scene date on the map. Fetch a preview only when it is viewed. No third-party tile provider without owner approval. If the API lacks image bounds or anything else needed, report it.

## 9. Technical
- Use the stack already recorded in the repo. If none: React + Vite + TypeScript, React Router, Leaflet, plain CSS with variables. Record it as an ADR.
- One typed API client; types generated from or checked against OpenAPI.
- API base URL from `VITE_API_BASE_URL`. No secrets in frontend code.
- Code in `web/` (monorepo layout per `ADR-023`, replacing `frontend/`).

## 10. Quality bar
- WCAG 2.2 AA; zero serious or critical axe violations.
- Works at 360, 390, 768, 1024 and 1440 px with no horizontal scroll.
- Lighthouse on the production build: accessibility ≥ 95, best practices ≥ 95, performance ≥ 85 (report map-image cost separately).
- Latest Chrome, Firefox and Safari/WebKit.
- No console errors. Existing backend tests stay green.

## 11. Definition of done
All screens and states built and tested, `reports/frontend_qa.md` complete with evidence, and the owner approved gate FG.
