# T2.4 Cross-River Plume Width Report (PRD P6 F4)

> **PROVENANCE DISCLAIMER (ADR-005):** Class comparisons below use **provisional AI consensus labels** (`source=ai_consensus_5round`, not human ground truth; `57/220` disputed) and only **one documented Wasit fish-kill event (April 2026)**.

## 1. Transect Method & Configuration
- **10 evenly spaced perpendicular transects** across the straight, island-free single-channel downstream Tigris reach inside `DOWNSTREAM_WATER_POLYGON_WGS84` (between small sandbar rows `215-224` and split island rows `272-297`, traced strictly from `2018-2025` clear-sky water occurrence).
- Computed on **T2.2-screened water masks** after **T2.3 Hedley SWIR16 deglinting** (scenes failing T2.2 SCL/shadow or T2.3 `|delta_swir| > 400` are skipped with their screening reason).
- A downstream transect water pixel is marked dark when `(green + red) / 2 < 0.75 * up_ref_br` (`>= 25%` darker than deglinted upstream Tigris median brightness). Scene `plume_width_fraction` is the median dark fraction across valid transects (`>= 4` water px per transect, `>= 3` valid transects).
- Total scenes processed: **1001** | Valid plume-width scenes: **861** (86.0%).

## 2. Summer 2018 vs April 2026 (and Winter-Spring 2019 Reference)
| Cohort | Valid Scenes | `plume_width_fraction` Med [IQR] | Min..Max | `contiguous_width` Med [IQR] | `west_half` Med | `east_half` Med | River Width (px) |
|---|---:|---|---|---|---|---:|---:|
| Summer 2018 (all valid Jun-Sep) | 36 | 0.259 [0.04, 0.51] | 0.000..0.750 | 0.231 [0.04, 0.42] | 0.173 | 0.425 | 10.0 |
| Summer 2018 (B0 alert scenes) | 17 | 0.550 [0.41, 0.69] | 0.118..0.750 | 0.441 [0.29, 0.52] | 0.309 | 0.838 | 10.0 |
| Summer 2018 (AI-labeled `narrow`) | 14 | 0.472 [0.35, 0.64] | 0.118..0.750 | 0.375 [0.26, 0.46] | 0.280 | 0.710 | 10.0 |
| Winter-Spring 2019 (AI `wide`, consistent with rain & regional reports) | 8 | 0.850 [0.67, 1.00] | 0.042..1.000 | 0.833 [0.62, 1.00] | 0.700 | 1.000 | 10.5 |
| April 2026 (all valid scenes) | 7 | 0.578 [0.52, 0.86] | 0.314..1.000 | 0.550 [0.43, 0.75] | 0.200 | 1.000 | 10.5 |
| **April 2026 (AI `wide`, peak Apr 4-7 + Apr 22-24)** | 5 | 0.789 [0.58, 0.93] | 0.573..1.000 | 0.694 [0.55, 0.80] | 0.500 | 1.000 | 10.5 |

## 3. Distribution Across Provisional AI Label Classes (Medians Order Cleanly, With Substantial Scene-Level Overlap)
### A. Strictly Pre-2026 (`2018-2025`, Zero 2026 Data)
| Class | N | `plume_width_fraction` Med [IQR] | Min..Max | `contiguous_width` Med [IQR] | `west_half` Med | `east_half` Med |
|---|---:|---|---|---|---|---:|
| `normal` | 70 | 0.000 [0.00, 0.00] | 0.000..0.303 | 0.000 [0.00, 0.00] | 0.000 | 0.000 |
| `uncertain` | 38 | 0.120 [0.00, 0.23] | 0.000..0.550 | 0.101 [0.00, 0.19] | 0.183 | 0.000 |
| `narrow` | 18 | 0.443 [0.35, 0.61] | 0.118..0.750 | 0.341 [0.23, 0.43] | 0.317 | 0.646 |
| `wide` | 11 | 0.710 [0.67, 1.00] | 0.042..1.000 | 0.620 [0.53, 1.00] | 0.450 | 1.000 |

