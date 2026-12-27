# Frontend API Needs & Screen-to-Backend Audit

- **Status:** Documentation-only audit & proposals (pending owner approval; **do not** treat proposals below as adopted PRD changes).
- **Date:** 2026-12-27
- **Scope:** Maps all 22 chosen Stitch screens under `design/screens/` (11 desktop `1280px` + 11 mobile `390px`, locked `"River map"` direction in `DESIGN.md`) against `PRD.md` P6–P8, `src/tpw/db/models.py`, `src/tpw/config.py`, `src/tpw/process/features.py`, and approved T3.1 rules in `src/tpw/rules/` (`ADR-013`, `ADR-014`).
- **Boundaries respected:** No code, tests, models, thresholds, Arabic templates, or `PRD.md` modified; T3.2 not started; frontend implementation still waits for **Gate G3**.

---

## 1. Screen-by-Screen and State-by-State Data Mapping

Desktop (`1280px`) and mobile (`390px`) counterparts display identical data elements unless noted. Mobile screens add a top header bar with a collapsible menu button (`القائمة`, toggling `#mobile-menu`) and stack Home's status panel above the map.

### 1.1 Home / River Map (`الرئيسية`) — 8 Screens

Files verified (HTML + PNG):
- `CHECK_NOW`: `design/screens/river-map/RiverMap.{html,png}`, `design/screens/river-map-mobile/RiverMapMobile.{html,png}`
- `WATCH`: `design/screens/river-map-watch/RiverMapWatch.{html,png}`, `design/screens/river-map-watch-mobile/RiverMapWatchMobile.{html,png}`
- `STALE`: `design/screens/river-map-stale/RiverMapNoRecentImage.{html,png}`, `design/screens/river-map-stale-mobile/RiverMapNoRecentImageMobile.{html,png}`
- `NORMAL`: `design/screens/river-map-normal/RiverMapNormal.{html,png}`, `design/screens/river-map-normal-mobile/RiverMapNormalMobile.{html,png}`

| UI Element / Value Shown | Example / Placeholder in HTML | Type | Source | Notes / Discrepancies |
|---|---|---|---|---|
| App brand & 5 nav links | `مرصد بقعة دجلة`; `الرئيسية`, `الأدلة`, `إعادة نيسان 2026`, `زمن الوصول`, `عن المشروع` | `string` | Static UI text | Mobile wraps nav inside collapsible `#mobile-menu` (only collapsed state screenshot exists). |
| Operational state key & icon | `warning` (`CHECK_NOW`), `visibility` (`WATCH`), `cloud_off` (`STALE`), `check_circle` (`NORMAL`) | `enum` (`NORMAL` \| `WATCH` \| `CHECK_NOW` \| `STALE`) | PRD P7 `GET /api/v1/status`; PRD P8 `assessment.state`; computed by `assess_risk_state` -> `StateAssessment.state` | Exact 4-state match with PRD F7 (`RiskState`). |
| State title (Arabic) | `فحص ميداني فوري` / `حالة ترقّب` / `بيانات قديمة، حالة النهر غير مؤكدة` / `وضع اعتيادي` | `string` (`_ar`) | Computed by `render_arabic_advisory` -> `ArabicAdvisory.title_ar` (wording differs) | Screen uses concise titles without parentheticals; approved `advisory.py` `STATE_TITLES_AR` includes parentheticals (e.g. `فحص ميداني فوري (تغيّر بصري واسع في النهر)`). See `GAP-04`. |
| Field check / action text (Arabic) | `CHECK_NOW`: `افحص المياه ميدانياً فوراً قرب أقفاصك: اللون، الرائحة، العكارة السطحية، وسلوك الأسماك.` (and state variants) | `string` (`_ar`) | Computed by `render_arabic_advisory` -> `ArabicAdvisory.field_check_ar` (wording differs) | Screen copy is shorter than approved `FIELD_CHECK_AR` in `src/tpw/rules/advisory.py` (which adds aeration/authority guidance). See `GAP-04`. |
| `NORMAL` non-safety note | `هذا لا يعني أن الماء آمن.` (shown only on `RiverMapNormal` & `RiverMapNormalMobile`) | `string` (`_ar`) | `StateAssessment.is_safe_claim` (`bool`, always `False`) + static UI text | Not currently a standalone string in `advisory.py` `FIELD_CHECK_AR[NORMAL]` (only `STALE` and `ETA_EXPIRED_AR` include `"لا يعني أن النهر آمن"`). See `GAP-04`. |
| Dark plume width % | `CHECK_NOW`: `93%`; `WATCH`/`NORMAL`: `(قيمة نائبة)`; `STALE`: `بانتظار صورة صالحة جديدة` | `number \| null` (`0.0–1.0` formatted as `%`) | Computed by `assess_risk_state` -> `StateAssessment.plume_width_fraction` from `feature(version="f3_v1").values["plume_width_fraction"]`; via proposed `GET /api/v1/status` | Not directly stored in PRD P8 `assessment` table (`scene_id` join to `feature` needed). When `is_stale=True`, `StateAssessment.plume_width_fraction` is `None`. See `GAP-01`. |
| Hamrin peak 17d rain (mm) | `CHECK_NOW`: `204.3 ملم`; other states: `قيمة نائبة (ملم)` | `number \| null` (mm) | Computed by `evaluate_rain_flag` / `assess_risk_state` -> `StateAssessment.rain_peak_17d_in_prior_14d_mm` from `rain_day(date, mm, source)` | `None` when `rain_data_available=False` and `rain_flag_active=False` (never display `0.0`). Not stored directly in PRD P8 `assessment`. See `GAP-01`, `GAP-02`. |
| Last valid image datetime (Baghdad) | `2026-04-05 11:00 بتوقيت بغداد` / `YYYY-MM-DD HH:MM بتوقيت بغداد` | `string` (ISO-8601 UTC from API, formatted `Asia/Baghdad` `<bdi dir="ltr">`) \| `null` | PRD P8 `scene.acquired_at` (via `assessment.scene_id`) + `StateAssessment.latest_valid_acquired_at` & `image_age_days` + `ArabicAdvisory.last_valid_image_ar` | Must handle `null` when zero valid scenes exist (`NO_VALID_IMAGE_EVER`). |
| Historical / reference period tag | `بيانات تاريخية: نيسان 2026` / `بيانات تاريخية: فترة مرجعية (نموذج)` | `string` (`_ar`) + `enum` (`live` \| `historical`) | **NOT AVAILABLE** in PRD P7/P8 or current rules | Hardcoded in mockups; no `mode` or `reference_period_ar` field exists in PRD P7/P8. See `GAP-05` & Section 3. |
| Disclaimer footer | `هذا المؤشر لا يتنبأ بنفوق الأسماك ولا يغني عن الفحص المختبري للمياه.` | `string` (`_ar`) | Static text / `ArabicAdvisory.disclaimer_ar` (`DISCLAIMER_AR`) | Home omits `"ولا يقيس السمية أو الأكسجين"` which appears in `DISCLAIMER_AR` and `About.html`. |
| Satellite map canvas & zoom (`+`/`-`) | `منطقة الخريطة الفضائية (مساحة فارغة)` / `التقاء نهر ديالى بنهر دجلة`; zoom buttons disabled in prototype | Raster image / tiles + GeoJSON AOI | **NOT AVAILABLE** in PRD P7/P8 | No tile, RGB preview PNG, or polygon GeoJSON endpoint exists in PRD P7. Local cache stores single-band GeoTIFFs (and `blue` only for 200 label-pack scenes). See `GAP-06` & Section 3. |
| Map layer toggle (`صورة فضائية` \| `بيانات الأمطار`) | Two toggle buttons (`aria-pressed`) | `enum` (`satellite` \| `rain`) + spatial rain layer | **NOT AVAILABLE** (no spatial rainfall data exists in v1) | v1 collects rainfall only at a single point (`34.12N, 44.97E`, Hamrin, ~100 km from confluence). No spatial rainfall map layer exists. See `GAP-07` & Section 3. |

