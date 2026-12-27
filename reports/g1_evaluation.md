# Gate G1 Evaluation Report: B0, B0-prep, B1, and M1–M3 (T2.5 / T2.6)

> **PROVENANCE DISCLAIMER (ADR-005):** Precision, recall, and `wide`/`invalid` counts below use **provisional 5-round AI consensus labels** (`source=ai_consensus_5round`, `data/label_pack/labels_ai.csv`, not human ground truth; `57/220` disputed; memory-free cross-round duplicate agreement `278/400` (`69.5%`) vs within-context inflated `20/20`).

> **SINGLE-EVENT LIMITATION (PRD P10):** Only **one documented Wasit mass fish-kill event (April 2026)** exists. 2019 winter–spring scenes are consistent with heavy rain and regional/weekly reports, not verified per scene. One documented event cannot prove general detection ability.

- **Generated (UTC):** `2026-12-27T09:41:43.324415+00:00`
- **Anti-leakage & design-split disclosure:** Fold fitting in `M1`–`M3` is strictly unsupervised (never reads `label` rows); every LOYO fold and April 2026 past-only replay step fits its median/MAD, monthly/orbit baseline, `RobustScaler`, `IsolationForest` (`n_estimators=300`, `random_state=42`), and `contamination_q = 0.03` threshold strictly inside valid `train_ids`. **Design-set & non-blind-2026 caveat:** `2018–2025` LOYO (`N=878`, evaluated with provisional `2018–2025` AI labels) served as the T2.5 feature/hyperparameter design set before locking code (`91242ae`) and evaluating `2026` once without further tuning; **however, `2026` is NOT an untouched or blind holdout**, because `2026` scenes and results were already inspected in earlier tasks (T1.4 frozen B0, T1.6 label summary, T2.2 `2026-04-05` `SCL=6` water-mask recovery, T2.3 glint report, and T2.4 plume-width report).
- **Shared preprocessing provenance caveat:** `M1`–`M3` use zero frozen B0 darkening constants (`0.985`/`0.105`) and zero 2026 model tuning, while sharing T2.2/T2.3 optical screening with `B0-prep` (`861/1001` valid), which retains `BASELINE_GLINT_MAX_BRIGHTNESS=2200.0` (PRD P4, originally chosen looking at `2024–2026` data) and T2.2's `(NDWI > 0.02) | (SCL == 6)` fallback (ADR-007).
- **Gate G1 summary:** **PENDING OWNER APPROVAL — Technical ADR-009 criteria passed by:** `M1, M2, M3` (recommended lead candidate for owner Gate G1 decision: **`M1`**).

## 1. Gate G1 Dual-Baseline Comparison (`2018–2026`, LOYO Primary Split)
Note: `B0`, `B0-prep`, and `B1` are fixed rules (shown across `2018–2026` for reference under `Apr 5 (LOYO)`); `Alerts` counts scene alert dates for optical detectors and calendar alert days (`131`) for daily `B1`.

| Model | Valid Scenes | Alerts | Non-Event Ep | Ep/Yr | vs B0 (`43`) | vs B0-prep (`18`) | Apr 5 (LOYO) | Apr 5 (Past-Only) | Apr 2026 1st Alert | `wide` Detected | Mode A P/R | Mode B P/R | Invalid Alerts |
|---|---:|---:|---:|---:|---:|---:|---|---|---|---|---|---|---:|
| **B0** | 890/1001 | 80 | 43 | 4.78 | +0 (+0.0%) | +25 (+138.9%) | `True` | n/a | `2026-04-05` | 18/19 | 0.346 / 0.947 | 0.225 / 0.947 | 10/21 |
| **B0-prep** | 861/1001 | 43 | 18 | 2.00 | -25 (-58.1%) | +0 (+0.0%) | `True` | n/a | `2026-04-04` | 16/19 | 0.516 / 0.842 | 0.400 / 0.842 | 0/21 |
| **B1** | 1001/1001 | 131 | 4 | 0.44 | -39 (-90.7%) | -14 (-77.8%) | `True` | n/a | `2026-04-01` | 3/19 | 0.273 / 0.158 | 0.273 / 0.158 | 0/21 |
| **M1** | 861/1001 | 33 | 10 | 1.11 | -33 (-76.7%) | -8 (-44.4%) | `True` | `True` | `2026-04-04` | 16/19 | 0.571 / 0.842 | 0.500 / 0.842 | 0/21 |
| **M2** | 861/1001 | 35 | 10 | 1.11 | -33 (-76.7%) | -8 (-44.4%) | `True` | `True` | `2026-04-04` | 16/19 | 0.552 / 0.842 | 0.485 / 0.842 | 0/21 |
| **M3** | 861/1001 | 36 | 11 | 1.22 | -32 (-74.4%) | -7 (-38.9%) | `True` | `True` | `2026-04-04` | 16/19 | 0.552 / 0.842 | 0.485 / 0.842 | 0/21 |
| **M1_raw_f3** | 861/1001 | 14 | 8 | 0.89 | -35 (-81.4%) | -10 (-55.6%) | `True` | `True` | `2026-04-04` | 6/19 | 0.750 / 0.316 | 0.600 / 0.316 | 0/21 |
| **M3_b1_gated** | 861/1001 | 3 | 0 | 0.00 | -43 (-100.0%) | -18 (-100.0%) | `True` | `True` | `2026-04-04` | 3/19 | 1.000 / 0.158 | 1.000 / 0.158 | 0/21 |

