# Frontend API Needs & Screen-to-Backend Audit

- **Status:** Updated to reflect owner decisions in `ADR-015`, `ADR-016`, and `ADR-017` (implemented in T3.2 `/api/v1` and exported to `docs/openapi.json`; unapproved items remain explicitly marked as proposals only).
- **Date:** 2026-12-27 (updated 2026-12-28 for `ADR-016` & `ADR-017`)
- **Scope:** Maps all 22 chosen Stitch screens under `design/screens/` (11 desktop `1280px` + 11 mobile `390px`, locked `"River map"` direction in `DESIGN.md`) against `PRD.md` P6–P8, `src/tpw/db/models.py`, `src/tpw/config.py`, `src/tpw/process/features.py`, and approved T3.1 rules in `src/tpw/rules/` (`ADR-013`, `ADR-014`, `ADR-015`, `ADR-016`, `ADR-017`).
- **Boundaries respected:** Model (`M1`), F3 features, `data/sentinel2_cache/`, thresholds, labels, Gate G1/G2 results, and approved `src/tpw/rules/advisory.py` Arabic templates are unchanged; frontend build waits for **Gate G3**; current website ships without alerts and no app is built now; Telegram is completely removed (`ADR-015`); no Firebase code, dependency, or database table is added now (`ADR-016`).

---

## 1. Screen-by-Screen and State-by-State Data Mapping

Desktop (`1280px`) and mobile (`390px`) counterparts display identical data elements unless noted. Mobile screens add a top header bar with a collapsible menu button (`القائمة`, toggling `#mobile-menu`) and stack Home's status panel above the map.

### 1.1 Home / River Map (`الرئيسية`) — 8 Screens

Files verified (HTML + PNG):
- `CHECK_NOW`: `design/screens/river-map/RiverMap.{html,png}`, `design/screens/river-map-mobile/RiverMapMobile.{html,png}`
- `WATCH`: `design/screens/river-map-watch/RiverMapWatch.{html,png}`, `design/screens/river-map-watch-mobile/RiverMapWatchMobile.{html,png}`
- `STALE`: `design/screens/river-map-stale/RiverMapNoRecentImage.{html,png}`, `design/screens/river-map-stale-mobile/RiverMapNoRecentImageMobile.{html,png}`
- `NORMAL`: `design/screens/river-map-normal/RiverMapNormal.{html,png}`, `design/screens/river-map-normal-mobile/RiverMapNormalMobile.{html,png}`

