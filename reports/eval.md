# Evaluation Report: Baselines B0 & B1 (T2.1 / PRD P10)

> **PROVENANCE DISCLAIMER (ADR-005):** Precision and recall below use
> **AI labels, not ground truth** (`data/label_pack/labels_ai.csv`,
> sources=['ai_consensus_5round']). Never describe them as 100% accurate
> or human-verified. Across 5 independent visual AI rounds, `57/220` (`25.9%`)
> chips were disputed (`uncertain`), and memory-free cross-round duplicate
> agreement was `278/400` (`69.5%`) vs within-context inflated `20/20`.

> **SINGLE-EVENT LIMITATION (PRD P10):** Only **one documented mass fish-kill
> event (April 2026)** is available. One documented event cannot prove general
> detection ability; all numbers below measure historical consistency and
> false-alarm burden across 2018–2026, not verified predictive accuracy.

- **Generated (UTC):** `2026-12-26T18:49:46.948569+00:00`
- **Period covered:** `2018–2026` (`9` years)
- **Labeled sample (unique pass-1 scenes):** `200` (`wide=19`, `uncertain=50`, `invalid=21`)
- **Episode clustering rule:** alerts `<= 7` days apart count as one episode; episodes overlapping `2026-04-01`..`2026-04-30` count as the April 2026 event episode.
- **PRD P10 target (target, not a result):** at least 50% fewer non-event episodes than B0 while still alerting on `2026-04-05`.

## 1. Baseline Comparison (B0 vs B1)
| Model | Non-Event Episodes (Total) | Non-Event Ep / Yr | Event Episode Start (Delay vs Apr 5) | April 2026 First Alert | Detector Invalid Share | Alerts on Labeled `invalid` |
|---|---:|---:|---|---|---:|---:|
| **B0** | 43 | 4.78 | `2026-04-05` (+0 d) | `2026-04-05` | 111/1001 (11.1%) | 10/21 |
| **B1** | 4 | 0.44 | `2026-03-22` (-14 d) | `2026-04-01` | 0/1001 (0.0%) | 0/21 |

### `wide` Precision and Recall (Dual Evaluation)
Computed twice on unique pass-1 labeled scenes: (A) **excluding `uncertain`** (`N = 150` on the 200-scene pack), and (B) treating **`uncertain` as non-`wide`** (`N = 200`).

| Model | Mode A: `wide` Precision (excluding `uncertain`) | Mode A: Recall | Mode A: TP/FP/FN/TN | Mode B: `wide` Precision (`uncertain` as non-`wide`) | Mode B: Recall | Mode B: TP/FP/FN/TN |
|---|---:|---:|---|---:|---:|---|
| **B0** | 0.346 | 0.947 | `18/34/1/97` | 0.225 | 0.947 | `18/62/1/119` |
| **B1** | 0.273 | 0.158 | `3/8/16/123` | 0.273 | 0.158 | `3/8/16/173` |

## 2. Non-Event Alert Episodes by Year
| Model | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | Total Non-Event |
|---| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |---:|
| **B0** | 6 | 7 | 5 | 2 | 3 | 4 | 5 | 7 | 4 | 43 |
| **B1** | 2 | 0 | 0 | 0 | 0 | 0 | 1 | 1 | 0 | 4 |

## 3. Distribution of `wide` Scenes by Date
- **Total unique `wide` scenes (pass 1):** **19**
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