## 2. Locked ADR-009 Gate G1 Criteria Pass/Fail Matrix
Adoption over `B0-prep` requires **ALL five**: `non-event ep <= 14`, `alert on 2026-04-05`, `wide >= 16/19`, `invalid alerts <= 0`, `valid scenes >= 861`.

| Model | Orig B0 Target (`<=21` & Apr 5) | `ep <= 14` | `Apr 5` | `wide >= 16/19` | `invalid == 0` | `valid >= 861` | **G1 Overall** |
|---|---|---|---|---|---|---|---|
| **B0** | FAIL | FAIL (43) | PASS | PASS (18/19) | FAIL (10) | PASS (890) | **FAIL** |
| **B0-prep** | PASS | FAIL (18) | PASS | PASS (16/19) | PASS (0) | PASS (861) | **FAIL** |
| **B1** | PASS | PASS (4) | PASS | FAIL (3/19) | PASS (0) | PASS (1001) | **FAIL** |
| **M1** | PASS | PASS (10) | PASS | PASS (16/19) | PASS (0) | PASS (861) | **PASS** |
| **M2** | PASS | PASS (10) | PASS | PASS (16/19) | PASS (0) | PASS (861) | **PASS** |
| **M3** | PASS | PASS (11) | PASS | PASS (16/19) | PASS (0) | PASS (861) | **PASS** |
| **M1_raw_f3** | PASS | PASS (8) | PASS | FAIL (6/19) | PASS (0) | PASS (861) | **FAIL** |
| **M3_b1_gated** | PASS | PASS (0) | PASS | FAIL (3/19) | PASS (0) | PASS (861) | **FAIL** |

## 3. Non-Event Alert Episodes by Year
| Model | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | Total |
|---| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |---:|
| **B0** | 6 | 7 | 5 | 2 | 3 | 4 | 5 | 7 | 4 | 43 |
| **B0-prep** | 5 | 4 | 1 | 2 | 2 | 0 | 1 | 2 | 1 | 18 |
| **B1** | 2 | 0 | 0 | 0 | 0 | 0 | 1 | 1 | 0 | 4 |
| **M1** | 5 | 4 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 10 |
| **M2** | 5 | 4 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 10 |
| **M3** | 6 | 4 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 11 |
| **M1_raw_f3** | 3 | 3 | 0 | 0 | 0 | 0 | 1 | 0 | 1 | 8 |
| **M3_b1_gated** | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## 4. Secondary Split: Strictly Causal Past-Only April 2026 Replay
Every April 2026 date `d` is scored by a fresh model trained strictly on valid scenes with `date < d` (zero future data).

