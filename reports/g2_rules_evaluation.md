# T3.1 Rules & Gate G2 Evaluation Report (F6-F9)

> **PROVENANCE DISCLAIMER (ADR-005):** Precision, recall, and `wide`/`invalid` counts below use **provisional 5-round AI consensus labels** (`source=ai_consensus_5round`, not human ground truth; `57/220` disputed).

> **SINGLE-EVENT LIMITATION (PRD P10):** Only **one documented Wasit mass fish-kill event (April 2026)** exists. Alert periods outside April 2026 are **not proven false** (for example, Winter-Spring 2019 scenes are consistent with heavy rain and regional/weekly reports, though not verified per scene).

- **Generated (UTC):** `2026-12-27T13:20:46.124352+00:00`
- **Adopted anomaly model (Gate G1, ADR-011):** `M1` (directional `IsolationForest` on `darkening_pos`, `seasonal_darkening_pos`, `ndti_shift_pos`, `rz_train >= 1.5` guard).
- **Locked `CHECK_NOW` plume-width threshold (2018-2025 only):** `CHECK_NOW_MIN_PLUME_WIDTH = 0.50` (zero 2026 tuning).
- **Provisional rain flag (PRD F6):** `17`-day rolling Hamrin sum `>= 100.0 mm` at any point in the prior `14` days.
- **Stale image threshold (PRD F7):** `7` days (`image_age_days >= 7` or no valid image -> `STALE`, never shown as safe).
- **Rain data availability rule (ADR-013):** requires `>=80%` non-null days in BOTH the full 30-day span (`>=24/30`) and trailing 17-day window (`>=14/17`) AND newest non-null record within `<=2` days; an already-triggered rain flag stays active regardless.
- **Gate G2 & F8 status:** **APPROVED BY OWNER** — Gate G2 Option A (ungated image alerts, rain = `WATCH`; ADR-013) + PRD F8 Arabic templates & `>=80% / <=2d` rain-availability rule (ADR-014).

## 1. Plume-Width Threshold Risk & Strictly `2018-2025` Selection (Zero 2026 Tuning)
**Risk noted before coding state rules:** Requiring cross-river plume width (`F4`) for `CHECK_NOW` (PRD F7) can downgrade genuine moderate-contrast or partially-mixed wide plumes whose pixel darkening sits near or above T2.4's `0.75` pixel cutoff (already observed on `2018-2025` with low-contrast `2019-04-04` at `pw=0.0417`) and could drop April 2026 alerts if set too high. The threshold was therefore locked **strictly on `2018-2025` `M1` LOYO alerts (`K=30`, zero 2026 data)** before evaluating any 2026 scene:

| `min_plume_width` | Alerts (`18-25`) | Periods (`18-25`) | `wide` (`18-25`) | `narrow` | `uncertain` | Mode A P/R | Mode B P/R | Dropped `18-25` `wide` |
|---:|---:|---:|---|---:|---:|---|---|---|
| `0.00` | 30 | 10 | 11/13 | 13 | 5 | 0.458 / 0.846 | 0.379 / 0.846 | none |
| `0.25` | 25 | 8 | 10/13 | 12 | 3 | 0.455 / 0.769 | 0.400 / 0.769 | 2019-04-04 |
| `0.30` | 24 | 7 | 10/13 | 12 | 2 | 0.455 / 0.769 | 0.417 / 0.769 | 2019-04-04 |
| `0.35` | 22 | 7 | 10/13 | 11 | 1 | 0.476 / 0.769 | 0.455 / 0.769 | 2019-04-04 |
| `0.40` | 21 | 8 | 10/13 | 10 | 1 | 0.500 / 0.769 | 0.476 / 0.769 | 2019-04-04 |
| `0.45` | 20 | 8 | 10/13 | 9 | 1 | 0.526 / 0.769 | 0.500 / 0.769 | 2019-04-04 |
| **`0.50`** | 18 | 7 | 10/13 | 7 | 1 | 0.588 / 0.769 | 0.556 / 0.769 | 2019-04-04 |
| `0.55` | 17 | 7 | 10/13 | 6 | 1 | 0.625 / 0.769 | 0.588 / 0.769 | 2019-04-04 |
| `0.60` | 15 | 7 | 10/13 | 5 | 0 | 0.667 / 0.769 | 0.667 / 0.769 | 2019-04-04 |
| `0.65` | 12 | 7 | 9/13 | 3 | 0 | 0.750 / 0.692 | 0.750 / 0.692 | 2019-02-21, 2019-04-04 |
| `0.70` | 9 | 5 | 7/13 | 2 | 0 | 0.778 / 0.538 | 0.778 / 0.538 | 2018-08-02, 2019-02-21, 2019-02-23, 2019-04-04 |

