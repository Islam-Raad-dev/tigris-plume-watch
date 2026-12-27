# Architecture and Engineering Decisions

Non-obvious choices are recorded here with date, decision, reason, and rejected option (AGENTS.md section 7). Dependency licences are recorded per AGENTS.md section 4.

## ADR-001: Python 3.11+ pinned dependency stack and verified licences
- **Date:** 2026-12-26
- **Decision:** Pin exact versions compatible with both Python 3.11 and 3.12 in `pyproject.toml`, use `hatchling==1.33.0` as the build backend for `src/` layout, and standardize outbound HTTP + FastAPI test client calls on `httpx==0.29.0`.
- **Reason:** Guarantees reproducible clean-clone builds across Python 3.11 and 3.12 (the earlier `feasibility/.venv` on Python 3.12 used `numpy 2.5.5` and `rasterio 1.5.2`, which do not resolve on Python 3.11). Using `httpx` avoids duplicating `requests` alongside `httpx`, and `hatchling` avoids creating `src/*.egg-info` directories on editable installs.
- **Rejected option:** Unpinned `>=` ranges (risk silent breakage), Python 3.12-only pins, or shipping both `requests` and `httpx`.

### Verified direct dependency licences (from installed metadata / PyPI)
| Package | Version | Role | Licence |
|---|---|---|---|
| `hatchling` | `1.33.0` | Build backend | MIT |
| `alembic` | `1.20.1` | SQLite migrations | MIT |
| `certifi` | `2026.11.20` | TLS CA bundle for GDAL/HTTP | MPL-2.0 |
| `fastapi` | `0.168.5` | Read-only `/api/v1` service | MIT |
| `httpx` | `0.29.0` | HTTP client & FastAPI `TestClient` | BSD-3-Clause |
| `numpy` | `2.4.6` | Array processing | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 |
| `pandas` | `3.1.2` | Tabular backtest & evaluation | BSD-3-Clause |
| `pillow` | `13.0.0` | Label-pack image chips | MIT-CMU |
| `pydantic` | `2.14.4` | Typed schemas | MIT |
| `pydantic-settings` | `2.16.4` | `.env` / environment settings | MIT |
| `pyproj` | `3.7.2` | Coordinate transforms (WGS84 to UTM) | MIT |
| `rasterio` | `1.4.4` | Windowed Sentinel-2 COG reads | BSD-3-Clause (metadata: `BSD`) |
| `scikit-learn` | `1.9.1` | Unsupervised anomaly detection | BSD-3-Clause |
| `sqlalchemy` | `2.1.10` | ORM and DB engine | MIT |
| `uvicorn` | `0.58.0` | ASGI server | BSD-3-Clause |
| `pytest` | `9.2.0` | Test runner (dev) | MIT |
| `ruff` | `0.17.8` | Linter (dev) | MIT |

## ADR-002: Central configuration module with frozen B0 baseline constants
- **Date:** 2026-12-26
- **Decision:** Keep all domain constants (confluence BBOX, NDWI/brightness/MAD thresholds, Hamrin coordinates, provisional rain rule, uncalibrated downstream ETA table, UTC/Asia/Baghdad timezones) in `src/tpw/config.py` with provenance comments, and load runtime configuration via `pydantic-settings` with `TPW_` prefix.
- **Reason:** Prevents scattered magic numbers, documents the exact PRD/feasibility origin of every constant, preserves frozen B0 constants for baseline reproduction in T1.4, and keeps secrets out of git.
- **Rejected option:** Importing constants directly from gitignored `feasibility/` scripts or spreading constants across subpackages.

## ADR-003: GitHub Actions CI matrix across Python 3.11 and 3.12
- **Date:** 2026-12-26
- **Decision:** Run `ruff check .` and `pytest -q` on `ubuntu-latest` for Python `3.11` and `3.12` on pushes to `develop`, pull requests to `main`, and `workflow_dispatch`, with `permissions: contents: read` and pip caching keyed on `pyproject.toml`.
- **Reason:** Continuously verifies the declared `requires-python = ">=3.11"` contract while keeping CI fast and least-privilege.
- **Rejected option:** Testing only a single Python version (could miss 3.11 incompatibilities when developing locally on 3.12).