| Date | Scene ID | AI Class | Valid | Reject Reason | B0-prep | M1 (score) | M2 (score) | M3 (score) | M3_b1_gated | Train Max Date |
|---|---|---|---|---|---|---|---|---|---|---|
| `2026-04-04` | `S2A_38SMB_20260404_0_L2A` | `wide` | `True` | `-` | `True` | `True` (-0.712) | `True` (-0.774) | `True` (-0.787) | `True` (-0.774) | `2026-03-28` |
| `2026-04-05` | `S2C_38SMB_20260405_0_L2A` | `wide` | `True` | `-` | `True` | `True` (-0.737) | `True` (-0.758) | `True` (-0.782) | `True` (-0.758) | `2026-04-04` |
| `2026-04-07` | `S2B_38SMB_20260407_1_L2A` | `wide` | `True` | `-` | `True` | `True` (-0.731) | `True` (-0.728) | `True` (-0.753) | `True` (-0.728) | `2026-04-05` |
| `2026-04-12` | `S2C_38SMB_20260412_0_L2A` | `narrow` | `False` | `SKIP_CLOUD_SCL` | `False` | `SKIP` | `SKIP` | `SKIP` | `SKIP` | `2026-04-07` |
| `2026-04-14` | `S2A_38SMB_20260414_0_L2A` | `narrow` | `True` | `-` | `True` | `False` (-0.564) | `False` (-0.656) | `True` (-0.680) | `False` (-0.656) | `2026-04-07` |
| `2026-04-17` | `S2B_38SMB_20260417_0_L2A` | `unlabeled` | `True` | `-` | `False` | `False` (-0.422) | `False` (-0.609) | `False` (-0.640) | `False` (-0.609) | `2026-04-14` |
| `2026-04-22` | `S2C_38SMB_20260422_0_L2A` | `wide` | `True` | `-` | `True` | `True` (-0.707) | `True` (-0.714) | `True` (-0.711) | `False` (-0.714) | `2026-04-17` |
| `2026-04-24` | `S2A_38SMB_20260424_0_L2A` | `wide` | `True` | `-` | `True` | `True` (-0.740) | `True` (-0.719) | `True` (-0.723) | `False` (-0.719) | `2026-04-22` |
| `2026-04-30` | `S2B_38SMB_20260430_0_L2A` | `wide` | `False` | `SKIP_GLINT_ASYMMETRIC` | `False` | `SKIP` | `SKIP` | `SKIP` | `SKIP` | `2026-04-24` |

### Strictly Pre-2026 (`2018–2025`) Design Verification Summary
Recorded from the `2018–2025`-only LOYO split (`N=878`, zero 2026 data) used to lock hyperparameters before evaluating `2026` once:

| Model | Valid (18-25) | Non-Event Ep (18-25) | `wide` (18-25) | Invalid Alerts | Mode A P/R | Mode B P/R |
|---|---:|---:|---|---:|---|---|
| **B0-prep** | 753/878 | 17 | 11/13 | 0/20 | 0.440 / 0.846 | 0.333 / 0.846 |
| **M1** | 753/878 | 10 | 11/13 | 0/20 | 0.458 / 0.846 | 0.379 / 0.846 |
| **M2** | 753/878 | 10 | 11/13 | 0/20 | 0.458 / 0.846 | 0.393 / 0.846 |
| **M3** | 753/878 | 11 | 11/13 | 0/20 | 0.458 / 0.846 | 0.393 / 0.846 |
| **M1_raw_f3** | 753/878 | 10 | 3/13 | 0/20 | 0.750 / 0.231 | 0.500 / 0.231 |

## 5. Failure Examples (Missed `wide` & Remaining Non-Event Episodes)
### M1
- **Missed `wide` scenes (3/19):**
  - `2018-08-05` (`S2A_38SMB_20180805_0_L2A`): valid=`False`, reason=`SKIP_CLOUD_SCL`, dn/up=`nan`, ndti_shift=`nan`, pw=`nan`, score=`nan`
  - `2019-02-13` (`S2B_38SMB_20190213_0_L2A`): valid=`False`, reason=`SKIP_CLOUD_SCL`, dn/up=`nan`, ndti_shift=`nan`, pw=`nan`, score=`nan`
  - `2026-04-30` (`S2B_38SMB_20260430_0_L2A`): valid=`False`, reason=`SKIP_GLINT_ASYMMETRIC`, dn/up=`nan`, ndti_shift=`nan`, pw=`nan`, score=`nan`