- **Why `0.50` was selected on `2018-2025`:** (1) Geometrically matches PRD P5 (`wide` = dark across most of the river, `>= 50%` of downstream width rather than one bank); (2) reduces `2018-2025` alerts from `30` to `18` and alert periods from `10` to `7` (`narrow` `13 -> 7`, `uncertain` `5 -> 1`), hitting the `7`-period floor with no further period drop at `0.55`, `0.60`, or `0.65`; (3) retains `10/13` `2018-2025` `wide` scenes (all 10 non-outlier wide scenes, with a `0.146` margin below `2019-02-21` at `0.6458`, dropping only `2019-04-04`). It was **not** tuned on `2026`.

## 2. Gate G2 Comparison: Should Rain Gate Image Alerts? (Both Results Shown)
Comparing **Option A (Ungated image alerts + independent `WATCH` for rain)** vs **Option B (Rain-gated image alerts: `CHECK_NOW` requires `B1 == True`)** for adopted `M1` (with `pw >= 0.50` and reference `pw >= 0.00`) plus `M3` (`tasks.md` T3.1):

### 2A. Full Archive (`2018-2026`, `N=1,001`, LOYO Primary Split)
| Configuration | Gate G2 Mode | Alerts | Non-Apr26 Ep | Ep/Yr | Apr 5 (LOYO/PO) | Apr 2026 Valid `CHECK_NOW` | `wide` | Mode A P/R | Mode B P/R | Invalid |
|---|---|---:|---:|---:|---|---:|---|---|---|---:|
| **M1 + width >= 0.50 (Option A)** | Ungated (rain = WATCH) | 23 | 7 | 0.78 | `True` / `True` | 5 | 15/19 | 0.682 / 0.789 | 0.652 / 0.789 | 0/21 |
| **M1 + width >= 0.50 + B1 (Option B)** | Rain-gated (`AND B1`) | 3 | 0 | 0.00 | `True` / `True` | 3 | 3/19 | 1.000 / 0.158 | 1.000 / 0.158 | 0/21 |
| **M1 no width gate (Ref)** | Ungated (`pw >= 0.00`) | 33 | 10 | 1.11 | `True` / `True` | 5 | 16/19 | 0.571 / 0.842 | 0.500 / 0.842 | 0/21 |
| **M1 no width gate + B1 (Ref)** | Rain-gated (`pw >= 0.00`) | 3 | 0 | 0.00 | `True` / `True` | 3 | 3/19 | 1.000 / 0.158 | 1.000 / 0.158 | 0/21 |
| **M3 ungated (tasks.md Ref)** | Ungated (`M3`) | 36 | 11 | 1.22 | `True` / `True` | 6 | 16/19 | 0.552 / 0.842 | 0.485 / 0.842 | 0/21 |
| **M3 + B1 rain-gated (tasks.md Ref)** | Rain-gated (`M3 AND B1`) | 4 | 0 | 0.00 | `True` / `True` | 4 | 3/19 | 0.750 / 0.158 | 0.750 / 0.158 | 0/21 |

### 2B. Strict Split View: `2018-2025` LOYO (Zero 2026 in Train) vs `2026` Fold (`N=123`)
| Configuration | Strictly `18-25` LOYO (Alerts/Ep) | `18-25` `wide` | `18-25` Mode A P/R | `2026` Fold (Alerts/Non-Apr Ep) | `2026` `wide` | `2026` Mode A P/R |
|---|---|---|---|---|---|---|
| **M1 + width >= 0.50 (Option A)** | 18 / 7 | 10/13 | 0.588 / 0.769 | 5 / 0 | 5/6 | 1.000 / 0.833 |
| **M1 + width >= 0.50 + B1 (Option B)** | 0 / 0 | 0/13 | 0.000 / 0.000 | 3 / 0 | 3/6 | 1.000 / 0.500 |
| **M1 no width gate (Ref)** | 30 / 10 | 11/13 | 0.458 / 0.846 | 5 / 0 | 5/6 | 1.000 / 0.833 |
| **M1 no width gate + B1 (Ref)** | 0 / 0 | 0/13 | 0.000 / 0.000 | 3 / 0 | 3/6 | 1.000 / 0.500 |
| **M3 ungated (tasks.md Ref)** | 34 / 11 | 11/13 | 0.458 / 0.846 | 6 / 0 | 5/6 | 0.833 / 0.833 |
| **M3 + B1 rain-gated (tasks.md Ref)** | 0 / 0 | 0/13 | 0.000 / 0.000 | 4 / 0 | 3/6 | 0.750 / 0.500 |