### B. Full Archive (`2018-2026`)
| Class | N | `plume_width_fraction` Med [IQR] | Min..Max | `contiguous_width` Med [IQR] | `west_half` Med | `east_half` Med |
|---|---:|---|---|---|---|---:|
| `normal` | 82 | 0.000 [0.00, 0.02] | 0.000..0.303 | 0.000 [0.00, 0.02] | 0.000 | 0.000 |
| `uncertain` | 40 | 0.129 [0.00, 0.24] | 0.000..0.550 | 0.106 [0.00, 0.19] | 0.183 | 0.000 |
| `narrow` | 19 | 0.463 [0.35, 0.60] | 0.118..0.750 | 0.348 [0.23, 0.43] | 0.309 | 0.646 |
| `wide` | 16 | 0.724 [0.65, 1.00] | 0.042..1.000 | 0.643 [0.54, 1.00] | 0.457 | 1.000 |

## 4. Class Overlap Audit (Individual Overlapping Scenes)
Plume width alone does **not** cleanly separate `narrow` from `wide` or `normal` from `narrow` at the scene level:
- **`narrow` vs `wide` full overlap range:** `[0.0417, 0.7500]` (pulled down to `0.0417` by low-contrast `wide` scene `2019-04-04`, whose overall `dn/up=0.784` sits above the `0.75` pixel cutoff; excluding `2019-04-04`, the remaining `wide` scenes start at `0.5729` on `2026-04-22`, where **6/19** `narrow` scenes reach `>= 0.5729` and **9/16** `wide` scenes fall `<= 0.7500`).
- **`normal` vs `narrow` overlap range:** `[0.1181, 0.3030]` (**5/82** `normal` scenes `>= 0.1181` and **4/19** `narrow` scenes `<= 0.3030`).

### A. `narrow` Scenes Reaching the Core `wide` Band (`>= 0.5729`)
| Date | Scene ID | AI Class | Plume Width | Contiguous | West Half | East Half |
|---|---|---|---:|---:|---:|---:|
| 2018-08-12 | `S2A_38SMB_20180812_0_L2A` | `narrow` | 0.7500 | 0.6000 | 0.5000 | 1.0000 |
| 2018-09-21 | `S2A_38SMB_20180921_1_L2A` | `narrow` | 0.7500 | 0.5417 | 0.5000 | 1.0000 |
| 2018-08-25 | `S2A_38SMB_20180825_1_L2A` | `narrow` | 0.6851 | 0.4643 | 0.4643 | 0.9286 |
| 2018-08-22 | `S2A_38SMB_20180822_1_L2A` | `narrow` | 0.6458 | 0.5227 | 0.4500 | 1.0000 |
| 2018-08-30 | `S2B_38SMB_20180830_1_L2A` | `narrow` | 0.6202 | 0.4111 | 0.4500 | 0.7946 |
| 2025-08-18 | `S2C_38SMB_20250818_0_L2A` | `narrow` | 0.5833 | 0.3485 | 0.5500 | 0.7333 |

### B. `wide` Scenes Within the `narrow` Range (`<= 0.7500`)
| Date | Scene ID | AI Class | Plume Width | Contiguous | West Half | East Half |
|---|---|---|---:|---:|---:|---:|
| 2019-04-04 | `S2B_38SMB_20190404_0_L2A` | `wide` | 0.0417 | 0.0333 | 0.0000 | 0.0000 |
| 2026-04-22 | `S2C_38SMB_20260422_0_L2A` | `wide` | 0.5729 | 0.5505 | 0.1548 | 1.0000 |
| 2026-04-24 | `S2A_38SMB_20260424_0_L2A` | `wide` | 0.5778 | 0.4833 | 0.2000 | 0.9375 |
| 2019-02-21 | `S2A_38SMB_20190221_0_L2A` | `wide` | 0.6458 | 0.6202 | 0.2917 | 1.0000 |
| 2018-08-02 | `S2A_38SMB_20180802_1_L2A` | `wide` | 0.6515 | 0.5000 | 0.3000 | 1.0000 |
| 2019-02-23 | `S2B_38SMB_20190223_0_L2A` | `wide` | 0.6833 | 0.6667 | 0.3667 | 1.0000 |
| 2019-01-29 | `S2A_38SMB_20190129_0_L2A` | `wide` | 0.7000 | 0.6182 | 0.4000 | 1.0000 |
| 2018-08-10 | `S2B_38SMB_20180810_1_L2A` | `wide` | 0.7098 | 0.5227 | 0.4643 | 1.0000 |
| 2018-07-18 | `S2B_38SMB_20180718_1_L2A` | `wide` | 0.7386 | 0.5455 | 0.4500 | 1.0000 |

