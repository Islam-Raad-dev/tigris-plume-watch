# T2.2 Water Polygon and SCL Screening Report

> **PROVENANCE DISCLAIMER (ADR-005):** Labeled metrics below use **provisional AI consensus labels** (`source=ai_consensus_5round`, not human ground truth; `57/220` disputed) and only **one documented Wasit fish-kill event (April 2026)**.

## 1. Screening Configuration
- Static WGS84 Tigris channel corridor polygons (`UPSTREAM_WATER_POLYGON_WGS84`, `DOWNSTREAM_WATER_POLYGON_WGS84`) derived strictly from pre-2026 (`2018-2025`) clear-sky water occurrence (zero 2026 leakage), reducing rectangular slice area by ~75-77%.
- Masked Sentinel-2 L2A SCL classes: `[0, 1, 3, 8, 9, 10, 11]` (0=NoData, 1=Saturated, 3=CloudShadow, 8=CloudMed, 9=CloudHigh, 10=ThinCirrus, 11=Snow/Ice). Class `2` (Dark Area/Shadow) is preserved because Sen2Cor frequently flags dark Diyala sewage plumes as class `2`.
- Corridor invalid-SCL rejection cap: `>0.25` in either UP or DN polygon -> `SKIP_CLOUD_SCL`.
- Surrounding reach-box cloud-shadow (`SCL=3`) cap: `>0.10` in either `UP_SLICE` or `DN_SLICE` -> `SKIP_CLOUD_SHADOW_SCL` (catches cloud shadows over water where Sen2Cor retains `SCL=6` on shadowed river pixels).
- Water pixels inside static river polygons combine `(NDWI > 0.02) | (SCL == 6)` intersected with valid SCL, recovering hazy/hyper-turbid flood water (such as `2026-04-04` and `2026-04-05`, where B0 had `0` in-channel NDWI pixels on `2026-04-05` and relied on an off-channel pond).
- Glint cap (`>2200.0`) and minimum water pixels (`<20`) match frozen B0 to isolate the exact effect of water polygons + SCL screening.

## 2. Effect on Valid Scenes and Screening Counts (N=1,001)
| Metric | B0 (Rectangular, No SCL) | T2.2 (Water Polygon + SCL) | Delta |
|---|---:|---:|---:|
| Valid scenes | 890 (88.9%) | 862 (86.1%) | -28 |
| Invalid / rejected scenes | 111 (11.1%) | 139 (13.9%) | +28 |
| Total alert scenes (B0 darkness rule) | 80 | 74 | -6 |
| Non-event alert episodes (total) | 43 | 38 | -5 |
| Non-event episodes / yr | 4.78 | 4.22 | -0.56 |
| April 2026 first alert | `2026-04-05` | `2026-04-04` | - |
| Alerts on labeled `invalid` (N=21) | 10/21 | 6/21 | -4 |
| `wide` P / R (Mode A: excl. `uncertain`) | 0.346 / 0.947 | 0.425 / 0.895 | - |
| `wide` P / R (Mode B: `uncertain` non-`wide`) | 0.225 / 0.947 | 0.254 / 0.895 | - |

### Status Breakdown
- **B0 statuses:** `{'ALERT': 80, 'ERR': 2, 'NORMAL': 810, 'SKIP_GLINT': 99, 'SKIP_LOW_WATER': 10}`
- **T2.2 statuses:** `{'ERR': 2, 'SKIP_CLOUD_SCL': 58, 'SKIP_CLOUD_SHADOW_SCL': 2, 'SKIP_GLINT': 77, 'VALID': 862}`

### Transition Matrix (Rows: B0 Status, Columns: T2.2 Status)
| B0 \\ T2.2 | `ERR` | `SKIP_CLOUD_SCL` | `SKIP_CLOUD_SHADOW_SCL` | `SKIP_GLINT` | `VALID` |
|---|---:|---:|---:|---:|---:|
| `ALERT` | 0 | 11 | 2 | 0 | 67 |
| `ERR` | 2 | 0 | 0 | 0 | 0 |
| `NORMAL` | 0 | 27 | 0 | 0 | 783 |
| `SKIP_GLINT` | 0 | 15 | 0 | 76 | 8 |
| `SKIP_LOW_WATER` | 0 | 5 | 0 | 1 | 4 |

## 3. April 2026 Event Scenes
| Date | Scene ID | B0 | T2.2 | UP bad | DN bad | UP px | DN px | DN/UP | rz | Alert |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---|
| 2026-04-04 | `S2A_38SMB_20260404_0_L2A` | `SKIP_LOW_WATER` | `VALID` | 0.00 | 0.00 | 1017 | 791 | 0.639 | 3.298 | `True` |
| 2026-04-05 | `S2C_38SMB_20260405_0_L2A` | `ALERT` | `VALID` | 0.00 | 0.00 | 1083 | 790 | 0.555 | 4.099 | `True` |
| 2026-04-07 | `S2B_38SMB_20260407_1_L2A` | `ALERT` | `VALID` | 0.00 | 0.00 | 1097 | 864 | 0.587 | 3.79 | `True` |
| 2026-04-12 | `S2C_38SMB_20260412_0_L2A` | `ALERT` | `SKIP_CLOUD_SCL` | 0.94 | 1.00 | 69 | 1 | nan | nan | `False` |
| 2026-04-14 | `S2A_38SMB_20260414_0_L2A` | `ALERT` | `VALID` | 0.00 | 0.00 | 1106 | 1096 | 0.842 | 1.366 | `False` |
| 2026-04-17 | `S2B_38SMB_20260417_0_L2A` | `NORMAL` | `VALID` | 0.01 | 0.00 | 1074 | 1066 | 0.934 | 0.49 | `False` |
| 2026-04-22 | `S2C_38SMB_20260422_0_L2A` | `ALERT` | `VALID` | 0.00 | 0.00 | 1108 | 1101 | 0.753 | 2.211 | `True` |
| 2026-04-24 | `S2A_38SMB_20260424_0_L2A` | `ALERT` | `VALID` | 0.00 | 0.00 | 1110 | 1097 | 0.754 | 2.201 | `True` |
| 2026-04-30 | `S2B_38SMB_20260430_0_L2A` | `ALERT` | `VALID` | 0.00 | 0.00 | 1085 | 1084 | 0.72 | 2.525 | `True` |