- **Gate G2 measured comparison (computed directly from tables above):**
  - **Option A — Ungated image alerts (`M1` + `pw >= 0.50`, rain = `WATCH`):** `23` alerts, `7` alert periods outside April 2026 (`0.78/yr`), `2026-04-05` = `True`/`True`, `5` valid April 2026 `CHECK_NOW` scenes (`2026-04-04, 2026-04-05, 2026-04-07, 2026-04-22, 2026-04-24`), `15/19` `wide` detected (Mode A P/R `0.682/0.789`, Mode B `0.652/0.789`), `0/21` invalid.
  - **Option B — Rain-gated image alerts (`M1` + `pw >= 0.50` AND `B1`):** `3` alerts, `0` alert periods outside April 2026 (`0.00/yr`), `2026-04-05` = `True`/`True`, `3` valid April 2026 `CHECK_NOW` scenes (`2026-04-04, 2026-04-05, 2026-04-07`), `3/19` `wide` detected (Mode A P/R `1.000/0.158`). Rain gating drops April 2026 scenes: `2026-04-22, 2026-04-24` (after `B1` ended on `2026-04-20`) and suppresses all 2019 wet-season plumes (`61.0-89.7 mm < 100 mm`) plus any dry-season non-rain discharge.
  - **`M3` reference (`tasks.md` T3.1):** Ungated `M3` yields `36` alerts, `11` non-April-2026 periods, `16/19` `wide`; rain-gated `M3 AND B1` yields `4` alerts, `0` non-April-2026 periods, `3/19` `wide` (same recall collapse as Option B).
  - **Plume-width risk outcome on April 2026 (`pw >= 0.50` vs `pw >= 0.00`):** April 2026 valid `M1` scenes dropped by `pw >= 0.50`: `none (0 dropped)` (full-archive `M1` non-April-2026 periods: `10` without width gate vs `7` with `pw >= 0.50`). Note that `2026-04-22` (`0.5729`) and `2026-04-24` (`0.5778`) sit within `0.073-0.078` above `0.50`, confirming the owner's warning that a stricter cutoff (e.g., `0.60`) would have dropped both.

## 3. State for Every April 2026 Scene (Causal Past-Only `M1` + Causal F6 Rain)
Every April 2026 scene is evaluated causally (`M1` trained on `date < scene_date`; Hamrin rain on `date <= scene_date`; `pw >= 0.50` locked on `2018-2025` only):

| Date | Scene ID | AI Class | Valid/Reject | M1 (PO) | Width | Rain (`17d_14d`) | Scene Optical Action | Daily State Opt A (Ungated `>=0.50`) | Daily State Opt B (Rain-Gated) | No Width (`>=0.00`) |
|---|---|---|---|---|---:|---|---|---|---|---|
| `2026-04-04` | `S2A_38SMB_20260404_0_L2A` | `wide` | `VALID` | `True` | `1.0000` | `True (204.3 mm)` | `NEW CHECK_NOW` | **`CHECK_NOW`** | **`CHECK_NOW`** | `CHECK_NOW` |
| `2026-04-05` | `S2C_38SMB_20260405_0_L2A` | `wide` | `VALID` | `True` | `0.9333` | `True (204.3 mm)` | `NEW CHECK_NOW` | **`CHECK_NOW`** | **`CHECK_NOW`** | `CHECK_NOW` |
| `2026-04-07` | `S2B_38SMB_20260407_1_L2A` | `wide` | `VALID` | `True` | `0.7889` | `True (204.3 mm)` | `NEW CHECK_NOW` | **`CHECK_NOW`** | **`CHECK_NOW`** | `CHECK_NOW` |
| `2026-04-12` | `S2C_38SMB_20260412_0_L2A` | `narrow` | `SKIP_CLOUD_SCL` | `SKIP` | `nan` | `True (204.3 mm)` | `SKIPPED (carries 2026-04-07 (5d))` | **`CHECK_NOW`** | **`CHECK_NOW`** | `CHECK_NOW` |
| `2026-04-14` | `S2A_38SMB_20260414_0_L2A` | `narrow` | `VALID` | `False` | `0.4626` | `True (190.3 mm)` | `NO OPTICAL ALERT` | **`WATCH`** | **`WATCH`** | `WATCH` |
| `2026-04-17` | `S2B_38SMB_20260417_0_L2A` | `unlabeled` | `VALID` | `False` | `0.3137` | `True (187.6 mm)` | `NO OPTICAL ALERT` | **`WATCH`** | **`WATCH`** | `WATCH` |
| `2026-04-22` | `S2C_38SMB_20260422_0_L2A` | `wide` | `VALID` | `True` | `0.5729` | `False (88.4 mm)` | `NEW CHECK_NOW` | **`CHECK_NOW`** | **`NORMAL`** | `CHECK_NOW` |
| `2026-04-24` | `S2A_38SMB_20260424_0_L2A` | `wide` | `VALID` | `True` | `0.5778` | `False (65.7 mm)` | `NEW CHECK_NOW` | **`CHECK_NOW`** | **`NORMAL`** | `CHECK_NOW` |
| `2026-04-30` | `S2B_38SMB_20260430_0_L2A` | `wide` | `SKIP_GLINT_ASYMMETRIC` | `SKIP` | `nan` | `False (49.0 mm)` | `SKIPPED (carries 2026-04-24 (6d))` | **`CHECK_NOW`** | **`NORMAL`** | `CHECK_NOW` |