| UI Element / Value Shown | Example / Placeholder in HTML | Type | Source | Notes / `ADR-015` Alignment |
|---|---|---|---|---|
| App brand & 5 nav links | `مرصد بقعة دجلة`; `الرئيسية`, `الأدلة`, `إعادة نيسان 2026`, `زمن الوصول`, `عن المشروع` | `string` | Static UI text | Mobile wraps nav inside collapsible `#mobile-menu` (expanded drawer state built from `DESIGN.md` after Gate G3). |
| Operational state key & icon | `warning` (`CHECK_NOW`), `visibility` (`WATCH`), `cloud_off` (`STALE`), `check_circle` (`NORMAL`) | `enum` (`NORMAL` \| `WATCH` \| `CHECK_NOW` \| `STALE`) | PRD P7 `GET /api/v1/status`; PRD P8 `assessment.state`; `assess_risk_state` -> `StateAssessment.state` | Exact 4-state match with PRD F7 (`RiskState`). |
| Farmer advisory section heading & unchanged advisory text | Stitch shows shortened title + action without explicit heading | `string` (`_ar`) | `render_arabic_advisory` -> `ArabicAdvisory` (`title_ar`, `reason_ar`, `last_valid_image_ar`, `field_check_ar`, `disclaimer_ar`, `message_ar`) | **ADR-015 #2:** Website shows approved farmer advisory text **unchanged** under explicit heading **`الإرشاد الموجه للمربي`**. |
| `NORMAL` non-safety note | `هذا لا يعني أن الماء آمن.` (shown on `RiverMapNormal*`) | `string` (`_ar`) | `StateAssessment.is_safe_claim` (`false`) + UI string (or separate API field; `advisory.py` unchanged) | **ADR-015 #9:** Keep **`هذا لا يعني أن الماء آمن.`** visible on `NORMAL`. |
| Dark plume width % | `CHECK_NOW`: `93%`; `WATCH`/`NORMAL`: `(قيمة نائبة)`; `STALE`: `بانتظار صورة صالحة جديدة` | `number \| null` (`0.0–1.0` formatted as `%`) | `GET /api/v1/status` (`GAP-01` approved): `StateAssessment.plume_width_fraction` from `feature(f3_v1)` | `null` when `is_stale=true`. |
| Hamrin peak 17d rain (mm) | `CHECK_NOW`: `204.3 ملم`; other states: `قيمة نائبة (ملم)` | `number \| null` (mm) | `GET /api/v1/status` (`GAP-01`/`GAP-02` approved): `StateAssessment.rain_peak_17d_in_prior_14d_mm` & `RainFlagStatus` | `null` when `rain_data_available=false` and `rain_flag_active=false` (never `0.0`). |
| Last valid image datetime (Baghdad) | `2026-04-05 11:00 بتوقيت بغداد` / `YYYY-MM-DD HH:MM بتوقيت بغداد` | `string` (ISO-8601 UTC -> `Asia/Baghdad` `<bdi dir="ltr">`) \| `null` | `scene.acquired_at` -> `StateAssessment.latest_valid_acquired_at`, `image_age_days`, `ArabicAdvisory.last_valid_image_ar` | Must handle `null` (`NO_VALID_IMAGE_EVER`). |
| Period / mode tag | Stitch hardcodes `بيانات تاريخية: نيسان 2026` / `فترة مرجعية (نموذج)` | `date` (`as_of_date`), `enum` (`mode`), `datetime` (`last_updated_at`) | `GET /api/v1/status` (`GAP-05` approved) | **ADR-015 #8:** Home shows **current operational state only**; April 2026 stays in Replay (`إعادة نيسان 2026`). |
| Arrival windows during `CHECK_NOW` | Not present in Stitch `RiverMap*` mockup | `object \| null` (`eta` from `build_eta_table`) | `GET /api/v1/status` (`GAP-11` approved) | **ADR-015 #5:** Home shows arrival windows **only during `CHECK_NOW` and only if not expired** (note `ADR-014`: expiry check in `eta.py` is date-level). |
| Disclaimer footer | `هذا المؤشر لا يتنبأ بنفوق الأسماك ولا يغني عن الفحص المختبري للمياه.` | `string` (`_ar`) | `ArabicAdvisory.disclaimer_ar` (`DISCLAIMER_AR`, unchanged) | Use full approved `DISCLAIMER_AR` (includes toxicity/oxygen disclaimer). |
| Interactive satellite map & zoom (`+`/`-`) | Stitch shows empty placeholder + disabled zoom | Georeferenced native 10 m true-color preview PNG + bounds + river polygon GeoJSON | **ADR-015 #3, ADR-016, ADR-017 (approved):** `GET /api/v1/observations/{id}/preview` + `GET /api/v1/geometry/river` | Limited-zoom interactive native 10 m true-color map (`red`/`green`/`blue` downloaded on demand only for viewed scenes; rendered PNG cached separately from `data/sentinel2_cache/`). **Plume outline is NOT approved** (proposal only). See §2.10. |
| Map layer toggle (`صورة فضائية` \| `بيانات الأمطار`) | Present in Stitch `RiverMap*` HTML | **REMOVED** | **REMOVED (`ADR-015 #4`)** | **ADR-015 #4:** Remove rain map toggle completely; Hamrin rain chart lives on Evidence (`الأدلة`). |

---

### 1.2 Evidence (`الأدلة`) — 8 Screens

Files verified (HTML + PNG):
- Populated: `design/screens/evidence/Evidence.{html,png}`, `design/screens/evidence-mobile/EvidenceMobile.{html,png}`
- Loading: `design/screens/evidence-loading/EvidenceLoading.{html,png}`, `design/screens/evidence-loading-mobile/EvidenceLoadingMobile.{html,png}`
- Empty: `design/screens/evidence-empty/EvidenceEmpty.{html,png}`, `design/screens/evidence-empty-mobile/EvidenceEmptyMobile.{html,png}`
- Error: `design/screens/evidence-error/EvidenceError.{html,png}`, `design/screens/evidence-error-mobile/EvidenceErrorMobile.{html,png}`

| UI Element / Value Shown | Example / Placeholder in HTML | Type | Source | Notes / `ADR-015` Alignment |
|---|---|---|---|---|
| Page title & subtitle | `الأدلة` / `الأدلة المرصودة لالتقاء نهر ديالى بنهر دجلة` | `string` | Static UI text | — |
| Date list & scene detail selector | Not present in Stitch `Evidence*` (single fixed `2026-04-05` only) | `array<{scene_id, acquired_at, valid, reject_reason, reject_reason_ar, ...}>` | PRD P7 `GET /api/v1/observations?from&to&limit` & `GET /api/v1/observations/{id}` (`GAP-09`/`GAP-10` approved) | **ADR-015 #7:** Evidence shows **latest scene**, plus a **date list** to open any scene's full details (F3 features, `model_run_id`, `reject_reason_ar`). |
| Satellite image date & preview | `تاريخ الصورة: 2026-04-05` + empty box | `string` (`YYYY-MM-DD`, Baghdad) + georeferenced native 10 m true-color preview | `scene.acquired_at` + `GET /api/v1/observations/{id}/preview` + `/api/v1/geometry/river` (`ADR-015 #3`, `ADR-016`, `ADR-017`) | Native 10 m true-color RGB on demand & separate preview cache (§2.10). Plume outline is **NOT approved** (proposal only). |
| Dark plume width value, threshold & gauge bar | `93%` (`العتبة 50%`), gauge bar + badge | `number \| null`, `number` (`0.50`), `boolean` (`is_wide`) | `feature(f3_v1).values["plume_width_fraction"]`, `CHECK_NOW_MIN_PLUME_WIDTH` (`0.50`), `is_wide` | Non-`CHECK_NOW` gauge/badge states built from `DESIGN.md` after Gate G3 (`ADR-015 #10`). |
| Hamrin peak 17d rain, threshold & chart | `204.3 ملم (العتبة 100 ملم)` + empty chart box | `summary` + `days[]` (`date`, `mm`, `source`, causal `rolling_17d_mm`) | `GET /api/v1/rain?from&to` (`GAP-02`/`GAP-08` approved) | **ADR-015 #4:** Hamrin rainfall chart lives on Evidence (`الأدلة`), backed by daily records, 17d rolling summary, threshold `100 mm`, and `data_available`. |
| Rejected images list (`الصور المرفوضة`) | `2026-04-12`: `غيوم`; `2026-04-30`: `انعكاس شمس` | `array<{scene_id, acquired_at, reject_reason, reject_reason_ar}>` | `GET /api/v1/observations?valid=false` (`GAP-09` approved) | Deterministic Arabic mapping for `SKIP_CLOUD_SCL`, `SKIP_CLOUD_SHADOW_SCL`, `SKIP_GLINT`, `SKIP_GLINT_ASYMMETRIC`, `SKIP_LOW_WATER`, `ERR`. |
| Loading / Empty / Error states | `EvidenceLoading*`, `EvidenceEmpty*`, `EvidenceError*` | Client UI states + structured API error JSON (`GAP-12` approved) | Pending fetch / empty `200` arrays / `404` or `5xx` with `message_ar` | Error state reminds user to inspect water in the field manually. |