### Chronological Table of All Unique `wide` Scenes (with B0 & B1 Flags)
| Date | Scene ID | Period | B0 Status | B0 Alert | DN/UP | rz_dark | B1 Rain Alert | Rain Peak 17d in Prior 14d (mm) |
|---|---|---|---|---|---:|---:|---|---:|
| 2018-07-18 | `S2B_38SMB_20180718_1_L2A` | Outside Apr 2026 | `ALERT` | `True` | 0.677 | 2.935 | `False` | 0.0 |
| 2018-08-02 | `S2A_38SMB_20180802_1_L2A` | Outside Apr 2026 | `ALERT` | `True` | 0.688 | 2.829 | `False` | 0.0 |
| 2018-08-05 | `S2A_38SMB_20180805_0_L2A` | Outside Apr 2026 | `ALERT` | `True` | 0.54 | 4.239 | `False` | 0.0 |
| 2018-08-10 | `S2B_38SMB_20180810_1_L2A` | Outside Apr 2026 | `ALERT` | `True` | 0.398 | 5.59 | `False` | 0.0 |
| 2019-01-29 | `S2A_38SMB_20190129_0_L2A` | Outside Apr 2026 | `ALERT` | `True` | 0.589 | 3.776 | `False` | 62.7 |
| 2019-02-03 | `S2B_38SMB_20190203_0_L2A` | Outside Apr 2026 | `ALERT` | `True` | 0.255 | 6.956 | `False` | 62.7 |
| 2019-02-06 | `S2B_38SMB_20190206_0_L2A` | Outside Apr 2026 | `ALERT` | `True` | 0.236 | 7.129 | `False` | 62.7 |
| 2019-02-13 | `S2B_38SMB_20190213_0_L2A` | Outside Apr 2026 | `ALERT` | `True` | 0.637 | 3.316 | `False` | 61.0 |
| 2019-02-16 | `S2B_38SMB_20190216_0_L2A` | Outside Apr 2026 | `ALERT` | `True` | 0.41 | 5.474 | `False` | 61.0 |
| 2019-02-18 | `S2A_38SMB_20190218_0_L2A` | Outside Apr 2026 | `ALERT` | `True` | 0.466 | 4.944 | `False` | 61.0 |
| 2019-02-21 | `S2A_38SMB_20190221_0_L2A` | Outside Apr 2026 | `ALERT` | `True` | 0.71 | 2.622 | `False` | 61.0 |
| 2019-02-23 | `S2B_38SMB_20190223_0_L2A` | Outside Apr 2026 | `ALERT` | `True` | 0.7 | 2.712 | `False` | 61.0 |
| 2019-04-04 | `S2B_38SMB_20190404_0_L2A` | Outside Apr 2026 | `ALERT` | `True` | 0.779 | 1.962 | `False` | 89.7 |
| 2026-04-04 | `S2A_38SMB_20260404_0_L2A` | April 2026 | `SKIP_LOW_WATER` | `False` | None | None | `True` | 204.3 |
| 2026-04-05 | `S2C_38SMB_20260405_0_L2A` | April 2026 | `ALERT` | `True` | 0.615 | 3.52 | `True` | 204.3 |
| 2026-04-07 | `S2B_38SMB_20260407_1_L2A` | April 2026 | `ALERT` | `True` | 0.653 | 3.159 | `True` | 204.3 |
| 2026-04-22 | `S2C_38SMB_20260422_0_L2A` | April 2026 | `ALERT` | `True` | 0.809 | 1.677 | `False` | 88.4 |
| 2026-04-24 | `S2A_38SMB_20260424_0_L2A` | April 2026 | `ALERT` | `True` | 0.806 | 1.707 | `False` | 65.7 |
| 2026-04-30 | `S2B_38SMB_20260430_0_L2A` | April 2026 | `ALERT` | `True` | 0.714 | 2.581 | `False` | 49.0 |

## 4. B1 Rain-Only Episodes Across History (2018–2026)
| Episode Start | Episode End | Active Days | Peak 17d Rain (mm) | Classification |
|---|---|---:|---:|---|
| `2018-02-18` | `2018-03-18` | 29 | 154.3 | Non-event episode |
| `2018-12-07` | `2018-12-23` | 17 | 115.6 | Non-event episode |
| `2024-02-16` | `2024-03-15` | 29 | 114.6 | Non-event episode |
| `2025-12-12` | `2026-01-06` | 26 | 111.4 | Non-event episode |
| `2026-03-22` | `2026-04-20` | 30 | 204.3 | April 2026 event episode |

## 5. Split Protocol Verification (Ready for M1–M3 in T2.5)
- **Primary split (LOYO with `<= 7`-day boundary guard):** `9` folds; cross-year boundary scenes excluded from training: `15` scene-fold exclusions.
- **Secondary split (Past-only April 2026 replay):** `9` causal scene dates in April 2026, each trained strictly on `date < test_date`.
