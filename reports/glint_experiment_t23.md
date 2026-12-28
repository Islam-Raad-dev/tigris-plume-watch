# T2.3 Sunglint Correction Experiment Report

> **PROVENANCE DISCLAIMER (ADR-005):** Labeled metrics below use **provisional AI consensus labels** (`source=ai_consensus_5round`, not human ground truth; `57/220` disputed) and only **one documented Wasit fish-kill event (April 2026)**.

## 1. Decision Gate (`tasks.md` T2.3)
- **Rule:** Keep glint correction **only if false alarms drop AND 5 April 2026 stays**.
- **Decision:** **KEEP** (`hedley_swir` + asymmetric SWIR16 guard `|delta_swir| <= 400`, logged in **ADR-008**).
- **Zero-2026-leakage cap selection:** The `400` cap was selected **strictly on `2018-2025` scenes (`N=878`)** (Section 2 below), achieving `0/19` labeled `invalid` alerts, `17` non-event episodes (`2.12/yr`), and the highest `2018-2025` `wide` Mode A/B precision without rejecting any `2018-2025` `wide` scene. Held-out **`2026` was evaluated once afterward** (Section 3); the cap was **not** raised to `500` or `600` to retain `2026-04-30`.
- **Full-archive (`2018-2026`) impact:** Non-event episodes dropped from **43** (`4.78/yr`, B0) and **38** (`4.22/yr`, T2.2) to **18** (`2.00/yr`, **-58.1% vs B0**, **-52.6% vs T2.2**). Alerts on labeled `invalid` dropped to **`0/21`**.
- **Held-out 2026 result (reported once):** `108/123` valid, `15` rejected, `1` non-event episode, `0/2` labeled `invalid` alerts, April 2026 first alert **`2026-04-04`**, and **`2026-04-05` preserved = `True`** (`dn/up=0.550`, `rz_dark=4.146`, `dSWIR=-12.0`).

## 2. SWIR16 Asymmetry Cap Selection Strictly on `2018-2025` (`N=878`, No 2026 Data)
Applied on top of T2.2 screening + `hedley_swir` deglinting. Only `2018-2025` scenes were used to choose `GLINT_MAX_DELTA_SWIR`.

| Cap (`|dSWIR|`) | Valid (18-25) | Rejected (Asym) | Non-Event Ep | Ep/Yr | Invalid Alerts | `wide` P/R (Mode A) | `wide` P/R (Mode B) | Rejected `2018-2025` `wide` Scenes |
|---|---:|---|---:|---:|---:|---|---|---|
| `300` | 745 | 133 (60) | 16 | 2.00 | 0/19 | 0.417 / 0.769 | 0.323 / 0.769 | `2018-08-05` (SKIP_CLOUD_SCL), `2018-08-10` (SKIP_GLINT_ASYMMETRIC, dSWIR=+332), `2019-02-13` (SKIP_CLOUD_SCL) |
| **`400`** | 753 | 125 (50) | 17 | 2.12 | 0/19 | 0.440 / 0.846 | 0.333 / 0.846 | `2018-08-05` (SKIP_CLOUD_SCL), `2019-02-13` (SKIP_CLOUD_SCL) |
| `500` | 761 | 117 (40) | 18 | 2.25 | 0/19 | 0.440 / 0.846 | 0.324 / 0.846 | `2018-08-05` (SKIP_CLOUD_SCL), `2019-02-13` (SKIP_CLOUD_SCL) |
| `600` | 769 | 109 (32) | 18 | 2.25 | 0/19 | 0.440 / 0.846 | 0.314 / 0.846 | `2018-08-05` (SKIP_CLOUD_SCL), `2019-02-13` (SKIP_CLOUD_SCL) |
| `none` | 799 | 79 (0) | 19 | 2.38 | 1/19 | 0.423 / 0.846 | 0.297 / 0.846 | `2018-08-05` (SKIP_CLOUD_SCL), `2019-02-13` (SKIP_CLOUD_SCL) |