---

### 1.3 April 2026 Replay (`إعادة نيسان 2026`) — 2 Screens

Files verified (HTML + PNG):
- Desktop: `design/screens/april-replay/AprilReplay.{html,png}`
- Mobile: `design/screens/april-replay-mobile/AprilReplayMobile.{html,png}`

| UI Element / Value Shown | Example / Placeholder in HTML | Type | Source | Notes / `ADR-015` Alignment |
|---|---|---|---|---|
| Header, historical badge & causality subtitle | `إعادة نيسان 2026`; `سجل تاريخي: نيسان 2026`; `يعتمد كل يوم في هذا العرض التاريخي على البيانات المتوفرة في ذلك اليوم فقط.` | `string` + `boolean` (`strictly_causal=true`) | Static text + `GET /api/v1/replay/april-2026` | April 2026 historical replay lives here exclusively (`ADR-015 #8`). |
| Playback controls & selected date | `السابق`, `تشغيل` (`aria-pressed`), `التالي`; `اليوم المحدد: 2026-04-05` | Client state + `date` | Client-side index over 30-day response array | No autoplay; keyboard accessible. |
| 30-day calendar cells (`1..30`) | Stitch marks confirmed days + `no_data` placeholders | `array[30]` (`date`, `state`, `is_new_valid_image`, `is_carried_state`, `day_observation_kind`, `same_day_scene`) | `GET /api/v1/replay/april-2026` (`GAP-03` approved) | **ADR-015 #6:** Carried alert **stays visible**, with a **small rejected-image icon** when that day's pass was rejected (`2026-04-12`, `2026-04-30`). **`STALE` is distinct from no-data.** |
| Day record panel (`سجل اليوم`) | Date, source badge, state banner, `السبب`, `تاريخ آخر صورة صالحة`, `التوصية الميدانية` | Structured daily assessment + `ArabicAdvisory` | `GET /api/v1/replay/april-2026` (`GAP-03`/`GAP-04` approved) | **ADR-015 #2:** Display approved farmer advisory text unchanged under explicit heading **`الإرشاد الموجه للمربي`**. |

---

### 1.4 Travel Time / Latency (`زمن الوصول`) — 2 Screens

Files verified (HTML + PNG):
- Desktop: `design/screens/latency/Latency.{html,png}`
- Mobile: `design/screens/latency-mobile/LatencyMobile.{html,png}`

| UI Element / Value Shown | Example / Placeholder in HTML | Type | Source | Notes / `ADR-015` Alignment |
|---|---|---|---|---|
| Header & approximate/uncalibrated banner | `زمن الوصول`; `تقديرات تقريبية غير معايرة ميدانياً` (`دون تواريخ وصول محددة`) | `boolean` (`is_approximate`, `is_calibrated`), `string` (`disclaimer_ar`) | `GET /api/v1/eta` (hours-only default, `GAP-11` approved) | **ADR-015 #5:** Travel Time page shows **hours only** (no arrival dates). |
| 5 downstream station rows | `الصويرة` `17.5 - 29.2`, `العزيزية` `26.1 - 43.5`, `الزبيدية` `33.7 - 56.2`, `النعمانية` `46.9 - 78.1`, `الكوت` `60.7 - 101.1` (ساعة) | `array<{station_en, station_ar, min_hours, max_hours, is_approximate, is_calibrated}>` | `GET /api/v1/eta` (`DOWNSTREAM_ETA_TABLE` via `build_eta_table()`) | Exact match with PRD P6 F9 and `src/tpw/config.py`. |