*Invalid April 2026 scenes (`2026-04-12` `SKIP_CLOUD_SCL`, `2026-04-30` `SKIP_GLINT_ASYMMETRIC`):* Neither scene produces a new optical alert. In the daily operational state machine (carrying forward the latest valid scene while `image_age_days < 7`), `2026-04-12` carries forward `2026-04-07` (`age=5d`) with `LATEST_SCENE_REJECTED:SKIP_CLOUD_SCL`, and `2026-04-30` carries forward `2026-04-24` (`age=6d`) with `LATEST_SCENE_REJECTED:SKIP_GLINT_ASYMMETRIC` (turning `STALE` on `2026-05-01` at `age=7d` if no valid scene arrives).

### 3B. April 2026 Day-by-Day Operational States (`2026-04-01..2026-04-30`)
| Date | Last Valid Scene (Age) | Rain Flag | Opt A (Ungated) | Opt B (Rain-Gated) |
|---|---|---|---|---|
| `2026-04-01` | `2026-03-28 (4d)` | `True (204.3 mm)` | `WATCH` | `WATCH` |
| `2026-04-02` | `2026-03-28 (5d)` | `True (204.3 mm)` | `WATCH` | `WATCH` |
| `2026-04-03` | `2026-03-28 (6d)` | `True (204.3 mm)` | `WATCH` | `WATCH` |
| `2026-04-04` | `2026-04-04 (0d)` | `True (204.3 mm)` | `CHECK_NOW` | `CHECK_NOW` |
| `2026-04-05` | `2026-04-05 (0d)` | `True (204.3 mm)` | `CHECK_NOW` | `CHECK_NOW` |
| `2026-04-06` | `2026-04-05 (1d)` | `True (204.3 mm)` | `CHECK_NOW` | `CHECK_NOW` |
| `2026-04-07` | `2026-04-07 (0d)` | `True (204.3 mm)` | `CHECK_NOW` | `CHECK_NOW` |
| `2026-04-08` | `2026-04-07 (1d)` | `True (204.3 mm)` | `CHECK_NOW` | `CHECK_NOW` |
| `2026-04-09` | `2026-04-07 (2d)` | `True (204.3 mm)` | `CHECK_NOW` | `CHECK_NOW` |
| `2026-04-10` | `2026-04-07 (3d)` | `True (204.3 mm)` | `CHECK_NOW` | `CHECK_NOW` |
| `2026-04-11` | `2026-04-07 (4d)` | `True (204.3 mm)` | `CHECK_NOW` | `CHECK_NOW` |
| `2026-04-12` | `2026-04-07 (5d)` | `True (204.3 mm)` | `CHECK_NOW` | `CHECK_NOW` |
| `2026-04-13` | `2026-04-07 (6d)` | `True (204.3 mm)` | `CHECK_NOW` | `CHECK_NOW` |
| `2026-04-14` | `2026-04-14 (0d)` | `True (190.3 mm)` | `WATCH` | `WATCH` |
| `2026-04-15` | `2026-04-14 (1d)` | `True (187.6 mm)` | `WATCH` | `WATCH` |
| `2026-04-16` | `2026-04-14 (2d)` | `True (187.6 mm)` | `WATCH` | `WATCH` |
| `2026-04-17` | `2026-04-17 (0d)` | `True (187.6 mm)` | `WATCH` | `WATCH` |
| `2026-04-18` | `2026-04-17 (1d)` | `True (161.4 mm)` | `WATCH` | `WATCH` |
| `2026-04-19` | `2026-04-17 (2d)` | `True (132.1 mm)` | `WATCH` | `WATCH` |
| `2026-04-20` | `2026-04-17 (3d)` | `True (126.7 mm)` | `WATCH` | `WATCH` |
| `2026-04-21` | `2026-04-17 (4d)` | `False (88.5 mm)` | `NORMAL` | `NORMAL` |
| `2026-04-22` | `2026-04-22 (0d)` | `False (88.4 mm)` | `CHECK_NOW` | `NORMAL` |
| `2026-04-23` | `2026-04-22 (1d)` | `False (80.3 mm)` | `CHECK_NOW` | `NORMAL` |
| `2026-04-24` | `2026-04-24 (0d)` | `False (65.7 mm)` | `CHECK_NOW` | `NORMAL` |
| `2026-04-25` | `2026-04-24 (1d)` | `False (43.4 mm)` | `CHECK_NOW` | `NORMAL` |
| `2026-04-26` | `2026-04-24 (2d)` | `False (43.4 mm)` | `CHECK_NOW` | `NORMAL` |
| `2026-04-27` | `2026-04-24 (3d)` | `False (49.0 mm)` | `CHECK_NOW` | `NORMAL` |
| `2026-04-28` | `2026-04-24 (4d)` | `False (49.0 mm)` | `CHECK_NOW` | `NORMAL` |
| `2026-04-29` | `2026-04-24 (5d)` | `False (49.0 mm)` | `CHECK_NOW` | `NORMAL` |
| `2026-04-30` | `2026-04-24 (6d)` | `False (49.0 mm)` | `CHECK_NOW` | `NORMAL` |

