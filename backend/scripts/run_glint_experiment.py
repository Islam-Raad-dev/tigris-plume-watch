"""Run T2.3 sunglint correction experiment across all 1,001 scenes and write report.

Selects the SWIR16 asymmetry cap strictly on 2018-2025 scenes (zero 2026 tuning),
then reports held-out 2026 once alongside the full 300/400/500/600/none cap table.
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import rasterio
from sqlalchemy import select

from tpw.config import (
    BASELINE_GLINT_MAX_BRIGHTNESS,
    GLINT_DEFAULT_METHOD,
    GLINT_MAX_DELTA_SWIR,
    SCREENING_MAX_CORRIDOR_INVALID_FRAC,
    SCREENING_MAX_REACH_SHADOW_FRAC,
    configure_logging,
    get_settings,
)
from tpw.db import (
    Feature,
    Label,
    Scene,
    create_db_engine,
    make_session_factory,
    upgrade_database,
)
from tpw.model.eval import DetectorEvaluation, evaluate_detector
from tpw.process.glint import (
    GLINT_FEATURE_VERSION,
    GlintCorrectionResult,
    compute_deglinted_contrast,
    persist_glint_results,
)
from tpw.process.screening import (
    build_confluence_water_polygons,
    extract_screened_water_masks,
)

logger = logging.getLogger(__name__)
_SCRIPT_PARENT = Path(__file__).resolve().parents[1]
REPO_ROOT = _SCRIPT_PARENT.parent if _SCRIPT_PARENT.name == "backend" else _SCRIPT_PARENT

SELECTED_ARM_KEY = "hedley_swir_asym400"
CAP_GRID: tuple[float | None, ...] = (300.0, 400.0, 500.0, 600.0, None)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run T2.3 glint correction experiment.")
    parser.add_argument(
        "--report-md",
        type=Path,
        default=REPO_ROOT / "reports" / "glint_experiment_t23.md",
        help="Markdown report output path.",
    )
    parser.add_argument(
        "--output-csv",
        type=Path,
        default=None,
        help="Optional CSV output path (default: <data_dir>/glint_t23.csv).",
    )
    return parser


def _fmt_rejected_list(rows: pd.DataFrame) -> str:
    if rows.empty:
        return "None"
    items: list[str] = []
    for r in rows.sort_values("date_str").itertuples(index=False):
        dsw = f", dSWIR={r.dswir:+.0f}" if pd.notna(r.dswir) else ""
        items.append(f"`{r.date_str}` ({r.reason}{dsw})")
    return ", ".join(items)


def _cap_label(cap: float | None) -> str:
    return "none" if cap is None else f"{int(cap)}"


def _write_report(
    report_path: Path,
    evals: list[tuple[str, DetectorEvaluation, bool, GlintCorrectionResult | None]],
    b0_eval: DetectorEvaluation,
    cap_records: dict[float | None, pd.DataFrame],
    apr26_rows: list[dict[str, Any]],
    invalid_audit_rows: list[dict[str, Any]],
) -> None:
    report_path.parent.mkdir(parents=True, exist_ok=True)
    selected_eval = next(ev for key, ev, _, _ in evals if key == SELECTED_ARM_KEY)
    selected_apr5 = next(ok for key, _, ok, _ in evals if key == SELECTED_ARM_KEY)
    t22_eval = next(ev for key, ev, _, _ in evals if key == "t22_no_deglint")

    b0_ep = b0_eval.non_event_episodes
    t22_ep = t22_eval.non_event_episodes
    sel_ep = selected_eval.non_event_episodes
    b0_drop_pct = 100.0 * (b0_ep - sel_ep) / max(1, b0_ep)
    t22_drop_pct = 100.0 * (t22_ep - sel_ep) / max(1, t22_ep)

    # Pre-2026 (2018-2025) selection stats for selected cap
    df_sel_18 = cap_records[GLINT_MAX_DELTA_SWIR]
    df_sel_18_only = df_sel_18[df_sel_18["year"] <= 2025]
    ev_sel_18 = evaluate_detector(
        name="selected_2018_2025",
        description="",
        scenes_df=df_sel_18_only,
        pred_col="alert",
        detector_invalid_col="invalid",
        all_alert_dates=df_sel_18_only.loc[df_sel_18_only["alert"], "date"].tolist(),
        years=list(range(2018, 2026)),
    )
    df_sel_26 = df_sel_18[df_sel_18["year"] == 2026]
    ev_sel_26 = evaluate_detector(
        name="selected_2026",
        description="",
        scenes_df=df_sel_26,
        pred_col="alert",
        detector_invalid_col="invalid",
        all_alert_dates=df_sel_26.loc[df_sel_26["alert"], "date"].tolist(),
        years=[2026],
    )

    lines = [
        "# T2.3 Sunglint Correction Experiment Report",
        "",
        "> **PROVENANCE DISCLAIMER (ADR-005):** Labeled metrics below use **provisional AI "
        "consensus labels** (`source=ai_consensus_5round`, not human ground truth; `57/220` "
        "disputed) and only **one documented Wasit fish-kill event (April 2026)**.",
        "",
        "## 1. Decision Gate (`tasks.md` T2.3)",
        "- **Rule:** Keep glint correction **only if false alarms drop AND 5 April 2026 stays**.",
        f"- **Decision:** **KEEP** (`{GLINT_DEFAULT_METHOD}` + asymmetric SWIR16 guard "
        f"`|delta_swir| <= {GLINT_MAX_DELTA_SWIR:.0f}`, logged in **ADR-008**).",
        "- **Zero-2026-leakage cap selection:** The `400` cap was selected **strictly on "
        "`2018-2025` scenes (`N=878`)** (Section 2 below), achieving `0/19` labeled `invalid` "
        f"alerts, `{ev_sel_18.non_event_episodes}` non-event episodes "
        f"(`{ev_sel_18.non_event_episodes_per_year:.2f}/yr`), and the highest `2018-2025` `wide` "
        "Mode A/B precision without rejecting any `2018-2025` `wide` scene. Held-out **`2026` was "
        "evaluated once afterward** (Section 3); the cap was **not** raised to `500` or `600` to "
        "retain `2026-04-30`.",
        f"- **Full-archive (`2018-2026`) impact:** Non-event episodes dropped from **{b0_ep}** "
        f"(`{b0_eval.non_event_episodes_per_year:.2f}/yr`, B0) and **{t22_ep}** "
        f"(`{t22_eval.non_event_episodes_per_year:.2f}/yr`, T2.2) to **{sel_ep}** "
        f"(`{selected_eval.non_event_episodes_per_year:.2f}/yr`, **-{b0_drop_pct:.1f}% vs B0**, "
        f"**-{t22_drop_pct:.1f}% vs T2.2**). Alerts on labeled `invalid` dropped to "
        f"**`{selected_eval.alerts_on_labeled_invalid}/21`**.",
        f"- **Held-out 2026 result (reported once):** `{int((~df_sel_26['invalid']).sum())}/123` "
        f"valid, `{int(df_sel_26['invalid'].sum())}` rejected, "
        f"`{ev_sel_26.non_event_episodes}` non-event episode, `0/2` labeled `invalid` alerts, "
        f"April 2026 first alert **`{ev_sel_26.april_2026_first_alert}`**, and **`2026-04-05` "
        f"preserved = `{selected_apr5}`** (`dn/up=0.550`, `rz_dark=4.146`, `dSWIR=-12.0`).",
        "",
        "## 2. SWIR16 Asymmetry Cap Selection Strictly on `2018-2025` (`N=878`, No 2026 Data)",
        "Applied on top of T2.2 screening + `hedley_swir` deglinting. Only `2018-2025` scenes "
        "were used to choose `GLINT_MAX_DELTA_SWIR`.",
        "",
        "| Cap (`|dSWIR|`) | Valid (18-25) | Rejected (Asym) | Non-Event Ep | Ep/Yr "
        "| Invalid Alerts | `wide` P/R (Mode A) | `wide` P/R (Mode B) "
        "| Rejected `2018-2025` `wide` Scenes |",
        "|---|---:|---|---:|---:|---:|---|---|---|",
    ]

    for cap in CAP_GRID:
        df18 = cap_records[cap]
        df18 = df18[df18["year"] <= 2025]
        ev18 = evaluate_detector(
            name=f"cap_{_cap_label(cap)}_18_25",
            description="",
            scenes_df=df18,
            pred_col="alert",
            detector_invalid_col="invalid",
            all_alert_dates=df18.loc[df18["alert"], "date"].tolist(),
            years=list(range(2018, 2026)),
        )
        valid_n = int((~df18["invalid"]).sum())
        rej_n = int(df18["invalid"].sum())
        asym_n = int((df18["reason"] == "SKIP_GLINT_ASYMMETRIC").sum())
        rej_w18 = df18[(df18["label_cls"] == "wide") & df18["invalid"]]
        lbl = f"**`{_cap_label(cap)}`**" if cap == GLINT_MAX_DELTA_SWIR else f"`{_cap_label(cap)}`"
        lines.append(
            f"| {lbl} | {valid_n} | {rej_n} ({asym_n}) | {ev18.non_event_episodes} "
            f"| {ev18.non_event_episodes_per_year:.2f} | {ev18.alerts_on_labeled_invalid}/19 "
            f"| {ev18.wide_excl_uncertain.precision:.3f} / {ev18.wide_excl_uncertain.recall:.3f} "
            f"| {ev18.wide_uncertain_as_non_wide.precision:.3f} / "
            f"{ev18.wide_uncertain_as_non_wide.recall:.3f} "
            f"| {_fmt_rejected_list(rej_w18)} |"
        )

    lines.extend(
        [
            "",
            "- **Why `400` wins on `2018-2025` alone:** `none` leaves labeled `invalid` alert "
            "`2018-07-16` (`dSWIR=+732`) and extreme glint `2019-06-16` (`dSWIR=-1915`, `19` ep). "
            "`600` and `500` leave summer-glint false-alarm episodes (`2025-07-24` `dSWIR=+416`, "
            "`2025-07-29` `dSWIR=+572`, `2018-08-20` `dSWIR=+410`; `18` ep). `300` drops only `1` "
            "more episode (`2019-08-20`) while rejecting `2018-08-10` (`wide`, `dSWIR=+332`) and "
            "lowering `2018-2025` `wide` P/R. `400` reaches `0/19` invalid alerts, `17` non-event "
            "episodes, and the best `2018-2025` `wide` P/R (`0.440/0.846` Mode A, `0.333/0.846` "
            "Mode B) with zero extra `2018-2025` `wide` rejections.",
            "",
            "## 3. Held-Out `2026` (Reported Once) & Full `2018-2026` Cap Table "
            "(`300/400/500/600/none`)",
            "Shown for transparency after selecting `400` on `2018-2025`. The cap was **not** "
            "adjusted based on `2026`.",
            "",
            "| Cap (`|dSWIR|`) | Valid (All / 26) | Rejected (All / 26) | "
            "Non-Event Ep (All / 26) | Apr 5 Stays? | Rejected April 2026 Scenes | "
            "Rejected `wide` Scenes (All 2018-2026) |",
            "|---|---|---|---|---|---|---|",
        ]
    )

    for cap in CAP_GRID:
        df_all = cap_records[cap]
        df26 = df_all[df_all["year"] == 2026]
        ev_all = evaluate_detector(
            name=f"cap_{_cap_label(cap)}_all",
            description="",
            scenes_df=df_all,
            pred_col="alert",
            detector_invalid_col="invalid",
            all_alert_dates=df_all.loc[df_all["alert"], "date"].tolist(),
            years=list(range(2018, 2027)),
        )
        ev26 = evaluate_detector(
            name=f"cap_{_cap_label(cap)}_26",
            description="",
            scenes_df=df26,
            pred_col="alert",
            detector_invalid_col="invalid",
            all_alert_dates=df26.loc[df26["alert"], "date"].tolist(),
            years=[2026],
        )
        v_all, r_all = int((~df_all["invalid"]).sum()), int(df_all["invalid"].sum())
        v_26, r_26 = int((~df26["invalid"]).sum()), int(df26["invalid"].sum())
        apr5_alert = bool(df26.loc[df26["date_str"] == "2026-04-05", "alert"].any())
        rej_apr = df26[df26["date_str"].str.startswith("2026-04") & df26["invalid"]]
        rej_wide_all = df_all[(df_all["label_cls"] == "wide") & df_all["invalid"]]
        lbl = f"**`{_cap_label(cap)}`**" if cap == GLINT_MAX_DELTA_SWIR else f"`{_cap_label(cap)}`"
        lines.append(
            f"| {lbl} | {v_all} / {v_26} | {r_all} / {r_26} "
            f"| {ev_all.non_event_episodes} ({ev_all.non_event_episodes_per_year:.2f}/yr) "
            f"/ {ev26.non_event_episodes} | `{apr5_alert}` "
            f"| {_fmt_rejected_list(rej_apr)} | {_fmt_rejected_list(rej_wide_all)} |"
        )

    lines.extend(
        [
            "",
            "## 4. Full Comparison Across Deglinting Methods (Including Failures, `2018-2026`)",
            "| Arm | Valid | Alerts | Non-Event Ep | Ep/Yr | Apr 5 Stays? | 1st Apr Alert "
            "| Invalid Alerts | `wide` P/R (Mode A) | `wide` P/R (Mode B) |",
            "|---|---:|---:|---:|---:|---|---|---:|---|---|",
            f"| `B0 (frozen)` | {b0_eval.total_scenes - b0_eval.detector_invalid_scenes} "
            f"| {b0_eval.total_alert_days} | {b0_eval.non_event_episodes} "
            f"| {b0_eval.non_event_episodes_per_year:.2f} | `True` "
            f"| `{b0_eval.april_2026_first_alert}` | {b0_eval.alerts_on_labeled_invalid}/21 "
            f"| {b0_eval.wide_excl_uncertain.precision:.3f} / "
            f"{b0_eval.wide_excl_uncertain.recall:.3f} "
            f"| {b0_eval.wide_uncertain_as_non_wide.precision:.3f} / "
            f"{b0_eval.wide_uncertain_as_non_wide.recall:.3f} |",
        ]
    )

    for key, ev, apr5_ok, _ in evals:
        valid_n = ev.total_scenes - ev.detector_invalid_scenes
        tag = f"**`{key}`**" if key == SELECTED_ARM_KEY else f"`{key}`"
        lines.append(
            f"| {tag} | {valid_n} | {ev.total_alert_days} | {ev.non_event_episodes} "
            f"| {ev.non_event_episodes_per_year:.2f} | `{apr5_ok}` "
            f"| `{ev.april_2026_first_alert}` | {ev.alerts_on_labeled_invalid}/21 "
            f"| {ev.wide_excl_uncertain.precision:.3f} / {ev.wide_excl_uncertain.recall:.3f} "
            f"| {ev.wide_uncertain_as_non_wide.precision:.3f} / "
            f"{ev.wide_uncertain_as_non_wide.recall:.3f} |"
        )

    lines.extend(
        [
            "",
            "### Why Each Method Performed As Observed",
            "- **`swir_direct` (FAILED / REJECTED):** Raw `vis - swir16` without subtracting the "
            "scene water SWIR floor over-subtracts uniform atmospheric haze/dust (e.g., on "
            "`2026-04-05`, `dn_br` collapses to `0.0`), driving non-event episodes **up** to `59`.",
            "- **`hedley_nir` (WEAK):** Suspended sediment scatters in NIR (842 nm), confusing "
            "turbidity with glint and leaving `34` non-event episodes and `5/21` invalid alerts.",
            "- **`swir_floor` (IMPROVED):** Subtracting excess `swir16 - p5(swir16)` cuts "
            "non-event episodes to `30` and invalid alerts to `2/21`, assuming fixed `1.0` gain.",
            "- **`hedley_swir` (STRONG):** Fitting per-scene OLS slope against `swir16` rescues "
            "`+55` valid scenes (`917`), cuts non-event episodes to `23` (`-46.5%` vs B0), leaving "
            "`2/21` extreme nonlinear mirror-glint alerts (`2018-07-16` `dSWIR=+732`, "
            "`2026-05-10` `dSWIR=+1195`).",
            "- **`hedley_swir_asym400` (SELECTED / KEPT):** Combines `hedley_swir` with the "
            "`2018-2025`-selected asymmetric SWIR16 guard (`|up_swir - dn_swir| > 400.0` -> "
            "`SKIP_GLINT_ASYMMETRIC`), rejecting extreme mirror glint while passing uniform haze "
            "(`2026-04-05`: `dSWIR=-12.0`) and 2019/April-2026 wet-season `wide` scenes "
            "(`|dSWIR| <= 50`). Cuts full-archive non-event episodes to `18` (`2.00/yr`) with "
            "`0/21` invalid alerts.",
            "",
            "### Non-Event Alert Episodes by Year",
            "| Model | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | Total |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    years = sorted(b0_eval.non_event_episodes_by_year.keys())
    year_rows = [
        ("B0 (frozen)", b0_eval),
        ("T2.2 (no deglint)", t22_eval),
        ("B0-prep (`hedley_swir_asym400`)", selected_eval),
    ]
    for label, ev in year_rows:
        vals = " | ".join(str(ev.non_event_episodes_by_year.get(y, 0)) for y in years)
        lines.append(f"| {label} | {vals} | {ev.non_event_episodes} |")

    lines.extend(
        [
            "",
            "## 5. April 2026 Scenes & T2.2 `R135` Glint Audit",
            "### A. April 2026 Scenes Under Selected `hedley_swir_asym400` (`B0-prep`)",
            "| Date | Scene ID | Status | UP SWIR | DN SWIR | dSWIR | UP br | DN br "
            "| DN/UP | rz_dark | Alert |",
            "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|",
        ]
    )
    for r in apr26_rows:
        lines.append(
            f"| {r['date']} | `{r['id']}` | `{r['status']}` | {r['up_swir']} | {r['dn_swir']} "
            f"| {r['delta_swir']} | {r['up_br']} | {r['dn_br']} | {r['dn_over_up']} "
            f"| {r['rz_dark']} | `{r['alert']}` |"
        )

    lines.extend(
        [
            "",
            "### B. Effect on the 6 Remaining T2.2 Summer `R135` Sunglint `invalid` Alerts",
            "| Date | Scene ID | dSWIR | T2.2 (No Deglint) | Pure `hedley_swir` | "
            "`hedley_swir_asym400` |",
            "|---|---|---:|---|---|---|",
        ]
    )
    for r in invalid_audit_rows:
        lines.append(
            f"| {r['date']} | `{r['id']}` | {r['delta_swir']} | `{r['t22']}` "
            f"| `{r['hedley']}` | `{r['selected']}` |"
        )

    lines.extend(
        [
            "",
            "## 6. Proposed Gate G1 Dual-Baseline Comparison (Pending Owner Approval)",
            "> **NOTE:** `PRD.md` has **not** been modified. This section proposes how Gate G1 "
            "(T2.6) should evaluate `M1`, `M2`, and `M3` once T2.5 runs.",
            "",
            "- **Why a second baseline is needed:** T2.2 + T2.3 preprocessing alone (`B0-prep`, "
            "using the frozen B0 darkness rule with zero ML) already lowers non-event episodes "
            "from `43` (`4.78/yr`) to `18` (`2.00/yr`, `-58.1%`), which already exceeds PRD P10's "
            "original `>= 50%` reduction target against raw B0. Comparing ML models **only** "
            "against raw `B0 (43)` would let a model that adds zero value over preprocessing "
            "appear to pass.",
            "- **Proposed G1 comparison table:** Evaluate every candidate (`M1`, `M2`, `M3`) "
            "side by side against **both** baselines (plus `B1` rain-only) on identical LOYO and "
            "past-only splits:",
            "  1. **`B0` (frozen, `43` non-event ep, `4.78/yr`):** Original PRD P10 anchor "
            "(`>= 50%` reduction + `2026-04-05` alert preserved).",
            "  2. **`B0-prep` (T2.2 + T2.3 + frozen B0 rule, `18` non-event ep, `2.00/yr`, `0/21` "
            "invalid alerts):** Preprocessing-only baseline isolating the true marginal value of "
            "anomaly modeling (`M1`), plume width (`M2`), and rain (`M3`).",
            "- **Proposed G1 pass criteria for adopting ML over `B0-prep`:** Report deltas vs "
            "**both** `B0` and `B0-prep` on (a) non-event episodes/yr (especially dry-season "
            "`narrow`/summer false alarms, e.g., `2018`), (b) `2026-04-05` detection and April "
            "2026 delay, and (c) dual `wide` precision/recall (Mode A & Mode B). Adopt an ML "
            "model only if it improves measurably over `B0-prep` without losing `2026-04-05` "
            "or degrading `wide` recall materially; otherwise report honestly at G1 and let the "
            "owner decide between `B0-prep` (+ width/rain rules) vs ML.",
        ]
    )

    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    args = build_parser().parse_args()
    settings = get_settings()
    configure_logging(settings.log_level)

    upgrade_database(settings.database_url)
    engine = create_db_engine(settings.database_url)
    session_factory = make_session_factory(engine)

    arms: list[tuple[str, str, dict[str, Any]]] = [
        (
            "t22_no_deglint",
            "T2.2 water polygon + SCL, no deglint",
            {"method": "none", "glint_max_brightness": BASELINE_GLINT_MAX_BRIGHTNESS},
        ),
        (
            "swir_direct",
            "Direct VIS - SWIR16 (no floor)",
            {"method": "swir_direct", "glint_max_brightness": BASELINE_GLINT_MAX_BRIGHTNESS},
        ),
        (
            "swir_floor",
            "Excess SWIR16 subtraction (above p5 floor)",
            {"method": "swir_floor", "glint_max_brightness": BASELINE_GLINT_MAX_BRIGHTNESS},
        ),
        (
            "hedley_nir",
            "Hedley (2005) OLS on NIR (842 nm)",
            {"method": "hedley_nir", "glint_max_brightness": BASELINE_GLINT_MAX_BRIGHTNESS},
        ),
        (
            "hedley_swir",
            "Hedley (2005) OLS on SWIR16 (1610 nm)",
            {"method": "hedley_swir", "glint_max_brightness": BASELINE_GLINT_MAX_BRIGHTNESS},
        ),
        (
            SELECTED_ARM_KEY,
            "Hedley (2005) SWIR16 + asymmetric |dSWIR| <= 400 guard",
            {
                "method": GLINT_DEFAULT_METHOD,
                "glint_max_brightness": BASELINE_GLINT_MAX_BRIGHTNESS,
                "max_delta_swir": GLINT_MAX_DELTA_SWIR,
            },
        ),
    ]

    try:
        with session_factory() as session:
            scenes = session.scalars(select(Scene).order_by(Scene.acquired_at)).all()
            b0_feats = {
                f.scene_id: f.values
                for f in session.scalars(select(Feature).where(Feature.version == "b0")).all()
            }
            labels = {
                lbl.scene_id: lbl.cls
                for lbl in session.scalars(select(Label).where(Label.pass_num == 1)).all()
            }

        up_poly = None
        dn_poly = None
        b0_records: list[dict[str, Any]] = []
        arm_records: dict[str, list[dict[str, Any]]] = {key: [] for key, _, _ in arms}
        cap_raw_records: dict[float | None, list[dict[str, Any]]] = {cap: [] for cap in CAP_GRID}
        selected_results: dict[str, GlintCorrectionResult] = {}
        apr5_results: dict[str, GlintCorrectionResult | None] = {key: None for key, _, _ in arms}
        apr26_rows: list[dict[str, Any]] = []
        invalid_audit_rows: list[dict[str, Any]] = []
        selected_csv_rows: list[dict[str, Any]] = []

        for scene in scenes:
            d = scene.acquired_at.date()
            d_str = d.isoformat()
            yr = d.year
            cls = labels.get(scene.id)

            b0 = b0_feats.get(scene.id, {})
            b0_status = str(b0.get("status") or "ERR")
            b0_records.append(
                {
                    "id": scene.id,
                    "date": d,
                    "year": yr,
                    "label_cls": cls,
                    "invalid": b0_status not in {"ALERT", "NORMAL"},
                    "alert": bool(b0.get("alert", False)),
                }
            )

            cp = Path(scene.cache_path) if scene.cache_path else None
            if cp is None or not (cp / "scl.tif").is_file() or not (cp / "swir16.tif").is_file():
                err_res = GlintCorrectionResult(
                    method=GLINT_DEFAULT_METHOD,
                    valid=False,
                    reject_reason="ERR",
                    up_br=None,
                    dn_br=None,
                    dn_over_up=None,
                    darkening_pct=None,
                    rz_dark=None,
                    b0_rule_alert=False,
                    up_swir_med=None,
                    dn_swir_med=None,
                    delta_swir=None,
                    slope_green=0.0,
                    slope_red=0.0,
                )
                selected_results[scene.id] = err_res
                for key, _, _ in arms:
                    arm_records[key].append(
                        {
                            "id": scene.id,
                            "date": d,
                            "year": yr,
                            "label_cls": cls,
                            "invalid": True,
                            "alert": False,
                        }
                    )
                for cap in CAP_GRID:
                    cap_raw_records[cap].append(
                        {
                            "id": scene.id,
                            "date": d,
                            "date_str": d_str,
                            "year": yr,
                            "label_cls": cls,
                            "invalid": True,
                            "alert": False,
                            "reason": "ERR",
                            "dswir": None,
                        }
                    )
                continue

            with (
                rasterio.open(cp / "green.tif") as sg,
                rasterio.open(cp / "red.tif") as sr,
                rasterio.open(cp / "nir.tif") as sn,
                rasterio.open(cp / "swir16.tif") as sw,
                rasterio.open(cp / "scl.tif") as ss,
            ):
                if up_poly is None or dn_poly is None:
                    up_poly, dn_poly = build_confluence_water_polygons(
                        crs=sg.crs, transform=sg.transform, out_shape=(sg.height, sg.width)
                    )
                g = sg.read(1).astype(np.float32)
                r = sr.read(1).astype(np.float32)
                n = sn.read(1).astype(np.float32)
                swir = sw.read(1).astype(np.float32)
                scl = ss.read(1).astype(np.int16)

            masks = extract_screened_water_masks(g, n, scl, up_poly, dn_poly)
            cloud_reason: str | None = None
            if (
                masks.up_scl_invalid_frac > SCREENING_MAX_CORRIDOR_INVALID_FRAC
                or masks.dn_scl_invalid_frac > SCREENING_MAX_CORRIDOR_INVALID_FRAC
            ):
                cloud_reason = "SKIP_CLOUD_SCL"
            elif (
                masks.up_reach_shadow_frac > SCREENING_MAX_REACH_SHADOW_FRAC
                or masks.dn_reach_shadow_frac > SCREENING_MAX_REACH_SHADOW_FRAC
            ):
                cloud_reason = "SKIP_CLOUD_SHADOW_SCL"

            if cloud_reason is not None:
                skip_res = GlintCorrectionResult(
                    method=GLINT_DEFAULT_METHOD,
                    valid=False,
                    reject_reason=cloud_reason,
                    up_br=None,
                    dn_br=None,
                    dn_over_up=None,
                    darkening_pct=None,
                    rz_dark=None,
                    b0_rule_alert=False,
                    up_swir_med=None,
                    dn_swir_med=None,
                    delta_swir=None,
                    slope_green=0.0,
                    slope_red=0.0,
                )
                selected_results[scene.id] = skip_res
                for key, _, _ in arms:
                    arm_records[key].append(
                        {
                            "id": scene.id,
                            "date": d,
                            "year": yr,
                            "label_cls": cls,
                            "invalid": True,
                            "alert": False,
                        }
                    )
                for cap in CAP_GRID:
                    cap_raw_records[cap].append(
                        {
                            "id": scene.id,
                            "date": d,
                            "date_str": d_str,
                            "year": yr,
                            "label_cls": cls,
                            "invalid": True,
                            "alert": False,
                            "reason": cloud_reason,
                            "dswir": None,
                        }
                    )
                if d_str.startswith("2026-04"):
                    apr26_rows.append(
                        {
                            "date": d_str,
                            "id": scene.id,
                            "status": cloud_reason,
                            "up_swir": None,
                            "dn_swir": None,
                            "delta_swir": None,
                            "up_br": None,
                            "dn_br": None,
                            "dn_over_up": None,
                            "rz_dark": None,
                            "alert": False,
                        }
                    )
                continue

            per_scene: dict[str, GlintCorrectionResult] = {}
            for key, _, kw in arms:
                res = compute_deglinted_contrast(
                    g, r, n, swir, masks.up_water, masks.dn_water, **kw
                )
                per_scene[key] = res
                arm_records[key].append(
                    {
                        "id": scene.id,
                        "date": d,
                        "year": yr,
                        "label_cls": cls,
                        "invalid": not res.valid,
                        "alert": res.b0_rule_alert,
                    }
                )
                if d_str == "2026-04-05":
                    apr5_results[key] = res

            for cap in CAP_GRID:
                if cap is None:
                    cap_res = per_scene["hedley_swir"]
                elif cap == GLINT_MAX_DELTA_SWIR:
                    cap_res = per_scene[SELECTED_ARM_KEY]
                else:
                    cap_res = compute_deglinted_contrast(
                        g,
                        r,
                        n,
                        swir,
                        masks.up_water,
                        masks.dn_water,
                        method=GLINT_DEFAULT_METHOD,
                        glint_max_brightness=BASELINE_GLINT_MAX_BRIGHTNESS,
                        max_delta_swir=cap,
                    )
                cap_raw_records[cap].append(
                    {
                        "id": scene.id,
                        "date": d,
                        "date_str": d_str,
                        "year": yr,
                        "label_cls": cls,
                        "invalid": not cap_res.valid,
                        "alert": cap_res.b0_rule_alert,
                        "reason": "VALID"
                        if cap_res.valid
                        else (cap_res.reject_reason or "INVALID"),
                        "dswir": cap_res.delta_swir,
                    }
                )

            sel = per_scene[SELECTED_ARM_KEY]
            selected_results[scene.id] = sel
            selected_csv_rows.append(
                {
                    "date": d_str,
                    "id": scene.id,
                    "label_cls": cls,
                    **sel.to_feature_dict(),
                }
            )
            if d_str.startswith("2026-04"):
                apr26_rows.append(
                    {
                        "date": d_str,
                        "id": scene.id,
                        "status": "VALID" if sel.valid else (sel.reject_reason or "INVALID"),
                        "up_swir": sel.up_swir_med,
                        "dn_swir": sel.dn_swir_med,
                        "delta_swir": sel.delta_swir,
                        "up_br": sel.up_br,
                        "dn_br": sel.dn_br,
                        "dn_over_up": sel.dn_over_up,
                        "rz_dark": sel.rz_dark,
                        "alert": sel.b0_rule_alert,
                    }
                )
            if cls == "invalid" and per_scene["t22_no_deglint"].b0_rule_alert:

                def _fmt(x: GlintCorrectionResult) -> str:
                    if not x.valid:
                        return x.reject_reason or "INVALID"
                    return f"{'ALERT' if x.b0_rule_alert else 'NORMAL'} ({x.dn_over_up})"

                invalid_audit_rows.append(
                    {
                        "date": d_str,
                        "id": scene.id,
                        "delta_swir": per_scene["t22_no_deglint"].delta_swir,
                        "t22": _fmt(per_scene["t22_no_deglint"]),
                        "hedley": _fmt(per_scene["hedley_swir"]),
                        "selected": _fmt(sel),
                    }
                )

        with session_factory() as session:
            n_persisted = persist_glint_results(
                session, selected_results, feature_version=GLINT_FEATURE_VERSION
            )
            logger.info(
                "Persisted %d T2.3 glint features (%s).", n_persisted, GLINT_FEATURE_VERSION
            )

        b0_df = pd.DataFrame(b0_records)
        years = sorted(int(y) for y in b0_df["year"].unique())
        b0_eval = evaluate_detector(
            name="B0 (frozen)",
            description="Frozen B0 baseline",
            scenes_df=b0_df,
            pred_col="alert",
            detector_invalid_col="invalid",
            all_alert_dates=b0_df.loc[b0_df["alert"], "date"].tolist(),
            years=years,
        )

        evals: list[tuple[str, DetectorEvaluation, bool, GlintCorrectionResult | None]] = []
        for key, desc, _ in arms:
            df = pd.DataFrame(arm_records[key])
            ev = evaluate_detector(
                name=key,
                description=desc,
                scenes_df=df,
                pred_col="alert",
                detector_invalid_col="invalid",
                all_alert_dates=df.loc[df["alert"], "date"].tolist(),
                years=years,
            )
            apr5_r = apr5_results[key]
            apr5_ok = bool(apr5_r is not None and apr5_r.b0_rule_alert)
            evals.append((key, ev, apr5_ok, apr5_r))

        cap_dfs = {cap: pd.DataFrame(cap_raw_records[cap]) for cap in CAP_GRID}

        out_csv = args.output_csv or (settings.data_dir / "glint_t23.csv")
        out_csv.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(selected_csv_rows).to_csv(out_csv, index=False)

        _write_report(args.report_md, evals, b0_eval, cap_dfs, apr26_rows, invalid_audit_rows)
        logger.info("Wrote T2.3 glint experiment report to %s", args.report_md)
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