- **All non-event episodes (10):**
  - `2018-06-28`..`2018-06-28` (`n=1`): classes=`['uncertain']`, min_dn/up=`0.755`, max_pw=`0.274`, max_rain30d=`0.5 mm`
  - `2018-07-13`..`2018-07-18` (`n=2`): classes=`['narrow', 'wide']`, min_dn/up=`0.676`, max_pw=`0.739`, max_rain30d=`0.0 mm`
  - `2018-08-02`..`2018-09-01` (`n=11`): classes=`['wide', 'uncertain', 'wide', 'narrow', 'uncertain', 'narrow', 'narrow', 'narrow', 'narrow', 'narrow', 'narrow']`, min_dn/up=`0.417`, max_pw=`0.750`, max_rain30d=`0.0 mm`
  - `2018-09-09`..`2018-09-09` (`n=1`): classes=`['narrow']`, min_dn/up=`0.798`, max_pw=`0.472`, max_rain30d=`0.0 mm`
  - `2018-09-21`..`2018-09-26` (`n=2`): classes=`['narrow', 'narrow']`, min_dn/up=`0.585`, max_pw=`0.750`, max_rain30d=`0.0 mm`
  - `2019-01-29`..`2019-02-06` (`n=3`): classes=`['wide', 'wide', 'wide']`, min_dn/up=`0.272`, max_pw=`1.000`, max_rain30d=`67.8 mm`
  - `2019-02-16`..`2019-02-23` (`n=4`): classes=`['wide', 'wide', 'wide', 'wide']`, min_dn/up=`0.426`, max_pw=`1.000`, max_rain30d=`87.0 mm`
  - `2019-04-02`..`2019-04-04` (`n=2`): classes=`['unlabeled', 'wide']`, min_dn/up=`0.784`, max_pw=`0.042`, max_rain30d=`124.8 mm`
  - `2019-04-12`..`2019-04-12` (`n=1`): classes=`['uncertain']`, min_dn/up=`0.862`, max_pw=`0.243`, max_rain30d=`121.1 mm`
  - `2025-08-18`..`2025-08-18` (`n=1`): classes=`['narrow']`, min_dn/up=`0.613`, max_pw=`0.583`, max_rain30d=`0.0 mm`

### M2
- **Missed `wide` scenes (3/19):**
  - `2018-08-05` (`S2A_38SMB_20180805_0_L2A`): valid=`False`, reason=`SKIP_CLOUD_SCL`, dn/up=`nan`, ndti_shift=`nan`, pw=`nan`, score=`nan`
  - `2019-02-13` (`S2B_38SMB_20190213_0_L2A`): valid=`False`, reason=`SKIP_CLOUD_SCL`, dn/up=`nan`, ndti_shift=`nan`, pw=`nan`, score=`nan`
  - `2026-04-30` (`S2B_38SMB_20260430_0_L2A`): valid=`False`, reason=`SKIP_GLINT_ASYMMETRIC`, dn/up=`nan`, ndti_shift=`nan`, pw=`nan`, score=`nan`
- **All non-event episodes (10):**
  - `2018-04-02`..`2018-04-02` (`n=1`): classes=`['unlabeled']`, min_dn/up=`0.836`, max_pw=`0.323`, max_rain30d=`3.2 mm`
  - `2018-06-28`..`2018-06-28` (`n=1`): classes=`['uncertain']`, min_dn/up=`0.755`, max_pw=`0.274`, max_rain30d=`0.5 mm`
  - `2018-07-13`..`2018-07-18` (`n=2`): classes=`['narrow', 'wide']`, min_dn/up=`0.676`, max_pw=`0.739`, max_rain30d=`0.0 mm`
  - `2018-08-02`..`2018-09-09` (`n=13`): classes=`['wide', 'uncertain', 'wide', 'narrow', 'uncertain', 'narrow', 'narrow', 'narrow', 'narrow', 'narrow', 'narrow', 'narrow', 'narrow']`, min_dn/up=`0.417`, max_pw=`0.750`, max_rain30d=`0.0 mm`
  - `2018-09-21`..`2018-09-29` (`n=3`): classes=`['narrow', 'narrow', 'unlabeled']`, min_dn/up=`0.585`, max_pw=`0.750`, max_rain30d=`0.0 mm`
  - `2019-01-29`..`2019-02-06` (`n=3`): classes=`['wide', 'wide', 'wide']`, min_dn/up=`0.272`, max_pw=`1.000`, max_rain30d=`67.8 mm`
  - `2019-02-16`..`2019-02-23` (`n=4`): classes=`['wide', 'wide', 'wide', 'wide']`, min_dn/up=`0.426`, max_pw=`1.000`, max_rain30d=`87.0 mm`
  - `2019-04-04`..`2019-04-04` (`n=1`): classes=`['wide']`, min_dn/up=`0.784`, max_pw=`0.042`, max_rain30d=`124.8 mm`
  - `2019-04-12`..`2019-04-12` (`n=1`): classes=`['uncertain']`, min_dn/up=`0.862`, max_pw=`0.243`, max_rain30d=`121.1 mm`
  - `2025-08-18`..`2025-08-18` (`n=1`): classes=`['narrow']`, min_dn/up=`0.613`, max_pw=`0.583`, max_rain30d=`0.0 mm`