## 4. Historical Verification of F6 Rain Flag (`2018-2026`, `3,282` Days)
Config: `rolling_days=17`, `lookback_days=14`, `threshold_mm=100.0` (provisional, configurable).

| Episode Start | Episode End | Active Days | Peak 17d Sum (mm) | Period Type |
|---|---|---:|---:|---|
| `2018-02-18` | `2018-03-18` | 29 | 154.3 | Outside April 2026 |
| `2018-12-07` | `2018-12-23` | 17 | 115.6 | Outside April 2026 |
| `2024-02-16` | `2024-03-15` | 29 | 114.6 | Outside April 2026 |
| `2025-12-12` | `2026-01-06` | 26 | 111.4 | Outside April 2026 |
| `2026-03-22` | `2026-04-20` | 30 | 204.3 | April 2026 event window |

## 5. Arabic Advisory Template Previews (PRD F8 & F9 — Approved by Owner, ADR-014)
Deterministic Python templates only (zero LLM generation). Every state includes state, reason, last valid image date (`Asia/Baghdad`), suggested field check, and disclaimer (never predicts fish deaths, never measures toxicity/oxygen, never replaces lab tests; `STALE` never shown as safe; F9 ETA always marked approximate and uncalibrated).

### 5A. `CHECK_NOW` Same-Day (Example: `2026-04-05` — all 5 ETA windows active)
```text
الحالة: فحص ميداني فوري (تغيّر بصري واسع في النهر)

السبب: رصدت الصورة الفضائية اسوداداً وعكارة غير معتادة أسفل مصب ديالى بعرض يقارب 93% من عرض النهر. كما تترافق الحالة مع أمطار مرتفعة في حوض حمرين (ذروة تراكم 17 يوماً بلغت 204.3 ملم).

تاريخ آخر صورة فضائية صالحة: 2026-04-05 11:00 بتوقيت بغداد (اليوم).

الفحص الميداني المقترح: افحص المياه ميدانياً فوراً قرب أقفاصك (اللون، الرائحة، العكارة السطحية، وسلوك الأسماك)، جهّز التهوية أو إجراءات الحماية المعتادة، وتواصل مع الجهات المحلية المختصة لفحص المياه.

نطاقات زمن الوصول التقريبية (تقديرية وغير معايرة):
أوقات الوصول التالية تقديرية وغير معايرة ميدانياً من مصب ديالى في دجلة، وتختلف فعلياً حسب تصريف النهر ومنسوب المياه.
• الصويرة: من 17.5 إلى 29.2 ساعة (تقديرياً بين 2026-04-06 04:30 و 2026-04-06 16:12 بتوقيت بغداد)
• العزيزية: من 26.1 إلى 43.5 ساعة (تقديرياً بين 2026-04-06 13:06 و 2026-04-07 06:30 بتوقيت بغداد)
• الزبيدية: من 33.7 إلى 56.2 ساعة (تقديرياً بين 2026-04-06 20:42 و 2026-04-07 19:12 بتوقيت بغداد)
• النعمانية: من 46.9 إلى 78.1 ساعة (تقديرياً بين 2026-04-07 09:54 و 2026-04-08 17:06 بتوقيت بغداد)
• الكوت: من 60.7 إلى 101.1 ساعة (تقديرياً بين 2026-04-07 23:42 و 2026-04-09 16:06 بتوقيت بغداد)

تنبيه مهم: هذا المؤشر يعتمد على صور الأقمار الاصطناعية وبيانات الأمطار فقط؛ لا يتنبأ بنفوق الأسماك، ولا يقيس السمية أو الأكسجين، ولا يغني عن الفحص المختبري للمياه.
```