- **Why `400` wins on `2018-2025` alone:** `none` leaves labeled `invalid` alert `2018-07-16` (`dSWIR=+732`) and extreme glint `2019-06-16` (`dSWIR=-1915`, `19` ep). `600` and `500` leave summer-glint false-alarm episodes (`2025-07-24` `dSWIR=+416`, `2025-07-29` `dSWIR=+572`, `2018-08-20` `dSWIR=+410`; `18` ep). `300` drops only `1` more episode (`2019-08-20`) while rejecting `2018-08-10` (`wide`, `dSWIR=+332`) and lowering `2018-2025` `wide` P/R. `400` reaches `0/19` invalid alerts, `17` non-event episodes, and the best `2018-2025` `wide` P/R (`0.440/0.846` Mode A, `0.333/0.846` Mode B) with zero extra `2018-2025` `wide` rejections.

## 3. Held-Out `2026` (Reported Once) & Full `2018-2026` Cap Table (`300/400/500/600/none`)
Shown for transparency after selecting `400` on `2018-2025`. The cap was **not** adjusted based on `2026`.

| Cap (`|dSWIR|`) | Valid (All / 26) | Rejected (All / 26) | Non-Event Ep (All / 26) | Apr 5 Stays? | Rejected April 2026 Scenes | Rejected `wide` Scenes (All 2018-2026) |
|---|---|---|---|---|---|---|
| `300` | 852 / 107 | 149 / 16 | 17 (1.89/yr) / 1 | `True` | `2026-04-12` (SKIP_CLOUD_SCL), `2026-04-30` (SKIP_GLINT_ASYMMETRIC, dSWIR=+447) | `2018-08-05` (SKIP_CLOUD_SCL), `2018-08-10` (SKIP_GLINT_ASYMMETRIC, dSWIR=+332), `2019-02-13` (SKIP_CLOUD_SCL), `2026-04-30` (SKIP_GLINT_ASYMMETRIC, dSWIR=+447) |
| **`400`** | 861 / 108 | 140 / 15 | 18 (2.00/yr) / 1 | `True` | `2026-04-12` (SKIP_CLOUD_SCL), `2026-04-30` (SKIP_GLINT_ASYMMETRIC, dSWIR=+447) | `2018-08-05` (SKIP_CLOUD_SCL), `2019-02-13` (SKIP_CLOUD_SCL), `2026-04-30` (SKIP_GLINT_ASYMMETRIC, dSWIR=+447) |
| `500` | 872 / 111 | 129 / 12 | 20 (2.22/yr) / 2 | `True` | `2026-04-12` (SKIP_CLOUD_SCL) | `2018-08-05` (SKIP_CLOUD_SCL), `2019-02-13` (SKIP_CLOUD_SCL) |
| `600` | 881 / 112 | 120 / 11 | 21 (2.33/yr) / 3 | `True` | `2026-04-12` (SKIP_CLOUD_SCL) | `2018-08-05` (SKIP_CLOUD_SCL), `2019-02-13` (SKIP_CLOUD_SCL) |
| `none` | 917 / 118 | 84 / 5 | 23 (2.56/yr) / 4 | `True` | `2026-04-12` (SKIP_CLOUD_SCL) | `2018-08-05` (SKIP_CLOUD_SCL), `2019-02-13` (SKIP_CLOUD_SCL) |

## 4. Full Comparison Across Deglinting Methods (Including Failures, `2018-2026`)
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
- **`hedley_swir` (STRONG):** Fitting per-scene OLS slope against `swir16` rescues `+55` valid scenes (`917`), cuts non-event episodes to `23` (`-46.5%` vs B0), leaving `2/21` extreme nonlinear mirror-glint alerts (`2018-07-16` `dSWIR=+732`, `2026-05-10` `dSWIR=+1195`).
- **`hedley_swir_asym400` (SELECTED / KEPT):** Combines `hedley_swir` with the `2018-2025`-selected asymmetric SWIR16 guard (`|up_swir - dn_swir| > 400.0` -> `SKIP_GLINT_ASYMMETRIC`), rejecting extreme mirror glint while passing uniform haze (`2026-04-05`: `dSWIR=-12.0`) and 2019/April-2026 wet-season `wide` scenes (`|dSWIR| <= 50`). Cuts full-archive non-event episodes to `18` (`2.00/yr`) with `0/21` invalid alerts.

