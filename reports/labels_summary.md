# Label Import Summary (T1.6)

> **PROVENANCE DISCLAIMER (ADR-005):** These are **AI labels, not ground truth**
> (`source=ai_consensus_5round`, imported from `data/label_pack/labels_ai.csv`).
> They are 5-round independent AI visual consensus labels, not human-verified
> owner labels or laboratory truth. Inter-round disagreement left
> **57/220** chips disputed (`uncertain`).

- **Imported file:** `data/label_pack/labels_ai.csv`
- **SHA-256:** `4a751bac0d61a9bf531be4f75b6adb762d4a6f79538ef0e10031a7e3b3de241e`
- **Total chips:** **220** (`200` unique scenes)

## Class Counts
| Class | All Chips (N=220) | Unique Scenes (pass 1) | B0 Alerts Stratum | Non-Alerts Stratum |
|---|---:|---:|---:|---:|
| `invalid` | 24 | 21 | 10 | 11 |
| `normal` | 97 | 90 | 8 | 82 |
| `narrow` | 22 | 20 | 16 | 4 |
| `wide` | 20 | 19 | 18 | 1 |
| `uncertain` | 57 | 50 | 28 | 22 |

## Blind Duplicate Relabel Agreement
- **Duplicate pairs:** 20
- **Merged pass-1 vs pass-2 exact match:** 20/20 (100.0%), Cohen's kappa = `1.0`
- **Memory-free cross-round duplicate match ($R_i$ vs $R_j$, $i \ne j$):** **278/400 (69.5%)**
- **Caveat (ADR-005):** Raw within-round 20/20 matching is inflated by shared subagent context memory recognizing identical PNGs; use the cross-round rate above as the memory-free consistency measure.

## Distribution of `wide` Scenes by Date (Unique pass-1 Scenes)
- **Total unique `wide` scenes:** **19**
- **Inside April 2026 (`2026-04`):** **6**
- **Outside April 2026:** **13**

### `wide` Count by Year
| Year | `wide` Scenes |
|---|---:|
| 2018 | 4 |
| 2019 | 9 |
| 2026 | 6 |

### `wide` Count by Year-Month
| Year-Month | `wide` Scenes | Period |
|---|---:|---|
| `2018-07` | 1 | Outside April 2026 |
| `2018-08` | 3 | Outside April 2026 |
| `2019-01` | 1 | Outside April 2026 |
| `2019-02` | 7 | Outside April 2026 |
| `2019-04` | 1 | Outside April 2026 |
| `2026-04` | 6 | April 2026 event |

### All Unique `wide` Scenes (Chronological)
| Date | Scene ID | Period | Stratum | B0 Status | DN/UP | rz_dark |
|---|---|---|---|---|---:|---:|
| 2018-07-18 | `S2B_38SMB_20180718_1_L2A` | Outside Apr 2026 | `alert` | `ALERT` | 0.677 | 2.935 |
| 2018-08-02 | `S2A_38SMB_20180802_1_L2A` | Outside Apr 2026 | `alert` | `ALERT` | 0.688 | 2.829 |
| 2018-08-05 | `S2A_38SMB_20180805_0_L2A` | Outside Apr 2026 | `alert` | `ALERT` | 0.54 | 4.239 |
| 2018-08-10 | `S2B_38SMB_20180810_1_L2A` | Outside Apr 2026 | `alert` | `ALERT` | 0.398 | 5.59 |
| 2019-01-29 | `S2A_38SMB_20190129_0_L2A` | Outside Apr 2026 | `alert` | `ALERT` | 0.589 | 3.776 |
| 2019-02-03 | `S2B_38SMB_20190203_0_L2A` | Outside Apr 2026 | `alert` | `ALERT` | 0.255 | 6.956 |
| 2019-02-06 | `S2B_38SMB_20190206_0_L2A` | Outside Apr 2026 | `alert` | `ALERT` | 0.236 | 7.129 |
| 2019-02-13 | `S2B_38SMB_20190213_0_L2A` | Outside Apr 2026 | `alert` | `ALERT` | 0.637 | 3.316 |
| 2019-02-16 | `S2B_38SMB_20190216_0_L2A` | Outside Apr 2026 | `alert` | `ALERT` | 0.41 | 5.474 |
| 2019-02-18 | `S2A_38SMB_20190218_0_L2A` | Outside Apr 2026 | `alert` | `ALERT` | 0.466 | 4.944 |
| 2019-02-21 | `S2A_38SMB_20190221_0_L2A` | Outside Apr 2026 | `alert` | `ALERT` | 0.71 | 2.622 |
| 2019-02-23 | `S2B_38SMB_20190223_0_L2A` | Outside Apr 2026 | `alert` | `ALERT` | 0.7 | 2.712 |
| 2019-04-04 | `S2B_38SMB_20190404_0_L2A` | Outside Apr 2026 | `alert` | `ALERT` | 0.779 | 1.962 |
| 2026-04-04 | `S2A_38SMB_20260404_0_L2A` | April 2026 | `non_alert` | `SKIP_LOW_WATER` | None | None |
| 2026-04-05 | `S2C_38SMB_20260405_0_L2A` | April 2026 | `alert` | `ALERT` | 0.615 | 3.52 |
| 2026-04-07 | `S2B_38SMB_20260407_1_L2A` | April 2026 | `alert` | `ALERT` | 0.653 | 3.159 |
| 2026-04-22 | `S2C_38SMB_20260422_0_L2A` | April 2026 | `alert` | `ALERT` | 0.809 | 1.677 |
| 2026-04-24 | `S2A_38SMB_20260424_0_L2A` | April 2026 | `alert` | `ALERT` | 0.806 | 1.707 |
| 2026-04-30 | `S2B_38SMB_20260430_0_L2A` | April 2026 | `alert` | `ALERT` | 0.714 | 2.581 |