### C. `normal` vs `narrow` Overlapping Scenes (`[0.1181, 0.3030]`)
| Date | Scene ID | AI Class | Plume Width | Contiguous |
|---|---|---|---:|---:|
| 2018-09-06 | `S2B_38SMB_20180906_0_L2A` | `narrow` | 0.2444 | 0.2444 |
| 2025-08-23 | `S2B_38SMB_20250823_0_L2A` | `narrow` | 0.2222 | 0.1465 |
| 2018-07-23 | `S2A_38SMB_20180723_0_L2A` | `narrow` | 0.1222 | 0.1056 |
| 2018-06-23 | `S2A_38SMB_20180623_1_L2A` | `narrow` | 0.1181 | 0.1181 |
| 2022-06-12 | `S2A_38SMB_20220612_0_L2A` | `normal` | 0.3030 | 0.1623 |
| 2019-01-19 | `S2A_38SMB_20190119_0_L2A` | `normal` | 0.2053 | 0.2000 |
| 2025-06-21 | `S2B_38SMB_20250621_0_L2A` | `normal` | 0.1944 | 0.1181 |
| 2021-09-18 | `S2A_38SMB_20210918_1_L2A` | `normal` | 0.1847 | 0.1056 |
| 2022-07-17 | `S2B_38SMB_20220717_0_L2A` | `normal` | 0.1394 | 0.1250 |

## 5. April 2026 Date-by-Date Plume Width Profile
| Date | Scene ID | AI Class | Status | Transects | River W (px) | Plume Width | Contiguous | West Half | East Half |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| 2026-04-04 | `S2A_38SMB_20260404_0_L2A` | `wide` | `VALID` | 9/10 | 11.0 | 1.0 | 1.0 | 1.0 | 1.0 |
| 2026-04-05 | `S2C_38SMB_20260405_0_L2A` | `wide` | `VALID` | 9/10 | 11.0 | 0.9333 | 0.8 | 0.8571 | 1.0 |
| 2026-04-07 | `S2B_38SMB_20260407_1_L2A` | `wide` | `VALID` | 10/10 | 10.0 | 0.7889 | 0.6937 | 0.5 | 1.0 |
| 2026-04-12 | `S2C_38SMB_20260412_0_L2A` | `narrow` | `SKIP_CLOUD_SCL` | 0/10 | nan | nan | nan | nan | nan |
| 2026-04-14 | `S2A_38SMB_20260414_0_L2A` | `narrow` | `VALID` | 10/10 | 10.5 | 0.4626 | 0.3786 | 0.1548 | 0.7571 |
| 2026-04-17 | `S2B_38SMB_20260417_0_L2A` | `nan` | `VALID` | 10/10 | 10.5 | 0.3137 | 0.275 | 0.0 | 0.55 |
| 2026-04-22 | `S2C_38SMB_20260422_0_L2A` | `wide` | `VALID` | 10/10 | 10.5 | 0.5729 | 0.5505 | 0.1548 | 1.0 |
| 2026-04-24 | `S2A_38SMB_20260424_0_L2A` | `wide` | `VALID` | 10/10 | 10.5 | 0.5778 | 0.4833 | 0.2 | 0.9375 |
| 2026-04-30 | `S2B_38SMB_20260430_0_L2A` | `wide` | `SKIP_GLINT_ASYMMETRIC` | 0/10 | nan | nan | nan | nan | nan |