### Non-Event Alert Episodes by Year
| Model | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | Total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B0 (frozen) | 6 | 7 | 5 | 2 | 3 | 4 | 5 | 7 | 4 | 43 |
| T2.2 (no deglint) | 5 | 6 | 4 | 1 | 3 | 4 | 3 | 6 | 6 | 38 |
| B0-prep (`hedley_swir_asym400`) | 5 | 4 | 1 | 2 | 2 | 0 | 1 | 2 | 1 | 18 |

## 5. April 2026 Scenes & T2.2 `R135` Glint Audit
### A. April 2026 Scenes Under Selected `hedley_swir_asym400` (`B0-prep`)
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

### B. Effect on the 6 Remaining T2.2 Summer `R135` Sunglint `invalid` Alerts
| Date | Scene ID | dSWIR | T2.2 (No Deglint) | Pure `hedley_swir` | `hedley_swir_asym400` |
|---|---|---:|---|---|---|
| 2018-07-16 | `S2A_38SMB_20180716_1_L2A` | 732.0 | `ALERT (0.433)` | `ALERT (0.779)` | `SKIP_GLINT_ASYMMETRIC` |
| 2020-06-30 | `S2B_38SMB_20200630_1_L2A` | 647.0 | `ALERT (0.669)` | `NORMAL (0.96)` | `SKIP_GLINT_ASYMMETRIC` |
| 2020-07-10 | `S2B_38SMB_20200710_1_L2A` | 822.5 | `ALERT (0.599)` | `NORMAL (0.933)` | `SKIP_GLINT_ASYMMETRIC` |
| 2023-06-20 | `S2A_38SMB_20230620_0_L2A` | 678.0 | `ALERT (0.687)` | `NORMAL (1.167)` | `SKIP_GLINT_ASYMMETRIC` |
| 2025-05-30 | `S2C_38SMB_20250530_0_L2A` | 901.5 | `ALERT (0.536)` | `NORMAL (0.93)` | `SKIP_GLINT_ASYMMETRIC` |
| 2025-07-21 | `S2A_38SMB_20250721_1_L2A` | 534.0 | `ALERT (0.636)` | `NORMAL (0.863)` | `SKIP_GLINT_ASYMMETRIC` |

## 6. Proposed Gate G1 Dual-Baseline Comparison (Pending Owner Approval)
> **NOTE:** `PRD.md` has **not** been modified. This section proposes how Gate G1 (T2.6) should evaluate `M1`, `M2`, and `M3` once T2.5 runs.

- **Why a second baseline is needed:** T2.2 + T2.3 preprocessing alone (`B0-prep`, using the frozen B0 darkness rule with zero ML) already lowers non-event episodes from `43` (`4.78/yr`) to `18` (`2.00/yr`, `-58.1%`), which already exceeds PRD P10's original `>= 50%` reduction target against raw B0. Comparing ML models **only** against raw `B0 (43)` would let a model that adds zero value over preprocessing appear to pass.
- **Proposed G1 comparison table:** Evaluate every candidate (`M1`, `M2`, `M3`) side by side against **both** baselines (plus `B1` rain-only) on identical LOYO and past-only splits:
  1. **`B0` (frozen, `43` non-event ep, `4.78/yr`):** Original PRD P10 anchor (`>= 50%` reduction + `2026-04-05` alert preserved).
  2. **`B0-prep` (T2.2 + T2.3 + frozen B0 rule, `18` non-event ep, `2.00/yr`, `0/21` invalid alerts):** Preprocessing-only baseline isolating the true marginal value of anomaly modeling (`M1`), plume width (`M2`), and rain (`M3`).
- **Proposed G1 pass criteria for adopting ML over `B0-prep`:** Report deltas vs **both** `B0` and `B0-prep` on (a) non-event episodes/yr (especially dry-season `narrow`/summer false alarms, e.g., `2018`), (b) `2026-04-05` detection and April 2026 delay, and (c) dual `wide` precision/recall (Mode A & Mode B). Adopt an ML model only if it improves measurably over `B0-prep` without losing `2026-04-05` or degrading `wide` recall materially; otherwise report honestly at G1 and let the owner decide between `B0-prep` (+ width/rain rules) vs ML.