---

### 1.2 Evidence (`الأدلة`) — 8 Screens

Files verified (HTML + PNG):
- Populated: `design/screens/evidence/Evidence.{html,png}`, `design/screens/evidence-mobile/EvidenceMobile.{html,png}`
- Loading: `design/screens/evidence-loading/EvidenceLoading.{html,png}`, `design/screens/evidence-loading-mobile/EvidenceLoadingMobile.{html,png}`
- Empty: `design/screens/evidence-empty/EvidenceEmpty.{html,png}`, `design/screens/evidence-empty-mobile/EvidenceEmptyMobile.{html,png}`
- Error: `design/screens/evidence-error/EvidenceError.{html,png}`, `design/screens/evidence-error-mobile/EvidenceErrorMobile.{html,png}`

| UI Element / Value Shown | Example / Placeholder in HTML | Type | Source | Notes / Discrepancies |
|---|---|---|---|---|
| Page title & subtitle | `الأدلة` / `الأدلة المرصودة لالتقاء نهر ديالى بنهر دجلة` | `string` | Static UI text | — |
| Satellite image date | `تاريخ الصورة: 2026-04-05` | `string` (`YYYY-MM-DD`, `Asia/Baghdad`) | PRD P7 `GET /api/v1/observations/{id}` (or latest valid from `/status`); PRD P8 `scene.acquired_at` | No scene/date switcher exists on Evidence yet. See `GAP-10`. |
| Satellite image preview box | `مساحة الصورة الفضائية (نموذج فارغ)` / `التقاء نهر ديالى بنهر دجلة` | Raster image URL / PNG | **NOT AVAILABLE** in PRD P7/P8 | Same imagery gap as Home (`GAP-06`). `scene.assets_json` holds raw external STAC links, not a served preview API. |
| Dark plume width value, threshold & gauge bar | `93%` (`العتبة 50%`), red fill bar `93%` with `50%` tick, `warning` badge | `number \| null` (`plume_width_fraction`), `number` (`0.50`), `boolean` (`is_wide`) | `feature(version="f3_v1").values["plume_width_fraction"]`; `CHECK_NOW_MIN_PLUME_WIDTH = 0.50` (`StateAssessment.plume_width_threshold`, `is_wide`) | Threshold is in `config.py` / `StateAssessment`, not explicitly required by PRD P7 `/observations/{id}`. Only `CHECK_NOW` red gauge state is mocked (no `NORMAL`/`WATCH`/`STALE` Evidence variant). See `GAP-01`, `GAP-10`. |
| Hamrin peak 17d rainfall & threshold text | `204.3 ملم (العتبة 100 ملم)`; `أعلى مجموع لمدة 17 يوماً خلال الـ 14 يوماً السابقة بلغ 204.3 ملم، العتبة 100 ملم.` | `number \| null` (mm), `number` (`100.0`), `integer` (`17`, `14`) | Computed by `evaluate_rain_flag` -> `RainFlagStatus` (`peak_17d_in_prior_14d_mm`, `threshold_mm`, `rolling_window_days`, `lookback_days`) from `rain_day` | PRD P7 `GET /api/v1/rain?from&to` does not specify returning summary stats (`peak_17d`, rolling 17d series, `threshold_mm`, `data_available`). See `GAP-02`, `GAP-08`. |
| Rainfall chart area | `مساحة الرسم البياني للأمطار (نموذج فارغ)` | `array<{date, mm, source, rolling_17d_mm?}>` | Daily series: PRD P7 `GET /api/v1/rain?from&to` (`rain_day.date`, `rain_day.mm`, `rain_day.source`); rolling 17d curve: computed by `evaluate_rain_flag_series` | Daily values exist in `rain_day`; rolling 17d curve & `100 mm` reference line require either `/rain` enrichment (`GAP-08`) or frontend computation. |
| Rejected images list (`الصور المرفوضة`) | `2026-04-12`: `غيوم`; `2026-04-30`: `انعكاس شمس` | `array<{scene_id, acquired_at, reject_reason, reject_reason_ar}>` | PRD P7 `GET /api/v1/observations?from&to&limit` (`scene.acquired_at`, `scene.valid=false`, `scene.reject_reason`); Arabic reason: **NOT AVAILABLE** | DB stores English codes (`SKIP_CLOUD_SCL`, `SKIP_CLOUD_SHADOW_SCL`, `SKIP_GLINT`, `SKIP_GLINT_ASYMMETRIC`, `SKIP_LOW_WATER`, `ERR`); no deterministic `reject_reason_ar` mapping exists yet. See `GAP-09`. |
| Loading state (`EvidenceLoading`) | `جارٍ تحميل بيانات الصورة الفضائية وسجل الأمطار...` + skeleton blocks | Client UI state | Client-side pending HTTP request (no API field) | Static skeleton; no looping animation per `DESIGN.md`. |
| Empty state (`EvidenceEmpty`) | `لا تتوفر أدلة مسجلة حالياً` + link `العودة إلى الرئيسية` | Client UI state | Triggered by HTTP `200` with empty `/observations` and `/rain` arrays | — |
| Error state (`EvidenceError`) | `تعذّر تحميل بيانات الأدلة` + field-check reminder + button `إعادة المحاولة` | Client UI state + optional API error body | Triggered by HTTP `5xx` / timeout / network failure | Preserves safety by advising manual field inspection on failure. |