---

### 1.5 About (`عن المشروع`) — 2 Screens

Files verified (HTML + PNG):
- Desktop: `design/screens/about/About.{html,png}`
- Mobile: `design/screens/about-mobile/AboutMobile.{html,png}`

| UI Element / Value Shown | Example / Placeholder in HTML | Type | Source | Notes / `ADR-015` Alignment |
|---|---|---|---|---|
| Header & how it works | `عن المشروع`; `...لمساعدة المختصين بالمياه على توقيت الفحص الميداني.` | `string` | Static text | **ADR-015 #1 & ADR-016:** Current website is for water/environment specialists and ships without alerts; no app is built now; a later farmer app uses Firebase push notifications only after a responsible person approves (web push & WhatsApp are future options only; no Firebase now). |
| Sources attribution (`المصادر`) | `Copernicus Sentinel-2`; `Open-Meteo (CC BY 4.0)` | `string` | Static text (PRD P5 D1–D3) | — |
| Scope & evaluation caveats (`نطاق البيانات والتقييم`) | Single documented event (`نيسان 2026`); AI-generated evaluation labels not human-verified (`ADR-005`) | `string` | Static text (PRD P10, ADR-005) | — |
| Indicator limits (`حدود المؤشر`) | Does not predict fish deaths, measure toxicity/oxygen, or replace water testing | `string` | Static text (PRD P2 #6, `DISCLAIMER_AR`) | — |

---

## 2. How the API Expresses Operational, Edge, and Replay States

All `/api/v1` endpoints are read-only, return JSON (except binary image bytes if preview image and bounds metadata are split or paired), use ISO-8601 UTC timestamps, suffix Arabic text fields with `_ar`, use deterministic templates only (zero LLM), and set `is_safe_claim: false` everywhere.

### 2.1 `NORMAL`
- `GET /api/v1/status` (and replay): `state: "NORMAL"`, `is_safe_claim: false`, `is_stale: false`, `rain_flag_active: false`, `rain_data_available` (`bool`), `latest_valid_scene_id`, `latest_valid_acquired_at` (UTC), `image_age_days` (`0..6`), `plume_width_fraction`, `plume_width_threshold: 0.50`, `is_anomalous`, `is_wide: false`, `rain_sum_17d_mm` (`float | null`), `rain_peak_17d_in_prior_14d_mm` (`float | null`), `reasons` (includes `"NORMAL_FRESH_IMAGE_NO_TRIGGER"`), `advisory` (unchanged `advisory.py` fields, `eta_summary_ar: null`), `eta: null`.
- Per `ADR-015 #9`, UI keeps `"هذا لا يعني أن الماء آمن."` visible on `NORMAL` (driven by `state == "NORMAL"` & `is_safe_claim == false` without altering `advisory.py`).

### 2.2 `WATCH` (Fresh Imagery)
- `state: "WATCH"`, `is_safe_claim: false`, `is_stale: false`, `rain_flag_active: true`, `rain_data_available` (`true` or `false` under sticky-active rule), `rain_sum_17d_mm`, `rain_peak_17d_in_prior_14d_mm` (`>= 100.0`), `rain_threshold_mm: 100.0`, optical fields (`latest_valid_scene_id`, `latest_valid_acquired_at`, `image_age_days`, `plume_width_fraction`), `reasons` (`"RAIN_FLAG_ACTIVE"`, optional `"ANOMALOUS_BELOW_WIDTH_THRESHOLD"`, `"RAIN_DATA_UNAVAILABLE"`, `"LATEST_SCENE_REJECTED:*"`), `advisory` (unchanged), `eta: null`.

### 2.3 `CHECK_NOW`
- `state: "CHECK_NOW"`, `is_safe_claim: false`, `is_stale: false`, `is_anomalous: true`, `is_wide: true`, `plume_width_fraction >= 0.50`, `plume_width_threshold: 0.50`, `latest_valid_scene_id`, `latest_valid_acquired_at` (UTC), `image_age_days` (`0..6`), `rain_flag_active` (ungated per `ADR-013` Option A), `rain_data_available`, `rain_peak_17d_in_prior_14d_mm` (`float | null`), `reasons` (`"CHECK_NOW_ANOMALOUS_AND_WIDE"`, plus `"RAIN_FLAG_ACTIVE"` if active), `advisory` (unchanged, including `eta_summary_ar`), and `eta` object from `build_eta_table(reference_utc=latest_valid_acquired_at, as_of_date=as_of_date)`.
- Per `ADR-015 #5`, Home renders arrival windows from `eta.stations` **only during `CHECK_NOW` and only for non-expired stations** (hiding expired windows; if `eta.all_expired` is `true`, no arrival-window list is shown on Home).

### 2.4 No Recent Image (`STALE`)
- `state: "STALE"`, `is_safe_claim: false`, `is_stale: true`, `rain_flag_active: false`, `latest_valid_scene_id` (most recent valid scene ID if any ever existed, else `null`), `latest_valid_acquired_at` (UTC or `null`), `image_age_days` (`>= 7` or `null`), `plume_width_fraction: null`, `is_anomalous: false`, `is_wide: false`, `latest_attempted_scene_id` / `latest_attempted_reject_reason` / `latest_attempted_reject_reason_ar`, `reasons` (`"NO_VALID_IMAGE_7D"` or `"NO_VALID_IMAGE_EVER"`, plus `"LATEST_SCENE_REJECTED:*"` / `"RAIN_DATA_UNAVAILABLE"` if applicable), `advisory` (unchanged), `eta: null`.

### 2.5 Old Image with `WATCH` (`WATCH` + `STALE` Combined)
- `state: "WATCH"`, `is_stale: true`, `rain_flag_active: true`, `image_age_days` (`>= 7` or `null`), `plume_width_fraction: null`, `reasons` includes **both** `"RAIN_FLAG_ACTIVE"` and `"IMAGE_STALE_DURING_WATCH"`, and unchanged `advisory.reason_ar` includes the approved stale-image warning. Frontend displays a secondary stale-image warning inside the `WATCH` view whenever `state == "WATCH" && is_stale == true`.

### 2.6 Rain Unavailable (`rain_data_available = false`)
- Follows `ADR-013`/`ADR-014` (`< 80%` valid finite days in either the 30-day span `< 24/30` or trailing 17-day window `< 14/17`, OR newest finite record `> 2` calendar days old; non-finite `NaN` treated as missing; sticky-active trigger preserved; known limitation: missing/`NaN` days contribute `0.0 mm` to rolling sums).
- Fields: `rain_data_available: false`, `rain_unavailable_reason` (`"NO_RAIN_DATA"` \| `"RAIN_DATA_OUTDATED"` \| `"RAIN_DATA_MOSTLY_MISSING"` \| `"RAIN_DATA_OUTDATED_AND_MISSING"`), `rain_latest_date`, `rain_age_days`, `rain_valid_days_in_span`, `rain_span_days: 30`, `rain_valid_days_in_rolling_window`, `"RAIN_DATA_UNAVAILABLE"` in `reasons`.
- When `rain_flag_active == false`: `rain_sum_17d_mm: null`, `rain_peak_17d_in_prior_14d_mm: null` (never `0.0`).
- When `rain_flag_active == true`: `rain_flag_active` stays `true` and recorded peak is preserved, with the approved incomplete/outdated rain caveat in `advisory.reason_ar`.

### 2.7 Expired Arrival-Time Window (`eta`)
- Computed by `build_eta_table(reference_utc, as_of_date)` in `src/tpw/rules/eta.py` (known limitation per `ADR-014`: expiry check is date-level `end_bgd.date() < as_of_date`, not hour-level within `as_of_date`).
- `GET /api/v1/eta` without `reference_utc`: returns hours-only static table (`all_expired: false`, `expired_count: 0`, 5 stations with `min_hours`/`max_hours` only) for the Travel Time page (`ADR-015 #5`).
- With `reference_utc` & `as_of_date` (and in `CHECK_NOW` `/status` & replay): omits expired stations, returns `expired_count`, `all_expired`, `stations` (non-expired only), and `ETA_EXPIRED_AR` via `advisory.eta_summary_ar` / `expired_notice_ar` when `all_expired: true`.

### 2.8 Loading, Error, and Empty States
- **Loading:** Client-side pending request state; UI shows neutral skeleton and never defaults to `NORMAL`.
- **Error:** Structured JSON error payloads (`{"error_code", "detail", "message_ar"}`) on `404` (unknown `/observations/{id}`) and `5xx`; `GET /api/v1/health` exposes DB health and last daily run / data freshness timestamps. Frontend shows an explicit error banner advising manual field checks and retry.
- **Empty:** `200 OK` with empty arrays on `/observations` or `/rain`; `GET /api/v1/status` on an empty database returns `state: "STALE"`, `is_stale: true`, `latest_valid_scene_id: null`, `reasons: ["NO_VALID_IMAGE_EVER", ...]` — never `NORMAL`.

### 2.9 April 2026 Replay (`GET /api/v1/replay/april-2026`, Strictly Causal)
- Evaluates all 30 calendar days (`2026-04-01..2026-04-30`) strictly causally using only scenes `acquired_at.date() <= day` (`M1` trained strictly on `date < scene_date`) and `rain_day.date <= day`.
- Per-day fields: `date`, `state` (`CHECK_NOW` \| `WATCH` \| `NORMAL` \| `STALE`), `is_new_valid_image` (`image_age_days == 0`), `is_carried_state` (`not is_stale and image_age_days > 0`), `day_observation_kind` (`"new_valid_scene"` \| `"carried_no_overpass"` \| `"carried_with_rejected_scene"` \| `"stale_no_overpass"` \| `"stale_with_rejected_scene"`), `latest_valid_scene_id`, `latest_valid_acquired_at`, `image_age_days`, `same_day_scene` (`null` or `{scene_id, acquired_at, valid, reject_reason, reject_reason_ar}`), rain & plume metrics, `reasons`, unchanged `advisory`, and causal `eta`.
- Per `ADR-015 #6`: On days like `2026-04-12` (`SKIP_CLOUD_SCL`, carrying `2026-04-07`, `age=5d`) and `2026-04-30` (`SKIP_GLINT_ASYMMETRIC`, carrying `2026-04-24`, `age=6d`), the carried `CHECK_NOW` state remains primary/visible while `same_day_scene` powers a small rejected-image icon; `STALE` is explicitly distinct from missing/no-data.

### 2.10 Geospatial Map & Scene Preview Endpoints (`ADR-015 #3`, `ADR-016`, `ADR-017`)
- `GET /api/v1/observations/{id}/preview`: Returns a georeferenced **native 10 m true-color (RGB: `red`, `green`, `blue`)** Sentinel-2 scene preview (`609x718` px lossless PNG by default with `X-TPW-Bounds-WGS84`, `X-TPW-Width-Px`, `X-TPW-Height-Px`, `X-TPW-Resolution-M: 10`, `X-TPW-Band-Composition: true_color_rgb`, `X-TPW-Cache-Status: HIT|MISS` headers, OR JSON georeferencing metadata via `?format=json` without triggering downloads, containing `bounds_wgs84`, `leaflet_bounds`, `crs: "EPSG:4326"`, `width_px: 609`, `height_px: 718`, `resolution_m: 10`, `min_zoom: 11`, `max_zoom: 15`, `cached`, `size_bytes`).
  - **On-demand native 10 m RGB download & strict cache isolation (`ADR-016`, `ADR-017`):** Downloads native 10 m `red`/`green`/`blue` COG windows (`scene.assets_json`) in memory **only when a scene's preview image is actually viewed**, warps to exact WGS84 `CONFLUENCE_BBOX = [44.475, 33.190, 44.540, 33.255]` (`zero_px = 0`), and caches **only the rendered PNG** atomically in a **separate preview cache directory** (`data/preview_cache/<scene_id>_10m_rgb.png`). It **never reads or writes `data/sentinel2_cache/`**, guaranteeing **zero changes** to `f3_v1` features, the model cache, `M1` predictions, or any evaluation/rules result. The `2` historical 2018 requester-pays `.jp2` `ERR` scenes (`S2B_38SMB_20180320_1_L2A`, `S2B_38SMB_20180509_1_L2A`) return structured `404 PREVIEW_UNAVAILABLE` (`message_ar`), and transient S3/STAC failures return structured `503 PREVIEW_FETCH_FAILED` (`message_ar`).
  - **Measured native 10 m storage needs (`ADR-017`):** Directly measured on `n=6` real Sentinel-2 scenes (`2026-04-05`, `2026-04-12`, `2026-04-17`, `2026-04-24`, `2025-07-01`, `2025-07-06`) via the production WGS84-aligned `609x718` fixed-stretch (`[200, 3200]`, `gamma=0.85`) lossless PNG renderer:
    - Production native 10 m lossless **PNG** (`n=6`): `min = 854.6 KiB`, `median = 889.8 KiB`, `mean = 891.9 KiB` (`0.913 MB`), `max = 946.3 KiB` (`1` scene `~0.91 MB`; all `9` April 2026 scenes `~8.2 MB`; `30` viewed scenes `~27.4 MB`; `100` viewed scenes `~91.3 MB`; all `999` downloadable scenes worst-case `~912.4 MB` / `~0.91 GB`).
    - Measured lossy comparison on the same `6` native 10 m (`609x718`) scenes (optional only if T3.3 free-tier disk/egress is tight): WebP q85 `mean = 155.4 KiB` (`~15.9 MB` / 100 scenes, `~159.0 MB` / 999 scenes); JPEG q85 `mean = 157.8 KiB` (`~16.1 MB` / 100 scenes, `~161.4 MB` / 999 scenes).
    - Reference disk sizes: `data/tpw.db = 4.80 MB`; `data/sentinel2_cache/ = 623.32 MB` (completely untouched).
  - **If hosting storage is non-persistent / ephemeral (verified at T3.3):** Container restarts, idle spin-downs, or redeploys wipe `data/preview_cache/`. The first view of a scene after restart re-fetches the native 10 m `red`/`green`/`blue` COG windows from Element 84 / AWS S3 and re-renders the PNG (~10 s live latency per uncached scene, repeated egress, or structured `503 PREVIEW_FETCH_FAILED` if upstream S3 is unreachable). All non-preview endpoints (`/health`, `/status`, `/observations`, `/rain`, `/replay/april-2026`, `/eta`, `/geometry/river`), `f3_v1` features, and `M1` results are unaffected (note: `data/tpw.db` itself requires durable/persistent storage at T3.3, while `data/preview_cache/` is rebuildable and can use a bounded cache cap or persistent volume/object storage chosen at T3.3).
- `GET /api/v1/geometry/river`: Returns GeoJSON `FeatureCollection` containing the static pre-2026 upstream/downstream Tigris river corridor polygons (`UPSTREAM_WATER_POLYGON_WGS84`, `DOWNSTREAM_WATER_POLYGON_WGS84` from `src/tpw/config.py`) and AOI bounds (`CONFLUENCE_BBOX`), with `plume_outline_included: false`.
- **Explicitly NOT approved (proposal only):** A per-scene plume outline GeoJSON overlay is **not** approved (`ADR-015 #3`) and must not be implemented in T3.2 or frontend without future owner approval.

---

## 3. Screen Elements With No Real Data Behind Them (Flagged & Dispositioned)

| # | Screen(s) | UI Element in Stitch Export | Status After `ADR-015` |
|---|---|---|---|
| 1 | All 8 Home screens (`river-map*`) | Map toggle button `بيانات الأمطار` (spatial rainfall layer) | **REMOVED (`ADR-015 #4`):** v1 has only single-point Hamrin rainfall (`34.12N, 44.97E`), no spatial rain layer. Toggle is removed from Home; Hamrin rainfall chart goes on Evidence. |
| 2 | Home (`river-map*`) & `Evidence*` | Empty satellite map / image placeholders & disabled zoom | **RESOLVED (`ADR-015 #3`, `ADR-016`, `ADR-017`):** Replaced by limited-zoom interactive native 10 m true-color map backed by `GET /api/v1/observations/{id}/preview` (on-demand native 10 m `red`/`green`/`blue` download for viewed scenes only, rendered PNG cached separately from `data/sentinel2_cache/`, see §2.10) + `GET /api/v1/geometry/river`. |
| 3 | All 8 Home screens (`river-map*`) | Hardcoded `بيانات تاريخية: نيسان 2026` / `فترة مرجعية (نموذج)` | **RESOLVED (`ADR-015 #8`):** Home shows current live operational state only; April 2026 stays in Replay. |
| 4 | `AprilReplay*` | 23 `لا بيانات / بانتظار الإعادة` placeholder days | **RESOLVED (`ADR-015 #6`/`#11`):** Populated causally by `GET /api/v1/replay/april-2026` in T3.2; `STALE` is distinct from no-data. |
| 5 | *(Not in Stitch; future proposal only)* | Plume outline polygon overlay on satellite map | **NOT APPROVED (`ADR-015 #3`):** Listed strictly as a future proposal only; do not invent or render a plume outline in v1. |

---

## 4. Gaps Table Between Screens and PRD P7/P8 (Status After `ADR-015`)

| Gap ID | Screen(s) Affected | Original Gap vs PRD P7 / P8 | Disposition (`ADR-015`) | Target Phase |
|---|---|---|---|---|
| `GAP-01` | Home, Evidence | PRD P8 `assessment` stores only core keys, not full `StateAssessment`/rain/plume fields. | **APPROVED (`ADR-015 #11`):** `GET /api/v1/status` returns composed `StateAssessment` + `RainFlagStatus` + `ArabicAdvisory` fields without changing PRD P8 tables. | T3.2 API |
| `GAP-02` | Home, Evidence, Replay | PRD P7 lacked explicit `rain_data_available` / `rain_unavailable_reason` / coverage fields (`ADR-013`/`ADR-014`). | **APPROVED (`ADR-015 #11`):** Expose `RainFlagStatus` availability fields on `/status`, `/rain`, and `/replay/april-2026`. | T3.2 API |
| `GAP-03` | April 2026 Replay | PRD P7 lacked carried-state & same-day rejection metadata; Stitch omitted `STALE` and hid carried `CHECK_NOW` behind rejected icons. | **APPROVED (`ADR-015 #6`, `#11`):** Return per-day carried/new-image/same-day-rejected metadata + distinct `STALE`; frontend keeps carried alerts visible alongside a small rejected-image icon. | T3.2 API + Post-G3 Frontend |
| `GAP-04` | Home, Replay, Evidence | Stitch screens shortened `advisory.py` text and omitted `"الإرشاد الموجه للمربي"` heading; `RiverMapNormal` adds `"هذا لا يعني أن الماء آمن."`. | **RESOLVED (`ADR-015 #2`, `#9`):** Return approved `advisory.py` text **unchanged** and display under **`الإرشاد الموجه للمربي`**; keep **`هذا لا يعني أن الماء آمن.`** on `NORMAL`. | T3.2 API + Post-G3 Frontend |
| `GAP-05` | Home | No `mode` / `as_of_date` / `last_updated_at` field in PRD P7 `/status`. | **APPROVED (`ADR-015 #8`, `#11`):** Add `as_of_date`, `mode`, and `last_updated_at` to `/status`; Home shows current state only. | T3.2 API |
| `GAP-06` | Home, Evidence | No satellite preview or river geometry endpoint in PRD P7. | **APPROVED (`ADR-015 #3`, `ADR-016`, `ADR-017`):** Add `GET /api/v1/observations/{id}/preview` (georeferenced native 10 m true-color RGB preview with bounds; on-demand `red`/`green`/`blue` for viewed scenes only; separate preview cache without touching `f3_v1`/`data/sentinel2_cache/`) and `GET /api/v1/geometry/river` (river area GeoJSON). **Plume outline NOT approved** (proposal only). | T3.2 API + Post-G3 Frontend |
| `GAP-07` | Home | `بيانات الأمطار` map toggle had no spatial rainfall data. | **RESOLVED (`ADR-015 #4`):** Remove rain map toggle from Home; add Hamrin rain chart on Evidence. | Post-G3 Frontend |
| `GAP-08` | Evidence | PRD P7 `/rain?from&to` implied raw daily rows only. | **APPROVED (`ADR-015 #4`, `#11`):** Return daily `days[]` (with causal `rolling_17d_mm`) + `summary` (`threshold_mm`, `peak_17d_in_prior_14d_mm`, `data_available`, etc.) for Evidence's Hamrin rain chart. | T3.2 API |
| `GAP-09` | Evidence, Replay | `scene.reject_reason` stores English codes only. | **APPROVED (`ADR-015 #11`):** Add deterministic `reject_reason_ar` mapping across `/observations`, `/observations/{id}`, `/status`, and `/replay/april-2026`, plus optional `valid` query filter on `/observations`. | T3.2 API |
| `GAP-10` | Evidence vs `/observations` & `/observations/{id}` | Stitch designed only one fixed observation (`2026-04-05`), no archive list or scene detail screen. | **APPROVED (`ADR-015 #7`, `#11`):** Evidence shows latest scene plus a date list to open any scene's full details from `/observations` and `/observations/{id}` (full F3 features + `model_run_id` + `reject_reason_ar`). | T3.2 API + Post-G3 Frontend |
| `GAP-11` | Travel Time, Home, Replay | `Latency.html` is hours-only while `eta.py` supports dated arrival windows & expiry. | **APPROVED (`ADR-015 #5`, `#11`):** Travel Time page stays hours-only (`/eta` default); Home shows non-expired arrival windows only during `CHECK_NOW`; `/eta` supports optional `reference_utc` & `as_of_date` expiry filtering. | T3.2 API + Post-G3 Frontend |
| `GAP-12` | Home, Replay, Travel Time | Missing loading/error/empty/offline/404 UI states & standardized JSON errors. | **APPROVED (`ADR-015 #10`, `#11`):** Standardize structured JSON errors (`404`/`5xx` with `message_ar`) in T3.2; build all missing UI states (`tasks.md` `FE-01`–`FE-13`, minus removed `FE-09`) from `DESIGN.md` during post-G3 frontend work. | T3.2 API + Post-G3 Frontend |
| `GAP-14` | All screens vs `/health` & F12 | No last-run / freshness exposure on `/health`. | **APPROVED (`ADR-015 #11`):** Expose DB health and last daily run / data freshness timestamps on `GET /api/v1/health` (and `last_updated_at` on `/status`). | T3.2 API |

*(Former `GAP-13` for Telegram was **removed completely** per `ADR-015 #12`.)*

---

## 5. Remaining Proposals & Implementation Notes (Not Decided / For Future Approval)

1. **Plume outline overlay on the map (Proposal Only — NOT Approved, `ADR-015 #3`):**
   Rendering a per-scene darkened-plume outline GeoJSON on top of the 10 m satellite preview is **not approved** and remains a future proposal only; do not implement without explicit owner sign-off.
2. **Native 10 m true-color RGB preview strategy & separate preview cache (`RESOLVED` in `ADR-016` & `ADR-017`):**
   Owner decided native 10 m true-color RGB (`red`, `green`, `blue`, `609x718` px) previews downloaded on demand only for viewed scenes and cached in the separate preview cache (`data/preview_cache/`), with zero touch to `f3_v1` features, `data/sentinel2_cache/`, or model/evaluation results. Measured native 10 m storage (`891.9 KiB` / `0.913 MB` mean per PNG; `~8.2 MB` / 9 April 2026 scenes; `~91.3 MB` / 100 scenes) and ephemeral hosting behavior are documented in §2.10 and `ADR-017`, to be paired with persistence selection at T3.3.
3. **Future farmer alerts & notification channels (`RESOLVED` in `ADR-016` — Out of v1 Scope):**
   Current website ships without alerts; no app is built now. A later farmer app will send Firebase push notifications **only after a responsible person approves**. Web push and WhatsApp are future options only. **Do not add any Firebase code, dependency, or database table now.**
4. **F12 operator failure-notice channel without Telegram (T4.1 Note):**
   With Telegram removed (`ADR-015 #12`), F12 retains the daily scheduled run, run log, and operator failure notice. Before T4.1, confirm the preferred free non-Telegram failure-notice channel (e.g., GitHub Actions failure notification / automated GitHub Issue / `/api/v1/health` degraded status).
5. **Delivery of `"هذا لا يعني أن الماء آمن."` on `NORMAL` (`ADR-015 #9` vs frozen `advisory.py`):**
   Because `src/tpw/rules/advisory.py` templates are approved and unchanged (`ADR-014`) and do not include that standalone phrase in `FIELD_CHECK_AR[NORMAL]`, the website can render `"هذا لا يعني أن الماء آمن."` directly in the UI whenever `state == "NORMAL"` (`is_safe_claim == false`), or T3.2 can return it as a separate `non_safety_note_ar` response field without touching `advisory.py`.
