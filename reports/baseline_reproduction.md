# Baseline B0 Reproduction Report (T1.4)

Reproduced with `scripts/reproduce_baseline.py` using frozen PRD P4 constants in `src/tpw/config.py`.

## Summary
- Total scenes processed: **1001**
- Valid scenes (`ALERT` + `NORMAL`): **890**
- Baseline alerts (`rz_dark >= 1.5`): **80**
- Status counts: `{'NORMAL': 810, 'SKIP_GLINT': 99, 'ALERT': 80, 'SKIP_LOW_WATER': 10, 'ERR': 2}`
- First April 2026 alert date: **2026-04-05**

## Per-Year Breakdown
| Year | Total | Valid | Alerts | Skip Glint | Skip Low Water | Errors | Alert Rate % |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2018 | 95 | 79 | 21 | 10 | 4 | 2 | 26.6% |
| 2019 | 109 | 96 | 17 | 12 | 1 | 0 | 17.7% |
| 2020 | 109 | 101 | 6 | 7 | 1 | 0 | 5.9% |
| 2021 | 117 | 108 | 2 | 9 | 0 | 0 | 1.9% |
| 2022 | 103 | 84 | 3 | 18 | 1 | 0 | 3.6% |
| 2023 | 97 | 92 | 4 | 5 | 0 | 0 | 4.3% |
| 2024 | 109 | 96 | 5 | 13 | 0 | 0 | 5.2% |
| 2025 | 139 | 124 | 11 | 14 | 1 | 0 | 8.9% |
| 2026 | 123 | 110 | 11 | 11 | 2 | 0 | 10.0% |

## April 2026 Scenes
| Date | Scene ID | Status | Alert | UP Brightness | DN/UP | rz_dark |
|---|---|---|---|---:|---:|---:|
| 2026-04-04 | `S2A_38SMB_20260404_0_L2A` | `SKIP_LOW_WATER` | `False` | nan | nan | nan |
| 2026-04-05 | `S2C_38SMB_20260405_0_L2A` | `ALERT` | `True` | 2192.2 | 0.615 | 3.52 |
| 2026-04-07 | `S2B_38SMB_20260407_1_L2A` | `ALERT` | `True` | 1396.0 | 0.653 | 3.159 |
| 2026-04-12 | `S2C_38SMB_20260412_0_L2A` | `ALERT` | `True` | 1262.0 | 0.804 | 1.727 |
| 2026-04-14 | `S2A_38SMB_20260414_0_L2A` | `ALERT` | `True` | 1250.0 | 0.816 | 1.613 |
| 2026-04-17 | `S2B_38SMB_20260417_0_L2A` | `NORMAL` | `False` | 1292.5 | 0.905 | 0.763 |
| 2026-04-22 | `S2C_38SMB_20260422_0_L2A` | `ALERT` | `True` | 887.0 | 0.809 | 1.677 |
| 2026-04-24 | `S2A_38SMB_20260424_0_L2A` | `ALERT` | `True` | 843.0 | 0.806 | 1.707 |
| 2026-04-30 | `S2B_38SMB_20260430_0_L2A` | `ALERT` | `True` | 1010.5 | 0.714 | 2.581 |

## Comparison Against Frozen Reference CSV
- Reference valid / alerts: **890** / **80**
- Reproduced valid / alerts: **890** / **80**
- Exact status matches: **1001 / 1001**
- Total differing scenes: **0**