## 6. Summer 2018 (Jun-Sep) B0-Alert Scenes Plume Width Profile
| Date | Scene ID | AI Class | Status | River W (px) | Plume Width | Contiguous | West Half | East Half |
|---|---|---|---|---:|---:|---:|---:|---:|
| 2018-06-23 | `S2A_38SMB_20180623_1_L2A` | `narrow` | `VALID` | 10.0 | 0.1181 | 0.1181 | 0.25 | 0.0 |
| 2018-06-28 | `S2B_38SMB_20180628_2_L2A` | `uncertain` | `VALID` | 10.5 | 0.2738 | 0.202 | 0.45 | 0.0714 |
| 2018-07-13 | `S2A_38SMB_20180713_0_L2A` | `narrow` | `VALID` | 9.5 | 0.4143 | 0.2929 | 0.3095 | 0.5 |
| 2018-07-18 | `S2B_38SMB_20180718_1_L2A` | `wide` | `VALID` | 11.0 | 0.7386 | 0.5455 | 0.45 | 1.0 |
| 2018-07-31 | `S2B_38SMB_20180731_1_L2A` | `uncertain` | `SKIP_GLINT_ASYMMETRIC` | nan | nan | nan | nan | nan |
| 2018-08-02 | `S2A_38SMB_20180802_1_L2A` | `wide` | `VALID` | 10.5 | 0.6515 | 0.5 | 0.3 | 1.0 |
| 2018-08-05 | `S2A_38SMB_20180805_0_L2A` | `wide` | `SKIP_CLOUD_SCL` | nan | nan | nan | nan | nan |
| 2018-08-07 | `S2B_38SMB_20180807_1_L2A` | `uncertain` | `VALID` | 10.5 | 0.5505 | 0.458 | 0.2 | 0.8452 |
| 2018-08-10 | `S2B_38SMB_20180810_1_L2A` | `wide` | `VALID` | 10.0 | 0.7098 | 0.5227 | 0.4643 | 1.0 |
| 2018-08-12 | `S2A_38SMB_20180812_0_L2A` | `narrow` | `VALID` | 9.0 | 0.75 | 0.6 | 0.5 | 1.0 |
| 2018-08-15 | `S2A_38SMB_20180815_1_L2A` | `uncertain` | `VALID` | 10.0 | 0.3229 | 0.25 | 0.1458 | 0.5 |
| 2018-08-20 | `S2B_38SMB_20180820_1_L2A` | `uncertain` | `SKIP_GLINT_ASYMMETRIC` | nan | nan | nan | nan | nan |
| 2018-08-22 | `S2A_38SMB_20180822_1_L2A` | `narrow` | `VALID` | 10.0 | 0.6458 | 0.5227 | 0.45 | 1.0 |
| 2018-08-25 | `S2A_38SMB_20180825_1_L2A` | `narrow` | `VALID` | 10.0 | 0.6851 | 0.4643 | 0.4643 | 0.9286 |
| 2018-08-27 | `S2B_38SMB_20180827_1_L2A` | `narrow` | `VALID` | 10.0 | 0.4722 | 0.3333 | 0.225 | 0.6458 |
| 2018-08-30 | `S2B_38SMB_20180830_1_L2A` | `narrow` | `VALID` | 10.0 | 0.6202 | 0.4111 | 0.45 | 0.7946 |
| 2018-09-01 | `S2A_38SMB_20180901_1_L2A` | `narrow` | `VALID` | 10.0 | 0.3452 | 0.2222 | 0.3095 | 0.4 |
| 2018-09-09 | `S2B_38SMB_20180909_1_L2A` | `narrow` | `VALID` | 10.0 | 0.4722 | 0.441 | 0.0 | 0.8375 |
| 2018-09-21 | `S2A_38SMB_20180921_1_L2A` | `narrow` | `VALID` | 9.0 | 0.75 | 0.5417 | 0.5 | 1.0 |
| 2018-09-26 | `S2B_38SMB_20180926_1_L2A` | `narrow` | `VALID` | 10.0 | 0.5 | 0.4006 | 0.25 | 0.775 |