### 5B. `CHECK_NOW` Partial ETA Expiry (`2026-04-07` carrying `2026-04-05`)
```text
الحالة: فحص ميداني فوري (تغيّر بصري واسع في النهر)

السبب: رصدت الصورة الفضائية اسوداداً وعكارة غير معتادة أسفل مصب ديالى بعرض يقارب 93% من عرض النهر. كما تترافق الحالة مع أمطار مرتفعة في حوض حمرين (ذروة تراكم 17 يوماً بلغت 204.3 ملم).

تاريخ آخر صورة فضائية صالحة: 2026-04-05 11:00 بتوقيت بغداد (قبل يومين).

الفحص الميداني المقترح: افحص المياه ميدانياً فوراً قرب أقفاصك (اللون، الرائحة، العكارة السطحية، وسلوك الأسماك)، جهّز التهوية أو إجراءات الحماية المعتادة، وتواصل مع الجهات المحلية المختصة لفحص المياه.

نطاقات زمن الوصول التقريبية (تقديرية وغير معايرة):
أوقات الوصول التالية تقديرية وغير معايرة ميدانياً من مصب ديالى في دجلة، وتختلف فعلياً حسب تصريف النهر ومنسوب المياه.
• العزيزية: من 26.1 إلى 43.5 ساعة (تقديرياً بين 2026-04-06 13:06 و 2026-04-07 06:30 بتوقيت بغداد)
• الزبيدية: من 33.7 إلى 56.2 ساعة (تقديرياً بين 2026-04-06 20:42 و 2026-04-07 19:12 بتوقيت بغداد)
• النعمانية: من 46.9 إلى 78.1 ساعة (تقديرياً بين 2026-04-07 09:54 و 2026-04-08 17:06 بتوقيت بغداد)
• الكوت: من 60.7 إلى 101.1 ساعة (تقديرياً بين 2026-04-07 23:42 و 2026-04-09 16:06 بتوقيت بغداد)
ملاحظة: تم استبعاد المحطات التي انتهى نطاق وصولها التقديري قبل تاريخ هذا التقييم (وهذا لا يعني أن النهر آمن).

تنبيه مهم: هذا المؤشر يعتمد على صور الأقمار الاصطناعية وبيانات الأمطار فقط؛ لا يتنبأ بنفوق الأسماك، ولا يقيس السمية أو الأكسجين، ولا يغني عن الفحص المختبري للمياه.
```