---

### 1.3 April 2026 Replay (`إعادة نيسان 2026`) — 2 Screens

Files verified (HTML + PNG):
- Desktop: `design/screens/april-replay/AprilReplay.{html,png}`
- Mobile: `design/screens/april-replay-mobile/AprilReplayMobile.{html,png}`

| UI Element / Value Shown | Example / Placeholder in HTML | Type | Source | Notes / Discrepancies |
|---|---|---|---|---|
| Header, historical badge & causality subtitle | `إعادة نيسان 2026`; `سجل تاريخي: نيسان 2026`; `يعتمد كل يوم في هذا العرض التاريخي على البيانات المتوفرة في ذلك اليوم فقط.` | `string` + `boolean` (`strictly_causal=true`) | Static text + PRD P7 `GET /api/v1/replay/april-2026` metadata | Confirms PRD F10 no-future-data guarantee. |
| Playback controls & selected date | `السابق`, `تشغيل` (`aria-pressed`), `التالي`; `اليوم المحدد: 2026-04-05` | Client state + `date` (`YYYY-MM-DD`) | Client-side index over 30-day array from `GET /api/v1/replay/april-2026` | No autoplay; keyboard accessible. |
| 30-day calendar cells (`1..30`) — state & icon | `check_now` (`warning`), `watch` (`visibility`), `normal` (`check_circle`), `no_data` (`help_outline`), rejected (`cloud_off` / `wb_sunny`) | `array[30]` of daily state objects (`date`, `state`, `is_new_valid_image`, `is_carried_state`, `same_day_reject_reason`, `same_day_reject_reason_ar`) | PRD P7 `GET /api/v1/replay/april-2026`; computed causally by `assess_risk_state` + `evaluate_rain_flag` + past-only `M1` | **3 verified design/data conflicts:** (1) No distinct `STALE` state in `STATE_META` (desktop merges `لا توجد بيانات / بيانات قديمة`; mobile legend lists only `لا بيانات`); (2) Apr 12 & Apr 30 have **both** carried `CHECK_NOW` AND a same-day rejected pass (`reports/g2_rules_evaluation.md` §3B), but mockup cells overwrite state with `no_data`/rejected icon; (3) Desktop carried border is dashed (colliding with `no_data`) while mobile uses solid outlined vs filled. See `GAP-03`. |
| Legend (`الحالات` / `المصدر`) | Desktop: 4 state items + 3 source items; Mobile: 5 state/reject items + `ممتلئ: صورة جديدة` / `مُحدّد: مُرحّلة` | Static UI text | Static UI text | Legend mismatch between desktop and mobile (and missing `STALE` on mobile). |
| Day record header & source badge | `سجل اليوم: 2026-04-05`; `صورة جديدة — بيانات تاريخية` / `حالة مُرحّلة — بيانات تاريخية` | `date` + `enum` (`new_valid_scene` \| `carried_no_overpass` \| `carried_with_rejected_scene` \| `stale`) | Computed in `GET /api/v1/replay/april-2026` from `image_age_days == 0` vs `1..6` vs `>=7` and same-day scene lookup | PRD P8 `assessment` table alone does not store same-day rejected scene or `image_age_days`. See `GAP-03`. |
| Day record state banner | `فحص ميداني فوري` (or `حالة ترقّب` / `وضع اعتيادي` / `لا توجد بيانات`) | `enum` + `string` (`_ar`) | `day.state` + `ArabicAdvisory.title_ar` (or short `state_label_ar`) | Same concise vs full title gap as Home (`GAP-04`). |
| Day record: Reason (`السبب`) | `صورة فضائية صالحة في هذا اليوم سجّلت حالة فحص ميداني فوري.` (sample in JS) | `string` (`_ar`) | Computed by `render_arabic_advisory` -> `ArabicAdvisory.reason_ar` | Real `reason_ar` also reports plume width %, Hamrin rain peak, same-day rejection, stale-during-watch, or rain-unavailable warnings. |
| Day record: Last valid image date (`تاريخ آخر صورة صالحة`) | `2026-04-05` (or `غير متوفر`) | `string` (ISO-8601 UTC -> `Asia/Baghdad`) \| `null` | `StateAssessment.latest_valid_acquired_at` + `image_age_days` | — |
| Day record: Field advisory (`التوصية الميدانية`) | `افحص المياه ميدانياً فوراً قرب أقفاصك...` | `string` (`_ar`) | Computed by `render_arabic_advisory` -> `ArabicAdvisory.field_check_ar` | Day record currently omits `disclaimer_ar` and `eta_summary_ar` (including expired-ETA notice on carried days like `2026-04-12`). See `GAP-04`, `GAP-11`. |

---

### 1.4 Travel Time / Latency (`زمن الوصول`) — 2 Screens

Files verified (HTML + PNG):
- Desktop: `design/screens/latency/Latency.{html,png}`
- Mobile: `design/screens/latency-mobile/LatencyMobile.{html,png}`

