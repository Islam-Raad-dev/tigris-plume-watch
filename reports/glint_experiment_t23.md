# T2.3 Sunglint Correction Experiment Report

> **PROVENANCE DISCLAIMER (ADR-005):** Labeled metrics below use **provisional AI consensus labels** (`source=ai_consensus_5round`, not human ground truth; `57/220` disputed) and only **one documented Wasit fish-kill event (April 2026)**.

## 1. Decision Gate (`tasks.md` T2.3)
- **Rule:** Keep glint correction **only if false alarms drop AND 5 April 2026 stays**.
- **Decision:** **KEEP** (`hedley_swir` + asymmetric SWIR16 guard `|delta_swir| <= 400`, logged in **ADR-008**).
- **False-alarm reduction:** Non-event alert episodes dropped from **43** (`4.78/yr`, B0) and **38** (`4.22/yr`, T2.2) to **18** (`2.00/yr`, **-58.1% vs B0**, **-52.6% vs T2.2**). Alerts on labeled `invalid` scenes dropped from `10/21` (B0) and `6/21` (T2.2) to **`0/21`**.
- **5 April 2026 preserved:** **`True`** (`dn/up=0.550`, `rz_dark=4.146`, `up_br=2128.5`, `delta_swir=-12.0`); April 2026 first alert remains **`2026-04-04`**.

## 2. Full Comparison Across All Experimental Runs (Including Failures)
| Arm | Valid | Alerts | Non-Event Ep | Ep/Yr | Apr 5 Stays? | 1st Apr Alert | Invalid Alerts | `wide` P/R (Mode A) | `wide` P/R (Mode B) |
|---|---:|---:|---:|---:|---|---|---:|---|---|
| `B0 (frozen)` | 890 | 80 | 43 | 4.78 | `True` | `2026-04-05` | 10/21 | 0.346 / 0.947 | 0.225 / 0.947 |
| `t22_no_deglint` | 862 | 74 | 38 | 4.22 | `True` | `2026-04-04` | 6/21 | 0.425 / 0.895 | 0.254 / 0.895 |
| `swir_direct` | 915 | 136 | 59 | 6.56 | `True` | `2026-04-04` | 8/21 | 0.372 / 0.842 | 0.281 / 0.842 |
| `swir_floor` | 911 | 66 | 30 | 3.33 | `True` | `2026-04-04` | 2/21 | 0.485 / 0.842 | 0.410 / 0.842 |
| `hedley_nir` | 911 | 72 | 34 | 3.78 | `True` | `2026-04-04` | 5/21 | 0.425 / 0.895 | 0.258 / 0.895 |
| `hedley_swir` | 917 | 52 | 23 | 2.56 | `True` | `2026-04-04` | 2/21 | 0.485 / 0.842 | 0.340 / 0.842 |
| **`hedley_swir_asym400`** | 861 | 43 | 18 | 2.00 | `True` | `2026-04-04` | 0/21 | 0.516 / 0.842 | 0.400 / 0.842 |

### Why Each Method Performed As Observed
- **`swir_direct` (FAILED / REJECTED):** Raw `vis - swir16` without subtracting the scene water SWIR floor over-subtracts uniform atmospheric haze/dust (e.g., on `2026-04-05`, `dn_br` collapses to `0.0`), driving non-event episodes **up** to `59`.
- **`hedley_nir` (WEAK):** Suspended sediment scatters in NIR (842 nm), confusing turbidity with glint and leaving `34` non-event episodes and `5/21` invalid alerts.
- **`swir_floor` (IMPROVED):** Subtracting excess `swir16 - p5(swir16)` cuts non-event episodes to `30` and invalid alerts to `2/21`, assuming fixed `1.0` gain.
- **`hedley_swir` (STRONG):** Fitting per-scene OLS slope against `swir16` rescues `+55` valid scenes (`917`), cuts non-event episodes to `23` (`-46.5%` vs B0), leaving only `2/21` extreme nonlinear mirror-glint alerts (`2018-07-16` `dSWIR=+732`, `2026-05-10` `dSWIR=+1195`).
- **`hedley_swir_asym400` (SELECTED / KEPT):** Combines `hedley_swir` for moderate glint with an asymmetric SWIR16 guard (`|up_swir - dn_swir| > 400.0` -> `SKIP_GLINT_ASYMMETRIC`), rejecting extreme mirror glint while passing uniform haze (`2026-04-05`: `dSWIR=-12.0`) and documented wet-season plumes (`|dSWIR|<=50`). Cuts non-event episodes to `18` (`2.00/yr`), achieves `0/21` invalid alerts, and raises `wide` Mode A/B precision to `0.516 / 0.400` at `0.842` recall.