### 5C. `CHECK_NOW` All ETA Expired (`2026-04-12` carrying `2026-04-07`, `age=5d`)
```text
الحالة: فحص ميداني فوري (تغيّر بصري واسع في النهر)

السبب: رصدت الصورة الفضائية اسوداداً وعكارة غير معتادة أسفل مصب ديالى بعرض يقارب 79% من عرض النهر. كما تترافق الحالة مع أمطار مرتفعة في حوض حمرين (ذروة تراكم 17 يوماً بلغت 204.3 ملم). ملاحظة تقنية: تم استبعاد أحدث مرور للقمر الاصطناعي لعدم صلاحية الصورة بصرياً (غيوم أو ظلال أو انعكاس شمس قوي).

تاريخ آخر صورة فضائية صالحة: 2026-04-07 11:00 بتوقيت بغداد (قبل 5 أيام).

الفحص الميداني المقترح: افحص المياه ميدانياً فوراً قرب أقفاصك (اللون، الرائحة، العكارة السطحية، وسلوك الأسماك)، جهّز التهوية أو إجراءات الحماية المعتادة، وتواصل مع الجهات المحلية المختصة لفحص المياه.

نطاقات زمن الوصول التقريبية (تقديرية وغير معايرة):
انتهت نطاقات زمن الوصول التقديرية المحسوبة من هذه الصورة الفضائية قبل تاريخ هذا التقييم، وهذا لا يعني أن النهر آمن؛ يُرجى الاعتماد على الفحص الميداني.

تنبيه مهم: هذا المؤشر يعتمد على صور الأقمار الاصطناعية وبيانات الأمطار فقط؛ لا يتنبأ بنفوق الأسماك، ولا يقيس السمية أو الأكسجين، ولا يغني عن الفحص المختبري للمياه.
```

### 5D. `WATCH` (Example: `2026-04-01`)
```text
الحالة: حالة ترقّب (أمطار مرتفعة في حوض حمرين)

السبب: تجاوز مجموع أمطار حوض حمرين خلال 17 يوماً عتبة المراقبة (الذروة خلال آخر 14 يوماً: 204.3 ملم)، مما يرفع احتمال تغيّر نوعية المياه الواردة من ديالى عند زيادة التصريف.

تاريخ آخر صورة فضائية صالحة: 2026-03-28 10:45 بتوقيت بغداد (قبل 4 أيام).

الفحص الميداني المقترح: يُنصح بزيادة المراقبة الميدانية خلال الأيام القادمة: افحص تغيّر لون أو عكارة المياه قرب الأقفاص، جهّز التهوية الاحتياطية، وتابع التحديثات المحلية لتصريف حمرين وديالى.

تنبيه مهم: هذا المؤشر يعتمد على صور الأقمار الاصطناعية وبيانات الأمطار فقط؛ لا يتنبأ بنفوق الأسماك، ولا يقيس السمية أو الأكسجين، ولا يغني عن الفحص المختبري للمياه.
```

### 5E. `WATCH` with Stale Image (`age=7d`, Example: `2026-04-04` pre-overpass)
```text
الحالة: حالة ترقّب (أمطار مرتفعة في حوض حمرين)

السبب: تجاوز مجموع أمطار حوض حمرين خلال 17 يوماً عتبة المراقبة (الذروة خلال آخر 14 يوماً: 204.3 ملم)، مما يرفع احتمال تغيّر نوعية المياه الواردة من ديالى عند زيادة التصريف. تنبيه إضافي: لا توجد صورة فضائية صالحة خلال آخر 7 أيام (بسبب الغيوم أو تعذّر التصوير)، لذا يجب الاعتماد على الفحص الميداني.

تاريخ آخر صورة فضائية صالحة: 2026-03-28 10:45 بتوقيت بغداد (قبل 7 أيام).

الفحص الميداني المقترح: يُنصح بزيادة المراقبة الميدانية خلال الأيام القادمة: افحص تغيّر لون أو عكارة المياه قرب الأقفاص، جهّز التهوية الاحتياطية، وتابع التحديثات المحلية لتصريف حمرين وديالى.

تنبيه مهم: هذا المؤشر يعتمد على صور الأقمار الاصطناعية وبيانات الأمطار فقط؛ لا يتنبأ بنفوق الأسماك، ولا يقيس السمية أو الأكسجين، ولا يغني عن الفحص المختبري للمياه.
```

### 5F. `WATCH` with Outdated/Missing Rain (sticky active trigger stays `WATCH`)
```text
الحالة: حالة ترقّب (أمطار مرتفعة في حوض حمرين)

السبب: تجاوز مجموع أمطار حوض حمرين خلال 17 يوماً عتبة المراقبة (الذروة خلال آخر 14 يوماً: 150.0 ملم)، مما يرفع احتمال تغيّر نوعية المياه الواردة من ديالى عند زيادة التصريف. تنبيه بيانات: أحدث قراءات أمطار حمرين غير مكتملة أو غير محدّثة، لكن راية الترقّب تبقى مفعّلة بناءً على الأمطار المسجّلة سابقاً.

تاريخ آخر صورة فضائية صالحة: 2026-03-25 10:45 بتوقيت بغداد (قبل يومين).

الفحص الميداني المقترح: يُنصح بزيادة المراقبة الميدانية خلال الأيام القادمة: افحص تغيّر لون أو عكارة المياه قرب الأقفاص، جهّز التهوية الاحتياطية، وتابع التحديثات المحلية لتصريف حمرين وديالى.

تنبيه مهم: هذا المؤشر يعتمد على صور الأقمار الاصطناعية وبيانات الأمطار فقط؛ لا يتنبأ بنفوق الأسماك، ولا يقيس السمية أو الأكسجين، ولا يغني عن الفحص المختبري للمياه.
```