| UI Element / Value Shown | Example / Placeholder in HTML | Type | Source | Notes / Discrepancies |
|---|---|---|---|---|
| Page title & subtitle | `زمن الوصول` / `الساعات التقديرية لوصول التدفق من نقطة التقاء نهر ديالى بنهر دجلة` | `string` | Static UI text | — |
| Approximate / uncalibrated banner | `تقديرات تقريبية غير معايرة ميدانياً` + `توضح القيم أدناه نطاق الساعات التقديري فقط دون تواريخ وصول محددة، ولم تُعاير هذه الأرقام بقياسات ميدانية.` | `boolean` (`is_approximate`, `is_calibrated`), `string` (`disclaimer_ar`) | PRD P7 `GET /api/v1/eta`; computed by `build_eta_table()` -> `is_approximate=True`, `is_calibrated=False`, `disclaimer_ar` (`ETA_DISCLAIMER_AR`) | Screen explicitly says `"دون تواريخ وصول محددة"`, whereas `build_eta_table(reference_utc=..., as_of_date=...)` supports optional Baghdad arrival windows & expiry (`ETA_EXPIRED_AR`). See `GAP-11` & Open Decision #4. |
| 5 downstream station rows | `الصويرة` `17.5 - 29.2`, `العزيزية` `26.1 - 43.5`, `الزبيدية` `33.7 - 56.2`, `النعمانية` `46.9 - 78.1`, `الكوت` `60.7 - 101.1` (ساعة) | `array<{station_en, station_ar, min_hours, max_hours, is_approximate, is_calibrated}>` | PRD P7 `GET /api/v1/eta`; `DOWNSTREAM_ETA_TABLE` in `src/tpw/config.py` via `build_eta_table()` | Exact 100% numeric match with PRD P6 F9 and `src/tpw/config.py`. |

---

### 1.5 About (`عن المشروع`) — 2 Screens

Files verified (HTML + PNG):
- Desktop: `design/screens/about/About.{html,png}`
- Mobile: `design/screens/about-mobile/AboutMobile.{html,png}`