### Non-Event Alert Episodes by Year (Selected Arm vs B0)
| Model | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | Total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B0 (frozen) | 6 | 7 | 5 | 2 | 3 | 4 | 5 | 7 | 4 | 43 |
| T2.2 (no deglint) | 5 | 6 | 4 | 1 | 3 | 4 | 3 | 6 | 6 | 38 |
| T2.3 (`hedley_swir_asym400`) | 5 | 4 | 1 | 2 | 2 | 0 | 1 | 2 | 1 | 18 |

## 3. April 2026 Scenes Under Selected T2.3 Glint Correction
| Date | Scene ID | Status | UP SWIR | DN SWIR | dSWIR | UP br | DN br | DN/UP | rz_dark | Alert |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| 2026-04-04 | `S2A_38SMB_20260404_0_L2A` | `VALID` | 1400.0 | 1350.0 | 50.0 | 2054.2 | 1300.6 | 0.633 | 3.351 | `True` |
| 2026-04-05 | `S2C_38SMB_20260405_0_L2A` | `VALID` | 1343.0 | 1355.0 | -12.0 | 2128.5 | 1169.9 | 0.55 | 4.146 | `True` |
| 2026-04-07 | `S2B_38SMB_20260407_1_L2A` | `VALID` | 494.0 | 481.0 | 13.0 | 1358.9 | 767.1 | 0.564 | 4.005 | `True` |
| 2026-04-12 | `S2C_38SMB_20260412_0_L2A` | `SKIP_CLOUD_SCL` | None | None | None | None | None | None | None | `False` |
| 2026-04-14 | `S2A_38SMB_20260414_0_L2A` | `VALID` | 378.0 | 344.0 | 34.0 | 1218.7 | 993.0 | 0.815 | 1.621 | `True` |
| 2026-04-17 | `S2B_38SMB_20260417_0_L2A` | `VALID` | 496.0 | 493.0 | 3.0 | 1278.0 | 1171.4 | 0.917 | 0.651 | `False` |
| 2026-04-22 | `S2C_38SMB_20260422_0_L2A` | `VALID` | 179.0 | 165.0 | 14.0 | 858.4 | 611.7 | 0.713 | 2.594 | `True` |
| 2026-04-24 | `S2A_38SMB_20260424_0_L2A` | `VALID` | 206.0 | 193.0 | 13.0 | 800.4 | 595.6 | 0.744 | 2.294 | `True` |
| 2026-04-30 | `S2B_38SMB_20260430_0_L2A` | `SKIP_GLINT_ASYMMETRIC` | 604.0 | 157.0 | 447.0 | None | None | None | None | `False` |

## 4. Effect on the 6 Remaining T2.2 Summer `R135` Sunglint `invalid` Alerts
| Date | Scene ID | dSWIR | T2.2 (No Deglint) | Pure `hedley_swir` | `hedley_swir_asym400` |
|---|---|---:|---|---|---|
| 2018-07-16 | `S2A_38SMB_20180716_1_L2A` | 732.0 | `ALERT (0.433)` | `ALERT (0.779)` | `SKIP_GLINT_ASYMMETRIC` |
| 2020-06-30 | `S2B_38SMB_20200630_1_L2A` | 647.0 | `ALERT (0.669)` | `NORMAL (0.96)` | `SKIP_GLINT_ASYMMETRIC` |
| 2020-07-10 | `S2B_38SMB_20200710_1_L2A` | 822.5 | `ALERT (0.599)` | `NORMAL (0.933)` | `SKIP_GLINT_ASYMMETRIC` |
| 2023-06-20 | `S2A_38SMB_20230620_0_L2A` | 678.0 | `ALERT (0.687)` | `NORMAL (1.167)` | `SKIP_GLINT_ASYMMETRIC` |
| 2025-05-30 | `S2C_38SMB_20250530_0_L2A` | 901.5 | `ALERT (0.536)` | `NORMAL (0.93)` | `SKIP_GLINT_ASYMMETRIC` |
| 2025-07-21 | `S2A_38SMB_20250721_1_L2A` | 534.0 | `ALERT (0.636)` | `NORMAL (0.863)` | `SKIP_GLINT_ASYMMETRIC` |