### 5G. `NORMAL` with Complete Fresh Rain (Example: `2026-04-21`)
```text
الحالة: وضع اعتيادي (مؤشر بصري ومطري)

السبب: آخر صورة فضائية صالحة لم تُظهر بقعة داكنة واسعة تعبر معظم النهر، وأمطار حوض حمرين دون عتبة الترقّب.

تاريخ آخر صورة فضائية صالحة: 2026-04-17 10:45 بتوقيت بغداد (قبل 4 أيام).

الفحص الميداني المقترح: المتابعة اليومية المعتادة للأقفاص: راقب لون المياه ورائحتها وسلوك الأسماك عند السطح، وتأكد من جاهزية مضخات التهوية.

تنبيه مهم: هذا المؤشر يعتمد على صور الأقمار الاصطناعية وبيانات الأمطار فقط؛ لا يتنبأ بنفوق الأسماك، ولا يقيس السمية أو الأكسجين، ولا يغني عن الفحص المختبري للمياه.
```

### 5H. `NORMAL` with Unavailable Rain Data (never states rain below threshold)
```text
الحالة: وضع اعتيادي (مؤشر بصري ومطري)

السبب: آخر صورة فضائية صالحة لم تُظهر بقعة داكنة واسعة تعبر معظم النهر، لكن تعذّر تحديث قراءات أمطار حمرين (البيانات غير متوفرة أو غير مكتملة حالياً)؛ لذا لا يمكن تأكيد غياب الخطر المطري.

تاريخ آخر صورة فضائية صالحة: 2026-04-17 10:45 بتوقيت بغداد (قبل 4 أيام).

الفحص الميداني المقترح: المتابعة اليومية المعتادة للأقفاص: راقب لون المياه ورائحتها وسلوك الأسماك عند السطح، وتأكد من جاهزية مضخات التهوية.

تنبيه مهم: هذا المؤشر يعتمد على صور الأقمار الاصطناعية وبيانات الأمطار فقط؛ لا يتنبأ بنفوق الأسماك، ولا يقيس السمية أو الأكسجين، ولا يغني عن الفحص المختبري للمياه.
```

### 5I. `STALE` (Example: `2026-05-01`, `age=7d`)
```text
الحالة: بيانات قديمة — حالة النهر غير مؤكدة

السبب: لم تتوفر صورة فضائية صالحة لنهر دجلة خلال آخر 7 أيام (بسبب الغيوم أو انعكاس الشمس أو تأخر البيانات). هذه الحالة لا تعني أن النهر آمن، بل تعني تعذّر الرصد الفضائي. ملاحظة تقنية: تم استبعاد أحدث مرور للقمر الاصطناعي لعدم صلاحية الصورة بصرياً (غيوم أو ظلال أو انعكاس شمس قوي).

تاريخ آخر صورة فضائية صالحة: 2026-04-24 10:45 بتوقيت بغداد (قبل 7 أيام).

الفحص الميداني المقترح: لا تعتمد على غياب التنبيه كدليل أمان: افحص المياه ميدانياً بنفسك (اللون، الرائحة، العكارة، وحركة الأسماك) حتى تتوفر صورة فضائية صالحة جديدة.

تنبيه مهم: هذا المؤشر يعتمد على صور الأقمار الاصطناعية وبيانات الأمطار فقط؛ لا يتنبأ بنفوق الأسماك، ولا يقيس السمية أو الأكسجين، ولا يغني عن الفحص المختبري للمياه.
```

## 6. Owner Actions Status (Gate G2 & PRD F8)
1. **Gate G2 decision (`tasks.md` T3.1):** **APPROVED BY OWNER (ADR-013)** — Option A (ungated image alerts + independent `WATCH` for rain).
2. **Arabic template & rain-availability review (`PRD F8`):** **APPROVED BY OWNER (ADR-014)** — revised templates + `>=80%` dual-window / `<=2d` rain-availability rule (`NaN` treated as missing). Known limitations logged: missing rain days count as `0.0 mm`; ETA expiry is date-level, not hour-level.