| UI Element / Value Shown | Example / Placeholder in HTML | Type | Source | Notes / Discrepancies |
|---|---|---|---|---|
| Page title, subtitle & how it works | `عن المشروع`; `يرصد هذا الموقع البقع الداكنة الظاهرة عند التقاء نهر ديالى بنهر دجلة اعتماداً على صور الأقمار الصناعية وبيانات الأمطار في حوض حمرين، لمساعدة المختصين بالمياه على توقيت الفحص الميداني.` | `string` | Static text | Addresses `المختصين بالمياه` (water specialists), contrasting with PRD P1 primary user (fish farmer) and Home/Replay farmer copy. See Open Decision #1. |
| Sources attribution (`المصادر`) | `Copernicus Sentinel-2`; `Open-Meteo (CC BY 4.0)` | `string` | Static text (PRD P5 D1–D3) | Matches Copernicus and Open-Meteo CC BY 4.0 attribution requirements. |
| Scope & evaluation caveats (`نطاق البيانات والتقييم`) | `يغطي السجل الحالي حدثاً واحداً موثقاً فقط (نيسان 2026).`; `أُعدّت تصنيفات التقييم بواسطة الذكاء الاصطناعي ولم يتم التحقق منها بشرياً.` | `string` | Static text (PRD P10, ADR-005); optionally verifiable from `label.source` in PRD P8 | Accurately discloses single-event limit and provisional AI labels (ADR-005). |
| Indicator limits (`حدود المؤشر`) | `لا يتنبأ بنفوق الأسماك.`; `لا يقيس السمّية أو مستوى الأكسجين في المياه.`; `لا يغني عن الفحص المختبري للمياه.` | `string` | Static text (PRD P2 #6, `DISCLAIMER_AR`) | Exact compliance with `AGENTS.md` §4 hard rules. |

---

## 2. How the API Should Express Operational, Edge, and Replay States

All API responses under `/api/v1` follow PRD P7 rules: read-only JSON, ISO-8601 UTC timestamps (`Z` / `+00:00`), Arabic text fields suffixed `_ar`, deterministic templates only (zero LLM generation), and `is_safe_claim: false` everywhere. The field shapes below map directly onto `src/tpw/rules/{rain_flag,state_machine,advisory,eta}.py`; any additions beyond minimal PRD P7/P8 are listed as owner-approval proposals in Section 4.

### 2.1 `NORMAL`
- **Endpoint:** `GET /api/v1/status` (and daily entry in `GET /api/v1/replay/april-2026`).
- **Key fields:** `state: "NORMAL"`, `is_safe_claim: false`, `is_stale: false`, `rain_flag_active: false`, `rain_data_available: true` (or `false` — see §2.6), `latest_valid_scene_id`, `latest_valid_acquired_at` (UTC), `image_age_days` (`0..6`), `plume_width_fraction` (`float`), `plume_width_threshold: 0.50`, `is_anomalous` (`bool`), `is_wide: false`, `rain_sum_17d_mm` (`float | null`), `rain_peak_17d_in_prior_14d_mm` (`float | null`), `reasons` (contains `"NORMAL_FRESH_IMAGE_NO_TRIGGER"`, plus optional `"ANOMALOUS_BELOW_WIDTH_THRESHOLD"` or `"LATEST_SCENE_REJECTED:*"`), `advisory` (`title_ar`, `reason_ar`, `last_valid_image_ar`, `field_check_ar`, `eta_summary_ar: null`, `disclaimer_ar`, `message_ar`).
- **Safety invariant:** Never emits a `"safe"` boolean or `"الماء آمن"` wording.

### 2.2 `WATCH` (Fresh Imagery)
- **Endpoint:** `GET /api/v1/status` (and replay).
- **Key fields:** `state: "WATCH"`, `is_safe_claim: false`, `is_stale: false`, `rain_flag_active: true`, `rain_data_available` (`true` or `false` under sticky-active rule), `rain_sum_17d_mm` (`float`), `rain_peak_17d_in_prior_14d_mm` (`>= 100.0`), `rain_threshold_mm: 100.0`, `latest_valid_scene_id`, `latest_valid_acquired_at` (UTC), `image_age_days` (`0..6`), `plume_width_fraction` (`float | null`), `reasons` (contains `"RAIN_FLAG_ACTIVE"`, optional `"ANOMALOUS_BELOW_WIDTH_THRESHOLD"`, `"RAIN_DATA_UNAVAILABLE"`, `"LATEST_SCENE_REJECTED:*"`), `advisory` (`eta_summary_ar: null`).

### 2.3 `CHECK_NOW`
- **Endpoint:** `GET /api/v1/status` (and replay).
- **Key fields:** `state: "CHECK_NOW"`, `is_safe_claim: false`, `is_stale: false`, `is_anomalous: true`, `is_wide: true`, `plume_width_fraction` (`>= 0.50`), `plume_width_threshold: 0.50`, `latest_valid_scene_id`, `latest_valid_acquired_at` (UTC), `image_age_days` (`0..6`), `rain_flag_active` (`bool` — ungated per ADR-013 Option A), `rain_data_available` (`bool`), `rain_peak_17d_in_prior_14d_mm` (`float | null`), `reasons` (contains `"CHECK_NOW_ANOMALOUS_AND_WIDE"`, plus `"RAIN_FLAG_ACTIVE"` if active), `advisory` (with `eta_summary_ar` populated), and optional structured `eta` block from `build_eta_table(reference_utc=latest_valid_acquired_at, as_of_date=as_of_date)`.

### 2.4 No Recent Image (`STALE`)
- **Endpoint:** `GET /api/v1/status` (and replay).
- **Key fields:** `state: "STALE"`, `is_safe_claim: false`, `is_stale: true`, `rain_flag_active: false`, `latest_valid_scene_id` (most recent valid scene ID if any ever existed, else `null`), `latest_valid_acquired_at` (UTC or `null`), `image_age_days` (`>= 7` or `null`), `plume_width_fraction: null`, `is_anomalous: false`, `is_wide: false`, `latest_attempted_scene_id` / `latest_attempted_reject_reason` / `latest_attempted_reject_reason_ar` (when a newer overpass was rejected), `reasons` (`"NO_VALID_IMAGE_7D"` or `"NO_VALID_IMAGE_EVER"`, plus `"LATEST_SCENE_REJECTED:*"` / `"RAIN_DATA_UNAVAILABLE"` if present), `advisory` explicitly warning that lack of an alert does not mean the river is safe.

### 2.5 Old Image with `WATCH` (`WATCH` + `STALE` Combined)
- **Rule behavior (`state_machine.py`):** Active rain flag (`WATCH`) takes precedence over `STALE` so cloudy storms never suppress rainfall warnings, while staleness remains explicitly surfaced.
- **API expression:** `state: "WATCH"`, `is_stale: true`, `rain_flag_active: true`, `image_age_days` (`>= 7` or `null`), `plume_width_fraction: null`, `reasons` includes **both** `"RAIN_FLAG_ACTIVE"` and `"IMAGE_STALE_DURING_WATCH"`, and `advisory.reason_ar` includes the approved extra stale-image warning (`"تنبيه إضافي: لا توجد صورة فضائية صالحة خلال آخر 7 أيام..."`). Frontend should read `state == "WATCH" && is_stale == true` to render an explicit stale-image sub-warning inside the `WATCH` banner.

### 2.6 Rain Unavailable (`rain_data_available = false`)
- **Rule behavior (`rain_flag.py`, ADR-013, ADR-014):** `data_available` is `false` whenever non-null finite (`math.isfinite`) coverage falls below `80%` in **either** the 30-day span (`< 24/30`) or trailing 17-day window (`< 14/17`), OR newest valid record is `> 2` calendar days old. Sticky-active rule: an already-triggered `peak_17d_in_prior_14d >= 100.0 mm` keeps `is_active = true`. Known limitation (ADR-014): missing/`NaN` rain days contribute `0.0 mm` to rolling sums.
- **API expression:**
  - `rain_data_available: false`
  - `rain_unavailable_reason`: `"NO_RAIN_DATA"` \| `"RAIN_DATA_OUTDATED"` \| `"RAIN_DATA_MOSTLY_MISSING"` \| `"RAIN_DATA_OUTDATED_AND_MISSING"`
  - `rain_latest_date` (`date | null`), `rain_age_days` (`int | null`), `rain_valid_days_in_span` (`int`), `rain_span_days` (`30`), `rain_valid_days_in_rolling_window` (`int`)
  - `reasons` includes `"RAIN_DATA_UNAVAILABLE"` and the specific `rain_unavailable_reason`.
  - When `rain_flag_active == false`: `rain_sum_17d_mm: null` and `rain_peak_17d_in_prior_14d_mm: null` (never `0.0`); `advisory.reason_ar` never claims rain is below threshold.
  - When `rain_flag_active == true`: `rain_flag_active` remains `true` and recorded `rain_peak_17d_in_prior_14d_mm` is preserved; `advisory.reason_ar` adds the approved incomplete/outdated rain caveat.

### 2.7 Expired Arrival-Time Window (`eta`)
- **Rule behavior (`eta.py`, ADR-013, ADR-014):** Date-level filtering (`end_baghdad.date() < as_of_date`; known limitation per ADR-014: not hour-level within `as_of_date`).
- **API expression (`GET /api/v1/eta`, plus `eta` block inside `CHECK_NOW` status/replay if approved):**
  - *Hours-only mode (no `reference_utc`):* `reference_utc: null`, `as_of_date: null`, `expired_count: 0`, `all_expired: false`, `is_approximate: true`, `is_calibrated: false`, `disclaimer_ar`, and all 5 stations (`station_en`, `station_ar`, `min_hours`, `max_hours`) without arrival timestamps.
  - *Partially expired (`0 < expired_count < 5`):* `stations` lists only non-expired stations with `estimated_arrival_start_baghdad` and `estimated_arrival_end_baghdad` (ISO-8601 `Asia/Baghdad`, or UTC + `display_timezone: "Asia/Baghdad"`), `expired_count > 0`, `all_expired: false`, plus Arabic note that expired stations were omitted and this does not mean safe.
  - *All expired (`all_expired: true`, `expired_count: 5`, `stations: []` — e.g., `2026-04-12` carrying `2026-04-07`):* `expired_notice_ar` / `eta_summary_ar` returns approved `ETA_EXPIRED_AR` (`"انتهت نطاقات زمن الوصول التقديرية... وهذا لا يعني أن النهر آمن..."`).

### 2.8 Loading, Error, and Empty States
- **Loading:** Client-side state while an HTTP request is in flight. Frontend must never pre-populate or default to `NORMAL`.
- **Error:** Non-2xx HTTP responses (`500`, `502`, `503`, `504`) return structured JSON (`{"error_code": "...", "detail": "...", "message_ar": "..."}`). Unknown scene IDs on `GET /api/v1/observations/{id}` return `404 Not Found`. `GET /api/v1/health` exposes DB reachability and last-run/data freshness without returning `NORMAL`. On any network/5xx error, frontend displays an explicit error banner advising manual field checks and a retry action.
- **Empty:**
  - `GET /api/v1/observations` or `GET /api/v1/rain` with zero matching rows returns `200 OK` with an empty list (`[]`) and `count: 0` (rendered by `EvidenceEmpty`).
  - `GET /api/v1/status` on an empty database (zero valid scenes) returns `200 OK` with `state: "STALE"`, `is_stale: true`, `latest_valid_scene_id: null`, `reasons: ["NO_VALID_IMAGE_EVER", ...]` — **never `NORMAL`** (`tasks.md` T5.1).

### 2.9 April 2026 Replay Days With No New Scene or a Carried State (`GET /api/v1/replay/april-2026`)
- **Strict causality (PRD F10):** Every calendar day `d` in `2026-04-01..2026-04-30` is evaluated using **only** scenes with `acquired_at.date() <= d` (past-only `M1` trained strictly on `date < scene_date`, enforced by `assess_risk_state`'s future-scene `ValueError` guard) and `rain_day.date <= d`. Days `2026-04-01..2026-04-03` carry forward pre-April valid scene `2026-03-28` (`age=4..6d`) plus causal March Hamrin rain (`WATCH`), with zero peek at `2026-04-04`.
- **Per-day fields to distinguish new vs carried vs rejected vs stale cleanly:**
  - `date` (`YYYY-MM-DD`)
  - `state` (`RiskState`: `CHECK_NOW` | `WATCH` | `NORMAL` | `STALE`)
  - `is_new_valid_image` (`bool`: `True` iff a valid scene was acquired on `date`, i.e., `image_age_days == 0`)
  - `is_carried_state` (`bool`: `True` iff `not is_stale` and `image_age_days > 0`)
  - `day_observation_kind`: `"new_valid_scene"` | `"carried_no_overpass"` | `"carried_with_rejected_scene"` | `"stale_no_overpass"` | `"stale_with_rejected_scene"`
  - `latest_valid_scene_id`, `latest_valid_acquired_at` (UTC), `image_age_days` (`int | null`)
  - `same_day_scene`: `null` (when no overpass on `date`) OR `{scene_id, acquired_at, valid, reject_reason, reject_reason_ar}` — essential so `2026-04-12` (`SKIP_CLOUD_SCL`, carrying `2026-04-07`, `age=5d`, `CHECK_NOW`) and `2026-04-30` (`SKIP_GLINT_ASYMMETRIC`, carrying `2026-04-24`, `age=6d`, `CHECK_NOW`) report **both** the active carried operational state **and** the same-day rejected overpass without hiding either fact.
  - `rain_flag_active`, `rain_data_available`, `rain_sum_17d_mm`, `rain_peak_17d_in_prior_14d_mm`, `plume_width_fraction`, `plume_width_threshold`
  - `reasons` (`list[str]`), `advisory` (`ArabicAdvisory` fields), and `eta` (evaluated causally with `as_of_date = d`, so `2026-04-12` properly reports `all_expired: true`).

---

## 3. Screen Elements With No Real Data Behind Them (Flagged)

No sources have been invented for any item below. Every item requires an owner product/design decision before frontend implementation.

| # | Screen(s) | UI Element | Why It Has No Real Data Behind It |
|---|---|---|---|
| 1 | All 8 Home screens (`river-map*`) | Map toggle button `بيانات الأمطار` (Rainfall map layer) | v1 only ingests daily rainfall at a **single point** (`34.12N, 44.97E`, Hamrin basin, ~100 km northeast of the confluence). There is **no** gridded rainfall raster, weather radar, or spatial rain layer over the Diyala–Tigris confluence map. |
| 2 | All 8 Home screens (`river-map*`) & `Evidence` (`desktop` + `mobile`) | Satellite map canvas (`منطقة الخريطة الفضائية`), zoom `+`/`-`, and Evidence satellite image box (`مساحة الصورة الفضائية`) | PRD P7 defines **no** map tile, PNG preview, or GeoJSON overlay endpoint. Local cache stores single-band GeoTIFFs inside gitignored `data/sentinel2_cache/`, and `blue` band is only cached for the 200 label-pack scenes (`f3_v1` uses `green, red, nir, swir16, scl`, not `blue`). External STAC `visual` URLs in `scene.assets_json` are not proxied or guaranteed CORS/availability-safe for a web UI. |
| 3 | All 8 Home screens (`river-map*`) | Period tag `بيانات تاريخية: نيسان 2026` / `بيانات تاريخية: فترة مرجعية (نموذج)` | Hardcoded demo label; neither PRD P7 `/status` nor PRD P8 `assessment` defines a live-vs-historical mode flag or reference-period label. |
| 4 | `AprilReplay` & `AprilReplayMobile` | 23 calendar days marked `لا بيانات / بانتظار الإعادة` (`no_data`) | Placeholder mockup state only (owner explicitly instructed Stitch not to invent unconfirmed days). Real strictly causal states for all 30 April 2026 days are computable from `M1` + `rain_day` + `assess_risk_state` (already tabulated in `reports/g2_rules_evaluation.md` §3B) once T3.2 builds `/api/v1/replay/april-2026`. |
| 5 | `RiverMapWatch`, `RiverMapNoRecentImage`, `RiverMapNormal` (`desktop` + `mobile`) | Metric placeholder labels `(قيمة نائبة)` and `YYYY-MM-DD HH:MM` | Intentional Stitch mockup placeholders to avoid inventing numbers; real values will come from `/api/v1/status` (with `null` handling when `is_stale=True` or `rain_data_available=False`). |

---

## 4. Gaps Table Between Screens and PRD P7/P8 (Proposals Requiring Owner Approval)

Every row below is a **proposal** requiring explicit owner approval before changing PRD scope or implementing T3.2 / post-G3 frontend work.

| Gap ID | Screen(s) Affected | Gap vs Current PRD P7 / P8 | Proposal (Needs Owner Approval) | Target Phase |
|---|---|---|---|---|
| `GAP-01` | Home (`الرئيسية`), Evidence (`الأدلة`) | PRD P8 `assessment` stores `(date, state, scene_id, model_run_id, reasons)` only — not `plume_width_fraction`, `plume_width_threshold`, `image_age_days`, `is_stale`, `is_safe_claim`, or rain peak values shown on Home/Evidence. | **Proposal:** Have `GET /api/v1/status` compose and return full `StateAssessment` + `ArabicAdvisory` + `RainFlagStatus` fields (joining `scene`, `feature(f3_v1)`, and `rain_day`) without altering PRD P8 tables. | T3.2 API |
| `GAP-02` | Home (`الرئيسية`), Evidence (`الأدلة`), Replay | PRD P7 `/status` and `/rain` do not explicitly require `rain_data_available`, `rain_unavailable_reason`, `rain_latest_date`, `rain_age_days`, or coverage counts (`ADR-013`/`ADR-014`). | **Proposal:** Expose the `RainFlagStatus` availability fields on `GET /api/v1/status`, `GET /api/v1/rain`, and each day of `GET /api/v1/replay/april-2026`. | T3.2 API |
| `GAP-03` | April 2026 Replay (`desktop` + `mobile`) | PRD P7 specifies `GET /api/v1/replay/april-2026` without detailing carried-state metadata or same-day rejected passes (`2026-04-12`, `2026-04-30`); Stitch screens also omit distinct `STALE` state and mismatch carried-state borders between desktop and mobile. | **Proposal:** Return per-day `is_new_valid_image`, `is_carried_state`, `day_observation_kind`, `latest_valid_acquired_at`, `image_age_days`, `same_day_scene` (with `reject_reason_ar`), `advisory`, and causal `eta` in `/replay/april-2026`; update replay UI before frontend build to separate `STALE` from `no_data`, align carried borders, and never let a rejected icon hide carried `CHECK_NOW`. | T3.2 API + Post-G3 Design |
| `GAP-04` | Home (`الرئيسية`), Replay (`إعادة نيسان 2026`), Evidence (`الأدلة`) | Stitch screens use shorter state titles (`فحص ميداني فوري`), shorter `field_check_ar`, shorter Home disclaimer, and an explicit `"هذا لا يعني أن الماء آمن."` line on `NORMAL`, whereas approved `advisory.py` (`ADR-014`) has fuller Telegram-oriented text. | **Proposal:** Keep approved `advisory.py` fields verbatim in the API (`title_ar`, `field_check_ar`, `reason_ar`, `last_valid_image_ar`, `disclaimer_ar`, `message_ar`) and ask owner whether to also expose concise `state_label_ar` / `non_safety_note_ar` fields or align UI copy to `advisory.py`. | T3.2 API / Owner Decision |
| `GAP-05` | Home (`الرئيسية`) | Home displays a dataset/period badge (`بيانات تاريخية: نيسان 2026`), which has no field in PRD P7 `/status` or PRD P8 `assessment`. | **Proposal:** Add `as_of_date`, `mode` (`"live"` \| `"historical"`), and `last_updated_at` (UTC) to `GET /api/v1/status` (and `GET /api/v1/health`) so the UI never hardcodes historical labels in live mode. | T3.2 API |
| `GAP-06` | Home (`الرئيسية`), Evidence (`الأدلة`) | Both screens contain a prominent satellite imagery/map placeholder, but PRD P7 has **no** image preview, tile, or river-polygon GeoJSON endpoint, and `blue` band is not cached for all scenes. | **Proposal:** Decide among: (a) add a lightweight read-only `GET /api/v1/observations/{id}/preview` (or pre-rendered RGB/false-color PNG + confluence GeoJSON endpoint) in a later/post-G3 phase; (b) expose safe Copernicus STAC thumbnail links from `scene.assets_json` if verified; or (c) replace the map canvas with a non-imagery confluence schematic. | Owner Decision (T3.2 or Post-G3) |
| `GAP-07` | Home (`الرئيسية`) | Home includes a `بيانات الأمطار` map-layer toggle, but v1 has **no** spatial rainfall map data (only single-point Hamrin daily rain). | **Proposal:** Remove the `بيانات الأمطار` map-layer toggle from Home (or repurpose it to switch the left panel to a Hamrin rainfall time-series chart / single-point basin context) instead of implying a non-existent spatial rainfall overlay. | Post-G3 Design / Owner Decision |
| `GAP-08` | Evidence (`الأدلة`) | PRD P7 `GET /api/v1/rain?from&to` implies raw `rain_day` rows, while Evidence needs `peak_17d_in_prior_14d_mm`, `threshold_mm` (`100.0`), rolling `17`-day sums for charting, and `data_available` status. | **Proposal:** Return both daily `days[]` (`date`, `mm`, `source`, optional causal `rolling_17d_mm`) and a `summary` block (`threshold_mm`, `rolling_window_days`, `lookback_days`, `peak_17d_in_prior_14d_mm`, `data_available`, `data_unavailable_reason`) from `GET /api/v1/rain`. | T3.2 API |
| `GAP-09` | Evidence (`الأدلة`), Replay | PRD P8 `scene.reject_reason` stores English codes (`SKIP_CLOUD_SCL`, `SKIP_GLINT_ASYMMETRIC`, etc.), whereas Evidence & Replay display Arabic reasons (`غيوم`, `انعكاس شمس`), and PRD P7 requires `_ar` fields. | **Proposal:** Add a deterministic `reject_reason_ar` mapping in the API layer for `/observations`, `/observations/{id}`, `/status`, and `/replay/april-2026`, plus an optional `valid` query filter on `GET /api/v1/observations`. | T3.2 API |
| `GAP-10` | Evidence (`الأدلة`), PRD P7 `/observations` & `/observations/{id}` | PRD P7 exposes `/observations?from&to&limit` and `/observations/{id}` (full F3 features + model info), but the Stitch UI only designs a single-scene Evidence page with no archive list, scene picker, or `/observations/{id}` detail screen. | **Proposal:** Implement `/observations` and `/observations/{id}` in T3.2 with full `f3_v1` features + `model_run_id` + `reject_reason_ar`; design an observation list/picker and `/observations/{id}` detail screen before frontend build. | T3.2 API + Post-G3 Design |
| `GAP-11` | Travel Time (`زمن الوصول`), Home, Replay | `Latency.html` shows hours only (`"دون تواريخ وصول محددة"`), while `src/tpw/rules/eta.py` (`ADR-013`/`ADR-014`) computes optional Baghdad arrival windows with date-level expiry (`expired_count`, `all_expired`, `ETA_EXPIRED_AR`). | **Proposal:** Have `GET /api/v1/eta` accept optional `reference_utc` and `as_of_date` query params (defaulting to hours-only static table when omitted, matching `Latency.html`), and return `expired_count`, `all_expired`, and `expired_notice_ar` when provided. | T3.2 API |
| `GAP-12` | Home, Replay, Travel Time | Only Evidence has designed Loading, Empty, and Error screens; Home, Replay, and Travel Time have none, and no screen covers `WATCH`+`STALE`, `RAIN_DATA_UNAVAILABLE`, offline PWA, or `404`. | **Proposal:** Standardize JSON error responses across `/api/v1` in T3.2 (`404`/`5xx` with `message_ar`) and design all missing UI states listed in `tasks.md` before building the frontend after Gate G3. | T3.2 API + Post-G3 Design |
| `GAP-13` | All 5 screens vs PRD P6 F11 | PRD P6 F11 includes a Telegram bot (`/start`, `/stop`, `/status`), but no web screen provides a subscription link, bot handle, or explanation. | **Proposal:** Decide whether to expose a non-secret public Telegram bot link (configured via env var, never token) on the website (`About` / `Home`) once T4.2 is live. | Post-G3 Design / Owner Decision |
| `GAP-14` | All screens vs PRD P7 `GET /api/v1/health` | PRD P7 includes `GET /api/v1/health` and PRD F12 includes a daily run log, but no screen shows last successful run time or degraded-pipeline notice. | **Proposal:** Expose service status, DB health, and last daily run / data freshness timestamps on `GET /api/v1/health` (and optionally `last_updated_at` on `/status`) for operator monitoring and UI freshness display. | T3.2 API |

---

## 5. Open Owner Decisions (Listed Without Deciding)

1. **Primary reader of the website (PRD P1 vs `DESIGN.md` & screens):**
   `PRD.md` P1 defines **fish-cage farmers downstream (Suwaira to Kut)** as the primary user and **local water/environment specialists** as the secondary user. However, `DESIGN.md` and `About.html` explicitly frame the website for **Iraqi water specialists (`المختصين بالمياه`)**, while `RiverMap*.html`, `AprilReplay*.html`, and owner-approved `src/tpw/rules/advisory.py` (`ADR-014`) use direct fish-farmer wording (`قرب أقفاصك`, `جهّز التهوية الاحتياطية`). Should the website target **farmers** primarily (matching PRD P1), **water specialists** primarily (matching `DESIGN.md`/`About.html`, with Telegram serving farmers), or explicitly pair both roles with consistent copy across all 5 pages?
2. **Satellite imagery source & Home `بيانات الأمطار` map toggle (`GAP-06`, `GAP-07`):**
   How should the satellite map/image placeholders on Home and Evidence be populated (backend-rendered PNG preview endpoint + GeoJSON polygons, verified external STAC thumbnails, or a non-imagery schematic)? And since v1 has only single-point Hamrin rainfall (no spatial rain layer), should the `بيانات الأمطار` map-layer toggle be removed, replaced with a rainfall chart panel, or deferred?
3. **Concise Stitch UI strings vs full approved `advisory.py` templates (`GAP-04`):**
   Should the website render the exact ADR-014 Arabic strings from `src/tpw/rules/advisory.py` verbatim, or should the API also return shorter UI-specific labels/actions (and an explicit `"هذا لا يعني أن الماء آمن."` line on `NORMAL`)?
4. **Travel Time (`زمن الوصول`) web display (`GAP-11`):**
   Should `زمن الوصول` remain strictly hours-only (`"دون تواريخ وصول محددة"`) forever, or also display active/expired estimated arrival windows (`build_eta_table`) when an active `CHECK_NOW` scene exists?
5. **April 2026 Replay visual encoding & edge cases (`GAP-03`):**
   How should April 2026 Replay render days that have **both** a carried operational `CHECK_NOW` state **and** a same-day rejected pass (`2026-04-12` clouds, `2026-04-30` sun glint) without hiding the carried alert? Should `STALE` be separated from `no_data` in the legend, should desktop align with mobile's filled-vs-outlined carried-state rule, and should the day record panel include `disclaimer_ar` and `eta_summary_ar` / expired-ETA notice?
6. **Evidence screen depth & `/observations/{id}` (`GAP-10`):**
   Should `الأدلة` remain a single-scene summary page, or include an observation history selector and `/observations/{id}` detail view showing full F3 specialist metrics (`dn_over_up`, `ndti_shift`, `delta_swir`, valid pixel counts, platform/orbit, `model_run_id`, anomaly score)?
7. **Live vs Historical mode on Home (`GAP-05`):**
   In production, should Home always reflect the live daily assessment (with April 2026 living solely under `إعادة نيسان 2026`), or also support a clearly labelled historical demo mode when live imagery is unavailable or during demos?
8. **Telegram alert entry point on the web UI (`GAP-13`):**
   Should the website link users to the Telegram bot (`PRD F11`) from Home, About, or a dedicated alerts section?
9. **Approval of T3.2 API proposals (`GAP-01`..`GAP-03`, `GAP-05`, `GAP-08`, `GAP-09`, `GAP-11`, `GAP-14`):**
   Which of the T3.2 API payload proposals in Section 4 are approved to lock into T3.2's OpenAPI contract before starting T3.2 implementation?