### M3
- **Missed `wide` scenes (3/19):**
  - `2018-08-05` (`S2A_38SMB_20180805_0_L2A`): valid=`False`, reason=`SKIP_CLOUD_SCL`, dn/up=`nan`, ndti_shift=`nan`, pw=`nan`, score=`nan`
  - `2019-02-13` (`S2B_38SMB_20190213_0_L2A`): valid=`False`, reason=`SKIP_CLOUD_SCL`, dn/up=`nan`, ndti_shift=`nan`, pw=`nan`, score=`nan`
  - `2026-04-30` (`S2B_38SMB_20260430_0_L2A`): valid=`False`, reason=`SKIP_GLINT_ASYMMETRIC`, dn/up=`nan`, ndti_shift=`nan`, pw=`nan`, score=`nan`
- **All non-event episodes (11):**
  - `2018-04-02`..`2018-04-02` (`n=1`): classes=`['unlabeled']`, min_dn/up=`0.836`, max_pw=`0.323`, max_rain30d=`3.2 mm`
  - `2018-06-28`..`2018-06-28` (`n=1`): classes=`['uncertain']`, min_dn/up=`0.755`, max_pw=`0.274`, max_rain30d=`0.5 mm`
  - `2018-07-13`..`2018-07-18` (`n=2`): classes=`['narrow', 'wide']`, min_dn/up=`0.676`, max_pw=`0.739`, max_rain30d=`0.0 mm`
  - `2018-08-02`..`2018-09-01` (`n=11`): classes=`['wide', 'uncertain', 'wide', 'narrow', 'uncertain', 'narrow', 'narrow', 'narrow', 'narrow', 'narrow', 'narrow']`, min_dn/up=`0.417`, max_pw=`0.750`, max_rain30d=`0.0 mm`
  - `2018-09-09`..`2018-09-09` (`n=1`): classes=`['narrow']`, min_dn/up=`0.798`, max_pw=`0.472`, max_rain30d=`0.0 mm`
  - `2018-09-21`..`2018-09-29` (`n=3`): classes=`['narrow', 'narrow', 'unlabeled']`, min_dn/up=`0.585`, max_pw=`0.750`, max_rain30d=`0.0 mm`
  - `2019-01-29`..`2019-02-06` (`n=3`): classes=`['wide', 'wide', 'wide']`, min_dn/up=`0.272`, max_pw=`1.000`, max_rain30d=`67.8 mm`
  - `2019-02-16`..`2019-02-23` (`n=4`): classes=`['wide', 'wide', 'wide', 'wide']`, min_dn/up=`0.426`, max_pw=`1.000`, max_rain30d=`87.0 mm`
  - `2019-04-02`..`2019-04-04` (`n=2`): classes=`['unlabeled', 'wide']`, min_dn/up=`0.784`, max_pw=`0.042`, max_rain30d=`124.8 mm`
  - `2019-04-12`..`2019-04-12` (`n=1`): classes=`['uncertain']`, min_dn/up=`0.862`, max_pw=`0.243`, max_rain30d=`121.1 mm`
  - `2025-08-18`..`2025-08-18` (`n=1`): classes=`['narrow']`, min_dn/up=`0.613`, max_pw=`0.583`, max_rain30d=`0.0 mm`