## 4. Effect on All 19 AI-Labeled `wide` Scenes
| Date | Scene ID | B0 Alert | T2.2 Status | UP bad | DN bad | T2.2 DN/UP | T2.2 Alert |
|---|---|---|---|---:|---:|---:|---|
| 2018-07-18 | `S2B_38SMB_20180718_1_L2A` | `True` | `VALID` | 0.00 | 0.00 | 0.698 | `True` |
| 2018-08-02 | `S2A_38SMB_20180802_1_L2A` | `True` | `VALID` | 0.00 | 0.00 | 0.712 | `True` |
| 2018-08-05 | `S2A_38SMB_20180805_0_L2A` | `True` | `SKIP_CLOUD_SCL` | 0.29 | 0.02 | nan | `False` |
| 2018-08-10 | `S2B_38SMB_20180810_1_L2A` | `True` | `VALID` | 0.00 | 0.00 | 0.424 | `True` |
| 2019-01-29 | `S2A_38SMB_20190129_0_L2A` | `True` | `VALID` | 0.00 | 0.00 | 0.667 | `True` |
| 2019-02-03 | `S2B_38SMB_20190203_0_L2A` | `True` | `VALID` | 0.00 | 0.01 | 0.274 | `True` |
| 2019-02-06 | `S2B_38SMB_20190206_0_L2A` | `True` | `VALID` | 0.00 | 0.00 | 0.272 | `True` |
| 2019-02-13 | `S2B_38SMB_20190213_0_L2A` | `True` | `SKIP_CLOUD_SCL` | 0.00 | 0.37 | nan | `False` |
| 2019-02-16 | `S2B_38SMB_20190216_0_L2A` | `True` | `VALID` | 0.00 | 0.01 | 0.426 | `True` |
| 2019-02-18 | `S2A_38SMB_20190218_0_L2A` | `True` | `VALID` | 0.00 | 0.01 | 0.479 | `True` |
| 2019-02-21 | `S2A_38SMB_20190221_0_L2A` | `True` | `VALID` | 0.00 | 0.00 | 0.718 | `True` |
| 2019-02-23 | `S2B_38SMB_20190223_0_L2A` | `True` | `VALID` | 0.01 | 0.00 | 0.709 | `True` |
| 2019-04-04 | `S2B_38SMB_20190404_0_L2A` | `True` | `VALID` | 0.01 | 0.00 | 0.785 | `True` |
| 2026-04-04 | `S2A_38SMB_20260404_0_L2A` | `False` | `VALID` | 0.00 | 0.00 | 0.639 | `True` |
| 2026-04-05 | `S2C_38SMB_20260405_0_L2A` | `True` | `VALID` | 0.00 | 0.00 | 0.555 | `True` |
| 2026-04-07 | `S2B_38SMB_20260407_1_L2A` | `True` | `VALID` | 0.00 | 0.00 | 0.587 | `True` |
| 2026-04-22 | `S2C_38SMB_20260422_0_L2A` | `True` | `VALID` | 0.00 | 0.00 | 0.753 | `True` |
| 2026-04-24 | `S2A_38SMB_20260424_0_L2A` | `True` | `VALID` | 0.00 | 0.00 | 0.754 | `True` |
| 2026-04-30 | `S2B_38SMB_20260430_0_L2A` | `True` | `VALID` | 0.00 | 0.00 | 0.72 | `True` |

## 5. Remaining Alerts on Labeled `invalid` Scenes (Cloud vs Glint Audit)
| Date | Scene ID | Orbit | Cloud % | UP bad | DN bad | UP br | DN br | DN/UP |
|---|---|---|---:|---:|---:|---:|---:|---:|
| 2018-07-16 | `S2A_38SMB_20180716_1_L2A` | `R135` | 0.1 | 0.00 | 0.00 | 2023.5 | 876.0 | 0.433 |
| 2020-06-30 | `S2B_38SMB_20200630_1_L2A` | `R135` | 0.1 | 0.00 | 0.00 | 1493.0 | 999.0 | 0.669 |
| 2020-07-10 | `S2B_38SMB_20200710_1_L2A` | `R135` | 0.1 | 0.00 | 0.00 | 1373.0 | 822.0 | 0.599 |
| 2023-06-20 | `S2A_38SMB_20230620_0_L2A` | `R135` | 0.1 | 0.00 | 0.00 | 1231.2 | 845.5 | 0.687 |
| 2025-05-30 | `S2C_38SMB_20250530_0_L2A` | `R135` | 0.2 | 0.00 | 0.00 | 1457.5 | 780.8 | 0.536 |
| 2025-07-21 | `S2A_38SMB_20250721_1_L2A` | `R135` | 0.0 | 0.00 | 0.00 | 1214.0 | 772.5 | 0.636 |

- **OmniCloudMask decision (`tasks.md`):** `0/6` remaining alerts on labeled `invalid` scenes have scene cloud `>= 5%`. All remaining false alerts above are `0.0-0.2%` cloud summer `R135` sunglint scenes (handled in T2.3), not missed clouds/shadows — so OmniCloudMask (heavy PyTorch dependency) is **not needed**.