## ADR-004: Sentinel-2 window caching and Open-Meteo rain source precedence
- **Date:** 2026-12-26
- **Decision:** Cache Sentinel-2 confluence windows locally as atomic single-band GeoTIFFs plus `manifest.json` using `Resampling.bilinear` for reflectance bands and `Resampling.nearest` for discrete `scl` masks, extracting relative orbit (`R092`/`R135`) from `s2:product_uri` when `sat:relative_orbit` is absent, and keeping strict TLS enabled (no `GDAL_HTTP_UNSAFESSL`). For Hamrin rainfall, ingest Open-Meteo Archive (`open-meteo-archive`) with precedence over Forecast `past_days` (`open-meteo-forecast`), block dates beyond `as_of_date`, and report both missing calendar dates and `null` values.
- **Reason:** Nearest-neighbor resampling prevents corrupting categorical SCL class codes; strict TLS avoids silently disabling certificate checks; archive precedence prevents operational forecast runs from overwriting ERA5 reanalysis while still bridging recent archive lag without future leakage.
- **Rejected option:** Re-downloading COGs on every run, bilinearly resampling `scl`, setting `GDAL_HTTP_UNSAFESSL=YES`, or letting Forecast API overwrite historical ERA5 records.

## ADR-005: Owner-authorised AI labeling of the T1.5 label pack (one-time override)
- **Date:** 2026-12-26
- **Decision:** The owner (Islam) explicitly overrode the AGENTS.md rule "Never create labels; only the owner labels" **for this single task only**: AI labeling of `data/label_pack`. Five independent rounds, each run by a fresh subagent with no access to other rounds or metadata, each in a different random chip order (seeds `1101, 2202, 3303, 4404, 5505`), visually inspected all 220 chip PNGs and assigned one of `invalid / normal / narrow / wide / uncertain` with a one-line visible reason (`data/label_pack/rounds/round_1.csv`..`round_5.csv`). No pixel-threshold scripts or plume-width code were used, because that is the method under test. A script merged the 5 rounds into `data/label_pack/labels_ai.csv` (`cls` = class chosen by >=4 of 5 rounds, else `uncertain`; vote counts preserved; SHA256 `4a751bac0d61a9bf531be4f75b6adb762d4a6f79538ef0e10031a7e3b3de241e`). `data/label_pack/labels.csv` was not overwritten. `_blind_key.json` was read only by script and only after `labels_ai.csv` was frozen.
- **Measured consistency & caveat:** Merged counts across 220 chips: `normal=97`, `uncertain=57` (all 57 disputed `<4/5`), `invalid=24`, `narrow=22`, `wide=20` (163/220 = 74.1% reached >=4/5 consensus; 119/220 unanimous 5/5). Inter-round agreement across the 5 independent subagents: Fleiss' kappa `0.6263` (5-class), `0.7345` (`wide` vs other), `0.8282` (`invalid` vs valid); mean pairwise exact agreement `75.1%` (mean Cohen's kappa `0.6284`). On the 20 blind duplicate pairs, raw within-round agreement was `20/20` in every round (and `20/20` merged), **but** inspection of written reasons showed this `20/20` is inflated by within-context memory (identical PNGs recognized earlier in the same 220-chip subagent session); memory-free cross-round duplicate agreement ($R_i$ on Copy A vs $R_j$ on Copy B, $i \ne j$) was `278/400` (`69.5%`). Owner review sheets of all 20 `wide` and all 57 disputed chips were generated at `data/label_pack/review_sheet_ai.md` and `data/label_pack/review_sheet_ai.csv`.
- **Mandatory status & T1.6 requirement:** These are **AI labels, not ground truth**. Never call them 100% accurate or human-verified. Every evaluation report built on them — and the main agent executing **T1.6** (label import and downstream evaluation) — **MUST** state explicitly that `labels_ai.csv` contains AI-generated consensus labels, not human-verified ground truth, and note the inter-round disagreement (`25.9%` disputed) and within-context duplicate caveat. The override applies to this task only; the "agent never labels" rule in `AGENTS.md` remains strictly in force for all other tasks.
- **Reason:** Owner's time constraint; multi-round independent visual voting surfaces genuine borderline ambiguity (`57` disputed chips) and focuses human review on all `wide` (`20`) and disputed (`57`) chips.
- **Rejected option:** A single AI pass (no inter-round variance estimate); labeling with NDWI/darkness thresholds (circular with the method under test); overwriting `labels.csv` (would clobber the owner's own future manual labels).

## ADR-006: Causal B1 rain-only definition and dual `wide` evaluation protocol (T2.1)
- **Date:** 2026-12-26
- **Decision:** Implement B1 (PRD P6 F6) strictly causally: on day `d`, compute the trailing 17-day Hamrin rainfall sum (`[d-16..d]`) and raise `b1_alert=True` if that 17-day sum reached `>= 100.0 mm` on any day in the prior 14 days (`[d-13..d]`). Cluster alerts `<= 7` days apart into episodes, classify any episode overlapping `2026-04-01..2026-04-30` as the April 2026 event episode, guard LOYO folds by excluding training scenes within `<= 7` days of test-year boundaries, and report `wide` precision/recall under both modes: (A) excluding `uncertain` and (B) treating `uncertain` as non-`wide`.
- **Reason:** Using only a 14-day sum drops below 100 mm on 5 April 2026 (`88.5 mm`) despite `204.3 mm` falling March 15–31, whereas combining the 17-day rolling sum with the 14-day persistence lookback matches PRD F6 literally, covers the April 2026 dam-release lag (`2026-03-22..2026-04-20`), stays strictly causal, and yields only 4 non-event episodes in 9 years. Dual `wide` metrics prevent inflating or hiding precision impact from the 50 disputed (`uncertain`) AI-labeled scenes.
- **Rejected option:** Non-causal centered windows (future leakage), single-mode `wide` precision hiding `uncertain` treatment, or splitting multi-day New Year episodes across LOYO folds.

## ADR-007: Static pre-2026 river polygons, `(NDWI > 0.02) | (SCL == 6)` water recovery, reach cloud-shadow check, and OmniCloudMask deferral (T2.2)
- **Date:** 2026-12-27
- **Decision:** Replace B0's rectangular `UP_SLICE`/`DN_SLICE` water sampling with static WGS84 Tigris channel corridor polygons (`UPSTREAM_WATER_POLYGON_WGS84`, `DOWNSTREAM_WATER_POLYGON_WGS84`) traced strictly from pre-2026 (`2018-2025`, `<5%` cloud) persistent water occurrence (~75–77% smaller area, zero 2026 leakage). Screen pixels using Sentinel-2 L2A `SCL` invalid classes `{0, 1, 3, 8, 9, 10, 11}` (explicitly preserving `SCL=2` Dark Area pixels so jet-black Diyala plumes are not masked), reject scenes when invalid SCL exceeds `25%` of either corridor (`SKIP_CLOUD_SCL`) or `SCL=3` cloud shadow exceeds `10%` of the surrounding `UP_SLICE`/`DN_SLICE` reach boxes (`SKIP_CLOUD_SHADOW_SCL`), and define valid in-polygon water as `((NDWI > 0.02) | (SCL == 6)) & scl_valid`. Defer `OmniCloudMask`.
- **Reason:** Diagnostic auditing revealed three critical Sentinel-2 L2A behaviors at this confluence: (1) Sen2Cor classifies up to ~35% of jet-black Diyala sewage plumes (e.g., `2019-04-04`) as `SCL=2`, so masking `SCL=2` destroys real plume pixels; (2) under heavy dust/haze + turbid black plumes (`2026-04-04`, `2026-04-05`), `NIR > Green` drives in-channel `NDWI` negative (`-0.28` on `2026-04-05`), exposing that B0's `116` downstream pixels on `2026-04-05` came entirely from an off-channel flooded pond (`rows 241..253, cols 98..115`) while `SCL=6` accurately retains `790–791` true river-channel pixels inside the static polygon; (3) Sen2Cor marks cloud shadows (`SCL=3`) on surrounding farmland (`17.7–19.6%` of `DN_SLICE` on `2019-02-01` and `2023-02-25`) while keeping shadowed river water as `SCL=6`. With these three rules, `0/6` remaining alerts on labeled `invalid` scenes have cloud cover `>= 5%` (all 6 are `0.0–0.2%` cloud summer `R135` sunglint scenes belonging to T2.3), so adding heavy PyTorch `OmniCloudMask` is unnecessary.
- **Rejected option:** `NDWI > 0.02` alone inside static polygons (dropped `2026-04-05` to `0` DN water pixels and delayed April 2026 detection to `2026-04-07`), masking `SCL=2` (erodes dark sewage plumes), ignoring surrounding-reach `SCL=3` shadows (leaves 2 cloud-shadow false alerts), or installing PyTorch/`OmniCloudMask` without remaining cloud errors.

## ADR-008: Keep SWIR16 Hedley sunglint correction with `2018-2025`-selected asymmetric SWIR guard (T2.3)
- **Date:** 2026-12-27
- **Decision:** **KEEP** clean-room Hedley et al. (2005) linear SWIR16 (`1610 nm`) sunglint regression (`method="hedley_swir"`, `GLINT_HEDLEY_MAX_SLOPE=2.0`, `GLINT_FLOOR_PERCENTILE=5.0`) combined with an asymmetric SWIR16 specular-glint safety guard (`GLINT_MAX_DELTA_SWIR=400.0` -> `SKIP_GLINT_ASYMMETRIC`) on T2.2-screened water pixels.
- **Reason:** Cap selection was performed **strictly on `2018-2025` scenes (`N=878`)** across `300 / 400 / 500 / 600 / none` before inspecting `2026`, and held-out `2026` (`N=123`) was reported once afterward (explicitly **not** raising the cap to `500`/`600` to keep `2026-04-30`):
  - **`2018-2025` selection evidence:** `cap=none` leaves `1/19` labeled `invalid` alert (`2018-07-16`, `dSWIR=+732`) and `19` non-event episodes (`2.38/yr`); `600` and `500` leave `18` episodes (`2.25/yr`, e.g., `2025-07-24` `dSWIR=+416`, `2018-08-20` `dSWIR=+410`); `300` drops only `1` more episode (`16`) while rejecting `2018-08-10` (`wide`, `dSWIR=+332`) and reducing `2018-2025` `wide` precision and recall. **`400`** achieves `0/19` labeled `invalid` alerts, `17` non-event episodes (`2.12/yr`), and the highest `2018-2025` `wide` P/R (`0.440/0.846` Mode A, `0.333/0.846` Mode B) with zero extra `2018-2025` `wide` rejections (`753/878` valid).
  - **Held-out `2026` once-only check (`N=123`):** `108` valid, `15` rejected, `1` non-event episode, `0/2` labeled `invalid` alerts (catches `2026-05-10` `dSWIR=+1195`), April 2026 first alert `2026-04-04`, **`2026-04-05` stays strong** (`dn/up=0.550`, `rz_dark=4.146`, `up_br=2128.5`, `dSWIR=-12.0`); rejects `2026-04-12` (`SKIP_CLOUD_SCL`) and `2026-04-30` (`SKIP_GLINT_ASYMMETRIC`, `dSWIR=+447.0`).
  - **Full archive (`2018-2026`, `N=1,001`):** Non-event episodes drop from `43` (`4.78/yr`, B0) and `38` (`4.22/yr`, T2.2) to `18` (`2.00/yr`, `-58.1%` vs B0, `-52.6%` vs T2.2), labeled-`invalid` alerts fall to `0/21`, and `wide` Mode A/B P/R rises to `0.516/0.842` & `0.400/0.842` (provisional ADR-005 AI labels).
  - **Physical separation:** Clear normal water (`p90 |delta_swir| = 46.2`) and 2019/April-2026 wet-season `wide` scenes (`|delta_swir| <= 50`) show minimal UP/DN SWIR16 asymmetry, whereas extreme summer `R135` directional specular glint spans `534-2174`.
- **Rejected option:** Dropping glint correction (`38` non-event episodes, `6/21` invalid alerts); raw `vis - swir16` (`swir_direct`, over-subtracts uniform haze, `59` episodes); `hedley_nir` (`34` episodes, `5/21` invalid alerts); `swir_floor` fixed gain `1.0` (`30` episodes); `cap=none` (`23` episodes, `2/21` invalid alerts); `cap=300` (rejects `2018-08-10` `wide` on `2018-2025` split); `cap=500/600` (weaker `2018-2025` precision/episodes — not selected merely to retain `2026-04-30`).

## ADR-009: Lock Gate G1 dual-baseline adoption criteria (B0 and B0-prep) before M1–M3 (T2.5/T2.6)
- **Date:** 2026-12-27
- **Decision:** Keep the original PRD P10 target against frozen `B0` (`>= 50%` fewer non-event episodes than `43` while alerting on `2026-04-05`), add the preprocessing-only baseline `B0-prep` (T2.2 + T2.3 + frozen B0 rule: `18` non-event episodes, `861` valid scenes, `16/19` `wide` detected, `0/21` labeled-`invalid` alerts), and adopt an ML model (`M1`–`M3`) over `B0-prep` at Gate G1 **only if ALL five criteria hold**:
  1. `non-event episodes <= 14`
  2. `alert on 2026-04-05`
  3. `wide detected >= 16/19`
  4. `0 alerts on labeled invalid`
  5. `valid scenes >= 861`
  If no ML model passes all five criteria, report that honestly and keep `B0-prep`. No hyperparameter, feature, or threshold tuning is permitted after inspecting April 2026 results.
- **Reason:** T2.2 + T2.3 optical preprocessing alone (`B0-prep`) already cuts non-event episodes by `-58.1%` vs frozen `B0` (`43 -> 18`), surpassing the original `>= 50%` target without ML. Requiring ML to beat `B0-prep` simultaneously on false-alarm episodes (`<= 14`), event detection (`2026-04-05`), `wide` recall (`>= 16/19`), invalid-scene safety (`0`), and coverage (`valid >= 861`) ensures any adopted model adds genuine value rather than trading recall or dropping scenes. Recorded in `PRD.md` P10 and `docs/decisions.md` before executing any T2.5 model run.
- **Rejected option:** Evaluating `M1`–`M3` only against raw `B0 (43)` (which would let an ML model that adds zero gain over `B0-prep` pass), or selecting/retuning thresholds after viewing April 2026 outcomes.