## 6. Diagnostic Ablation: Guard-Only (A) & Plain Darkness Threshold (B) vs `M1`
Tests whether `M1`'s `IsolationForest` adds real value over simpler rules with zero changes to `M1`, G1 criteria, or labels:
- **Ablation A (guard-only):** training-fold `rz_train >= 1.5` alone (no `IsolationForest`).
- **Ablation B (plain darkness threshold matched to `M1`'s `2018–2025` alert count `K=30`):** shown in both training-fold z-score form (**B1:** `rz_train >= 2.961`) and raw ratio form (**B2:** `dn_over_up <= 0.8065`), chosen strictly on `2018–2025` with no `IsolationForest`, no `ndti_shift`, and no month/orbit adjustment.

### 6A. `2018–2025` Only (`N=878`, `valid=753`)
| Method | Valid | Alerts | Non-Event Ep | Ep/Yr | `wide` Detected | Mode A P/R | Mode B P/R | Invalid Alerts |
|---|---:|---:|---:|---:|---|---|---|---:|
| **B0-prep** | 753/878 | 36 | 17 | 2.12 | 11/13 | 0.440 / 0.846 | 0.333 / 0.846 | 0/20 |
| **Ablation A: Guard-only (rz >= 1.5)** | 753/878 | 89 | 44 | 5.50 | 11/13 | 0.367 / 0.846 | 0.229 / 0.846 | 0/20 |
| **Ablation B1: Plain rz >= 2.961 (K=30)** | 753/878 | 30 | 13 | 1.62 | 11/13 | 0.478 / 0.846 | 0.367 / 0.846 | 0/20 |
| **Ablation B2: Plain dn/up <= 0.8065 (K=30)** | 753/878 | 30 | 15 | 1.88 | 11/13 | 0.478 / 0.846 | 0.379 / 0.846 | 0/20 |
| **M1 (IsolationForest)** | 753/878 | 30 | 10 | 1.25 | 11/13 | 0.458 / 0.846 | 0.379 / 0.846 | 0/20 |

### 6B. `2026` Only (`N=123`, `valid=108`; LOYO `2026` Fold + Causal Past-Only)
| Method | Valid | Alerts | Non-Event Ep | Ep/Yr | Apr 5 (LOYO) | Apr 5 (Past-Only) | Apr 2026 1st Alert | `wide` Detected | Mode A P/R | Mode B P/R | Invalid Alerts |
|---|---:|---:|---:|---:|---|---|---|---|---|---|---:|
| **B0-prep** | 108/123 | 7 | 1 | 1.00 | `True` | n/a | `2026-04-04` | 5/6 | 0.833 / 0.833 | 0.714 / 0.833 | 0/1 |
| **Ablation A: Guard-only (rz >= 1.5)** | 108/123 | 8 | 2 | 2.00 | `True` | `True` | `2026-04-04` | 5/6 | 0.833 / 0.833 | 0.714 / 0.833 | 0/1 |
| **Ablation B1: Plain rz >= 2.961 (K=30)** | 108/123 | 5 | 0 | 0.00 | `True` | `True` | `2026-04-04` | 5/6 | 1.000 / 0.833 | 1.000 / 0.833 | 0/1 |
| **Ablation B2: Plain dn/up <= 0.8065 (K=30)** | 108/123 | 5 | 0 | 0.00 | `True` | `True` | `2026-04-04` | 5/6 | 1.000 / 0.833 | 1.000 / 0.833 | 0/1 |
| **M1 (IsolationForest)** | 108/123 | 5 | 0 | 0.00 | `True` | `True` | `2026-04-04` | 5/6 | 1.000 / 0.833 | 1.000 / 0.833 | 0/1 |

### 6C. Full `2018–2026` (`N=1,001`, `valid=861`)
| Method | Valid | Alerts | Non-Event Ep | Ep/Yr | Apr 5 (LOYO/PO) | `wide` Detected | Mode A P/R | Mode B P/R | Invalid Alerts | G1 (`<=14` & all 5) |
|---|---:|---:|---:|---:|---|---|---|---|---:|---|
| **B0-prep** | 861/1001 | 43 | 18 | 2.00 | `True/n/a` | 16/19 | 0.516 / 0.842 | 0.400 / 0.842 | 0/21 | **FAIL** |
| **Ablation A: Guard-only (rz >= 1.5)** | 861/1001 | 96 | 46 | 5.11 | `True/True` | 16/19 | 0.444 / 0.842 | 0.291 / 0.842 | 0/21 | **FAIL** |
| **Ablation B1: Plain rz >= 2.961 (K=30)** | 861/1001 | 38 | 16 | 1.78 | `True/True` | 16/19 | 0.552 / 0.842 | 0.444 / 0.842 | 0/21 | **FAIL** |
| **Ablation B2: Plain dn/up <= 0.8065 (K=30)** | 861/1001 | 35 | 15 | 1.67 | `True/True` | 16/19 | 0.571 / 0.842 | 0.471 / 0.842 | 0/21 | **FAIL** |
| **M1 (IsolationForest)** | 861/1001 | 33 | 10 | 1.11 | `True/True` | 16/19 | 0.571 / 0.842 | 0.500 / 0.842 | 0/21 | **PASS** |

- **Diagnostic takeaway:**
  - **Ablation A fails badly (`44` ep on `2018–2025`, `2` ep on `2026`, `46` full):** proves the `rz_train >= 1.5` directional guard is **not** doing the filtering; training-fold MAD (`~0.05`) makes `rz >= 1.5` fire on `96` scenes.
  - **Ablation B vs `M1` on `2018–2025` & full `2018–2026`:** At the exact same `K=30` alert count on `2018–2025`, `M1` cuts non-event episodes from `13` (B1) and `15` (B2) down to **`10`**; across full `2018–2026`, both plain thresholds **FAIL Gate G1** (`16 > 14` for B1, `15 > 14` for B2) while `M1` achieves `10`. Specifically on `2018–2025`, plain B2 alerted on 6 scattered negative-NDTI dry-summer scenes that `M1` skipped (`2019-08-20` (uncertain, dn/up=0.762, ndti=-0.037), `2020-08-14` (uncertain, dn/up=0.804, ndti=-0.022), `2020-08-19` (narrow, dn/up=0.757, ndti=-0.028), `2021-06-17` (unlab, dn/up=0.806, ndti=-0.000), `2021-07-12` (uncertain, dn/up=0.791, ndti=-0.077), `2025-06-18` (uncertain, dn/up=0.803, ndti=-0.035)), while `M1` instead alerted on 6 clustered/positive-NDTI scenes (`2018-07-23` (narrow, dn/up=0.835, ndti=+0.009), `2018-08-15` (uncertain, dn/up=0.813, ndti=+0.027), `2018-08-17` (narrow, dn/up=0.837, ndti=+0.018), `2019-02-26` (uncertain, dn/up=0.884, ndti=+0.032), `2019-04-02` (unlab, dn/up=0.848, ndti=+0.129), `2019-04-12` (uncertain, dn/up=0.862, ndti=+0.053)).
  - **Honest `2026` caveat:** On `2026` alone (`N=123`), both plain darkness thresholds (B1 and B2) produce the **exact same `2026` predictions as `M1`** (`5` alerts, `0` non-event episodes, `5/6` `wide`, `1.000/1.000` precision, `2026-04-05` `True/True`), because all 5 valid April 2026 `wide` scenes sit below `dn/up <= 0.744` while `2026-04-14` (`narrow`) sits at `0.815`.

## 7. 5-Seed Stability Table (`seeds 42, 43, 44, 45, 46`)
Exact per-seed LOYO results for locked `M1`, `M2`, and `M3` (`n_estimators=300`, `contamination_q=0.03`, `min_darkening_rz=1.5`) backing the 5-seed stability claim:

### 7A. `2018–2025` LOYO (`N=878`, `valid=753`)
| Model | Seed | Alerts | Non-Event Ep | `wide` Detected | Mode A P | Mode B P | Invalid Alerts |
|---|---:|---:|---:|---|---:|---:|---:|
| **M1** | 42 | 30 | 10 | 11/13 | 0.458 | 0.379 | 0 |
| **M1** | 43 | 30 | 10 | 11/13 | 0.458 | 0.379 | 0 |
| **M1** | 44 | 30 | 10 | 11/13 | 0.458 | 0.379 | 0 |
| **M1** | 45 | 30 | 10 | 11/13 | 0.458 | 0.379 | 0 |
| **M1** | 46 | 30 | 10 | 11/13 | 0.458 | 0.379 | 0 |
| **M2** | 42 | 32 | 10 | 11/13 | 0.458 | 0.393 | 0 |
| **M2** | 43 | 33 | 10 | 11/13 | 0.458 | 0.393 | 0 |
| **M2** | 44 | 33 | 10 | 11/13 | 0.458 | 0.393 | 0 |
| **M2** | 45 | 32 | 10 | 11/13 | 0.458 | 0.393 | 0 |
| **M2** | 46 | 33 | 10 | 11/13 | 0.458 | 0.393 | 0 |
| **M3** | 42 | 34 | 11 | 11/13 | 0.458 | 0.393 | 0 |
| **M3** | 43 | 31 | 12 | 11/13 | 0.478 | 0.407 | 0 |
| **M3** | 44 | 31 | 12 | 11/13 | 0.478 | 0.407 | 0 |
| **M3** | 45 | 32 | 11 | 11/13 | 0.458 | 0.393 | 0 |
| **M3** | 46 | 34 | 11 | 11/13 | 0.458 | 0.393 | 0 |

### 7B. Full `2018–2026` LOYO (`N=1,001`, `valid=861`)
| Model | Seed | Alerts | Non-Event Ep | Apr 5 (LOYO) | `wide` Detected | Mode A P | Mode B P | Invalid Alerts |
|---|---:|---:|---:|---|---|---:|---:|---:|
| **M1** | 42 | 33 | 10 | `True` | 16/19 | 0.571 | 0.500 | 0 |
| **M1** | 43 | 33 | 10 | `True` | 16/19 | 0.571 | 0.500 | 0 |
| **M1** | 44 | 32 | 10 | `True` | 16/19 | 0.593 | 0.516 | 0 |
| **M1** | 45 | 33 | 10 | `True` | 16/19 | 0.571 | 0.500 | 0 |
| **M1** | 46 | 33 | 10 | `True` | 16/19 | 0.571 | 0.500 | 0 |
| **M2** | 42 | 35 | 10 | `True` | 16/19 | 0.552 | 0.485 | 0 |
| **M2** | 43 | 35 | 11 | `True` | 16/19 | 0.571 | 0.500 | 0 |
| **M2** | 44 | 36 | 10 | `True` | 16/19 | 0.552 | 0.485 | 0 |
| **M2** | 45 | 34 | 11 | `True` | 16/19 | 0.571 | 0.500 | 0 |
| **M2** | 46 | 35 | 10 | `True` | 16/19 | 0.552 | 0.485 | 0 |
| **M3** | 42 | 36 | 11 | `True` | 16/19 | 0.552 | 0.485 | 0 |
| **M3** | 43 | 35 | 11 | `True` | 16/19 | 0.552 | 0.485 | 0 |
| **M3** | 44 | 35 | 11 | `True` | 16/19 | 0.552 | 0.485 | 0 |
| **M3** | 45 | 35 | 11 | `True` | 16/19 | 0.552 | 0.485 | 0 |
| **M3** | 46 | 35 | 11 | `True` | 16/19 | 0.552 | 0.485 | 0 |

## 8. Model Comparison, Ablation Findings & Gate G1 Recommendation for Owner
- **`M1` vs `M2` (plume-width overlap & episode bridging):** Both `M1` and `M2` pass all five ADR-009 criteria (`10` non-event episodes each, `16/19` `wide`, `0` invalid, `861` valid, `2026-04-05` `True/True`), **but `M2` does not improve over `M1`**. Because Summer 2018 `narrow` plumes overlap the `wide` width band (`0.58–0.75`, `reports/plume_width_t24.md` Section 4), adding F4 width inside `IsolationForest` increases raw alerts (`35` vs `33`) and lowers precision (Mode A `0.552` vs `0.571`, Mode B `0.485` vs `0.500`). Crucially, `M2` only ties `M1` at `10` episodes due to **episode bridging**: an extra `narrow` alert between `2018-09-01` and `2018-09-09` merges two `M1` episodes into one longer episode (`2018-08-02..2018-09-09`, `n=13`), masking `M2`'s extra false-alarm episode on `2018-04-02`. Plume width F4 remains stored in `f3_v1` for operator evidence and T3.1 `CHECK_NOW` rules (PRD F7).
- **`M3` (causal rain inside `IsolationForest`):** Passes all five criteria (`11` non-event episodes, `36` alerts), but is slightly noisier than `M1` (adds `2018-04-02` and alerts on fading `2026-04-14` `narrow` due to residual rain), supporting keeping rainfall in the separate `WATCH` state (PRD F6/F7).
- **Why `M1_raw_f3` failed (reported per PRD P10):** Feeding raw two-sided contextual columns (`month_sin`, `month_cos`, `up_px`, `dn_px`, `is_orbit_r135`, `up_br`, `dn_br`) directly into `IsolationForest` isolates normal river-stage and seasonal outliers rather than dark plumes, causing severe `wide` recall loss (`6/19`).
- **Why `M3_b1_gated` fails G1 (Gate G2 preview):** Hard-gating image alerts with provisional `B1` (`17d >= 100 mm`) eliminates **all** (`0`) non-event episodes, but also suppresses all `8` valid `2019` wet-season `wide` scenes (where prior-14d peak 17d rain was `61.0–89.7 mm`), all `3` valid Summer `2018` `wide` scenes (`0.0 mm`), and late-April `2026` `wide` scenes (`2026-04-22` `88.4 mm`, `2026-04-24` `65.7 mm`, after `B1` ended on `2026-04-20`), dropping `wide` detection to `3/19`.
- **Gate G1 decision status:** **PENDING OWNER APPROVAL — Technical ADR-009 criteria passed by:** `M1, M2, M3` (recommended lead candidate for owner Gate G1 decision: **`M1`**).
- **Owner action needed (T2.6 Gate G1):** Review the metrics, design-set & shared preprocessing caveats, April 2026 causal replay, and failure examples above, then record the final G1 decision (adopt **`M1`**, adopt `M2`, or keep `B0-prep`) before starting M3 (T3.1).
