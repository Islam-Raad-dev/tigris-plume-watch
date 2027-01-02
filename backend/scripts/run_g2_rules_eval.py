"""T3.1 Gate G2 evaluation: F6 rain flag, F7 states, width threshold, and F8/F9 previews.

Strict anti-leakage contract:
- `CHECK_NOW_MIN_PLUME_WIDTH` (0.50) was locked strictly from `2018-2025` M1 LOYO + physical
  half-river boundary before inspecting any 2026 state outcomes (zero 2026 tuning).
- April 2026 scenes and daily states use strictly causal past-only M1 replay (`date < d`)
  and strictly causal F6 rain flags (`date <= d`).
- Evaluates BOTH Gate G2 options (ungated vs rain-gated image alerts) for adopted M1
  (with and without width requirement) and M3, and writes `reports/g2_rules_evaluation.md`.
"""

from __future__ import annotations

import argparse
import logging
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from tpw.config import (
    CHECK_NOW_MIN_PLUME_WIDTH,
    EVAL_EPISODE_GAP_DAYS,
    EVAL_EVENT_END_DATE,
    EVAL_EVENT_START_DATE,
    EVAL_TARGET_FIRST_ALERT_DATE,
    RAIN_MAX_STALE_DAYS,
    RAIN_MIN_VALID_FRACTION,
    RAIN_ROLLING_WINDOW_DAYS,
    RAIN_TRIGGER_LOOKBACK_DAYS,
    RAIN_TRIGGER_THRESHOLD_MM,
    STALE_AFTER_DAYS,
    configure_logging,
    get_settings,
)
from tpw.db import (
    Feature,
    Label,
    RainDay,
    Scene,
    create_db_engine,
    make_session_factory,
    upgrade_database,
    utc_now,
)
from tpw.model.detector import (
    DEFAULT_MODEL_SPECS,
    evaluate_model_loyo,
    evaluate_model_past_only_replay,
)
from tpw.model.eval import (
    DetectorEvaluation,
    cluster_alert_episodes,
    compute_rain_b1_series,
    evaluate_detector,
)
from tpw.process.features import FEATURE_VERSION_F3
from tpw.rules import (
    OpticalObservation,
    assess_risk_state,
    evaluate_rain_flag,
    render_arabic_advisory,
)

logger = logging.getLogger(__name__)
_SCRIPT_PARENT = Path(__file__).resolve().parents[1]
REPO_ROOT = _SCRIPT_PARENT.parent if _SCRIPT_PARENT.name == "backend" else _SCRIPT_PARENT

WIDTH_SWEEP_2018_2025: tuple[float, ...] = (
    0.00,
    0.25,
    0.30,
    0.35,
    0.40,
    0.45,
    0.50,
    0.55,
    0.60,
    0.65,
    0.70,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run T3.1 Gate G2 evaluation (rain-gated vs ungated & April 2026 states)."
    )
    parser.add_argument(
        "--report-md",
        type=Path,
        default=REPO_ROOT / "reports" / "g2_rules_evaluation.md",
        help="Output markdown report path (default: reports/g2_rules_evaluation.md).",
    )
    return parser


def _load_data(
    session: Session,
) -> tuple[pd.DataFrame, pd.DataFrame, list[tuple[date, float | None]]]:
    scenes = session.scalars(select(Scene).order_by(Scene.acquired_at)).all()
    f3_map = {
        f.scene_id: f.values
        for f in session.scalars(
            select(Feature).where(Feature.version == FEATURE_VERSION_F3)
        ).all()
    }
    labels_map = {
        lbl.scene_id: lbl.cls
        for lbl in session.scalars(select(Label).where(Label.pass_num == 1)).all()
    }
    rain_rows = session.scalars(select(RainDay).order_by(RainDay.date)).all()
    rain_records: list[tuple[date, float | None]] = [(r.date, r.mm) for r in rain_rows]
    rain_b1 = compute_rain_b1_series(
        pd.DataFrame([{"date": r.date, "mm": r.mm} for r in rain_rows])
    )
    b1_lookup = {
        row["date"]: (
            bool(row["b1_alert"]),
            float(row["rain_sum_17d"]),
            float(row["rain_peak_17d_in_prior_14d"]),
        )
        for _, row in rain_b1.iterrows()
    }

    records: list[dict[str, Any]] = []
    for sc in scenes:
        sc_date = sc.acquired_at.date()
        f3 = f3_map.get(sc.id)
        if f3 is None:
            raise RuntimeError(f"Missing {FEATURE_VERSION_F3} feature for {sc.id}")
        b1_active, sum17, peak14 = b1_lookup.get(sc_date, (False, 0.0, 0.0))
        row = dict(f3)
        row["id"] = sc.id
        row["acquired_at"] = sc.acquired_at
        row["date"] = sc_date
        row["year"] = sc_date.year
        row["valid"] = bool(f3.get("valid", False))
        row["invalid"] = not row["valid"]
        row["reject_reason"] = f3.get("reject_reason")
        row["label_cls"] = labels_map.get(sc.id)
        row["b1_alert"] = b1_active
        row["rain_sum_17d_live"] = sum17
        row["rain_peak_17d_in_prior_14d"] = peak14
        records.append(row)

    return pd.DataFrame(records), rain_b1, rain_records


def _eval_mask(
    name: str,
    description: str,
    base_df: pd.DataFrame,
    mask: pd.Series,
) -> tuple[DetectorEvaluation, bool]:
    tmp = base_df.copy()
    tmp["pred"] = mask.astype(bool)
    years = tuple(sorted(int(y) for y in tmp["year"].unique()))
    ev = evaluate_detector(
        name=name,
        description=description,
        scenes_df=tmp,
        pred_col="pred",
        detector_invalid_col="invalid",
        all_alert_dates=tmp.loc[tmp["pred"], "date"].tolist(),
        years=years,
    )
    apr5 = tmp[tmp["date"] == EVAL_TARGET_FIRST_ALERT_DATE]
    apr5_hit = bool(apr5["pred"].any()) if not apr5.empty else False
    return ev, apr5_hit


def _build_observation_from_row(
    row: pd.Series,
    *,
    is_anomalous: bool,
    score: float | None,
) -> OpticalObservation:
    pw_raw = row.get("plume_width_fraction")
    pw_val = None if pd.isna(pw_raw) else float(pw_raw)
    dn_raw = row.get("dn_over_up")
    dn_val = None if pd.isna(dn_raw) else float(dn_raw)
    ndti_raw = row.get("ndti_shift")
    ndti_val = None if pd.isna(ndti_raw) else float(ndti_raw)
    rej_raw = row.get("reject_reason")
    rej_val = None if pd.isna(rej_raw) else str(rej_raw)
    return OpticalObservation(
        scene_id=str(row["id"]),
        acquired_at=row["acquired_at"],
        valid=bool(row["valid"]),
        reject_reason=rej_val,
        is_anomalous=is_anomalous,
        anomaly_score=score,
        plume_width_fraction=pw_val,
        dn_over_up=dn_val,
        ndti_shift=ndti_val,
    )


def _format_report(
    *,
    width_sweep_rows: list[dict[str, Any]],
    gate_g2_full_rows: list[dict[str, Any]],
    gate_g2_pre2026_rows: list[dict[str, Any]],
    gate_g2_2026_rows: list[dict[str, Any]],
    april_scene_rows: list[dict[str, Any]],
    april_daily_rows: list[dict[str, Any]],
    rain_episodes: list[dict[str, Any]],
    advisory_previews: list[tuple[str, str]],
) -> str:
    now_iso = utc_now().isoformat()
    opt_a = gate_g2_full_rows[0]
    opt_b = gate_g2_full_rows[1]
    ref_nw = gate_g2_full_rows[2]
    m3_un = gate_g2_full_rows[4]
    m3_rg = gate_g2_full_rows[5]

    opt_a_apr_dates = [
        r["date"]
        for r in april_scene_rows
        if r["valid_str"] == "VALID" and r["state_a"] == "CHECK_NOW"
    ]
    opt_b_apr_dates = [
        r["date"]
        for r in april_scene_rows
        if r["valid_str"] == "VALID" and r["state_b"] == "CHECK_NOW"
    ]
    nw_apr_dates = [
        r["date"]
        for r in april_scene_rows
        if r["valid_str"] == "VALID" and r["state_nowidth"] == "CHECK_NOW"
    ]
    dropped_by_width = sorted(set(nw_apr_dates) - set(opt_a_apr_dates))
    dropped_by_rain = sorted(set(opt_a_apr_dates) - set(opt_b_apr_dates))

    w0 = next(r for r in width_sweep_rows if abs(r["thr"] - 0.0) < 1e-9)
    wsel = next(r for r in width_sweep_rows if abs(r["thr"] - CHECK_NOW_MIN_PLUME_WIDTH) < 1e-9)

    hdr_w = (
        "| `min_plume_width` | Alerts (`18-25`) | Periods (`18-25`) | `wide` (`18-25`) "
        "| `narrow` | `uncertain` | Mode A P/R | Mode B P/R | Dropped `18-25` `wide` |"
    )
    hdr_g2 = (
        "| Configuration | Gate G2 Mode | Alerts | Non-Apr26 Ep | Ep/Yr | Apr 5 (LOYO/PO) "
        "| Apr 2026 Valid `CHECK_NOW` | `wide` | Mode A P/R | Mode B P/R | Invalid |"
    )
    hdr_sp = (
        "| Configuration | Strictly `18-25` LOYO (Alerts/Ep) | `18-25` `wide` "
        "| `18-25` Mode A P/R | `2026` Fold (Alerts/Non-Apr Ep) | `2026` `wide` "
        "| `2026` Mode A P/R |"
    )
    hdr_apr = (
        "| Date | Scene ID | AI Class | Valid/Reject | M1 (PO) | Width | Rain (`17d_14d`) "
        "| Scene Optical Action | Daily State Opt A (Ungated `>=0.50`) "
        "| Daily State Opt B (Rain-Gated) | No Width (`>=0.00`) |"
    )

    lines: list[str] = [
        "# T3.1 Rules & Gate G2 Evaluation Report (F6-F9)",
        "",
        (
            "> **PROVENANCE DISCLAIMER (ADR-005):** Precision, recall, and `wide`/`invalid` "
            "counts below use **provisional 5-round AI consensus labels** "
            "(`source=ai_consensus_5round`, not human ground truth; `57/220` disputed)."
        ),
        "",
        (
            "> **SINGLE-EVENT LIMITATION (PRD P10):** Only **one documented Wasit mass fish-kill "
            "event (April 2026)** exists. Alert periods outside April 2026 are **not proven "
            "false** (for example, Winter-Spring 2019 scenes are consistent with heavy rain and "
            "regional/weekly reports, though not verified per scene)."
        ),
        "",
        f"- **Generated (UTC):** `{now_iso}`",
        (
            "- **Adopted anomaly model (Gate G1, ADR-011):** `M1` (directional "
            "`IsolationForest` on `darkening_pos`, `seasonal_darkening_pos`, `ndti_shift_pos`, "
            "`rz_train >= 1.5` guard)."
        ),
        (
            f"- **Locked `CHECK_NOW` plume-width threshold (2018-2025 only):** "
            f"`CHECK_NOW_MIN_PLUME_WIDTH = {CHECK_NOW_MIN_PLUME_WIDTH:.2f}` (zero 2026 tuning)."
        ),
        (
            f"- **Provisional rain flag (PRD F6):** `{RAIN_ROLLING_WINDOW_DAYS}`-day rolling "
            f"Hamrin sum `>= {RAIN_TRIGGER_THRESHOLD_MM:.1f} mm` at any point in the prior "
            f"`{RAIN_TRIGGER_LOOKBACK_DAYS}` days."
        ),
        (
            f"- **Stale image threshold (PRD F7):** `{STALE_AFTER_DAYS}` days "
            "(`image_age_days >= 7` or no valid image -> `STALE`, never shown as safe)."
        ),
        (
            f"- **Rain data availability rule (ADR-013):** requires `>="
            f"{RAIN_MIN_VALID_FRACTION * 100:.0f}%` non-null days in BOTH the full 30-day "
            f"span (`>=24/30`) and trailing 17-day window (`>=14/17`) AND newest non-null "
            f"record within `<={RAIN_MAX_STALE_DAYS}` days; an already-triggered rain flag "
            "stays active regardless."
        ),
        (
            "- **Gate G2 & F8 status:** **APPROVED BY OWNER** — Gate G2 Option A (ungated "
            "image alerts, rain = `WATCH`; ADR-013) + PRD F8 Arabic templates & `>=80% / <=2d` "
            "rain-availability rule (ADR-014)."
        ),
        "",
        "## 1. Plume-Width Threshold Risk & Strictly `2018-2025` Selection (Zero 2026 Tuning)",
        (
            "**Risk noted before coding state rules:** Requiring cross-river plume width (`F4`) "
            "for `CHECK_NOW` (PRD F7) can downgrade genuine moderate-contrast or partially-mixed "
            "wide plumes whose pixel darkening sits near or above T2.4's `0.75` pixel cutoff "
            "(already observed on `2018-2025` with low-contrast `2019-04-04` at `pw=0.0417`) "
            "and could drop April 2026 alerts if set too high. The threshold was therefore "
            "locked **strictly on `2018-2025` `M1` LOYO alerts (`K=30`, zero 2026 data)** "
            "before evaluating any 2026 scene:"
        ),
        "",
        hdr_w,
        "|---:|---:|---:|---|---:|---:|---|---|---|",
    ]
    for r in width_sweep_rows:
        mark = "**" if abs(r["thr"] - CHECK_NOW_MIN_PLUME_WIDTH) < 1e-9 else ""
        lines.append(
            f"| {mark}`{r['thr']:.2f}`{mark} | {r['alerts']} | {r['ep']} | {r['wide']} | "
            f"{r['narrow']} | {r['uncertain']} | {r['pa']:.3f} / {r['ra']:.3f} | "
            f"{r['pb']:.3f} / {r['rb']:.3f} | {r['dropped']} |"
        )

    lines.extend(
        [
            "",
            (
                f"- **Why `{CHECK_NOW_MIN_PLUME_WIDTH:.2f}` was selected on `2018-2025`:** "
                "(1) Geometrically matches PRD P5 (`wide` = dark across most of the river, "
                "`>= 50%` of downstream width rather than one bank); "
                f"(2) reduces `2018-2025` alerts from `{w0['alerts']}` to `{wsel['alerts']}` "
                f"and alert periods from `{w0['ep']}` to `{wsel['ep']}` (`narrow` "
                f"`{w0['narrow']} -> {wsel['narrow']}`, `uncertain` "
                f"`{w0['uncertain']} -> {wsel['uncertain']}`), hitting the `7`-period floor with "
                "no further period drop at `0.55`, `0.60`, or `0.65`; "
                f"(3) retains `{wsel['wide']}` `2018-2025` `wide` scenes (all 10 non-outlier "
                "wide scenes, with a `0.146` margin below `2019-02-21` at `0.6458`, dropping only "
                f"`{wsel['dropped']}`). It was **not** tuned on `2026`."
            ),
            "",
            "## 2. Gate G2 Comparison: Should Rain Gate Image Alerts? (Both Results Shown)",
            (
                "Comparing **Option A (Ungated image alerts + independent `WATCH` for rain)** vs "
                "**Option B (Rain-gated image alerts: `CHECK_NOW` requires `B1 == True`)** for "
                "adopted `M1` (with `pw >= 0.50` and reference `pw >= 0.00`) plus `M3` "
                "(`tasks.md` T3.1):"
            ),
            "",
            "### 2A. Full Archive (`2018-2026`, `N=1,001`, LOYO Primary Split)",
            hdr_g2,
            "|---|---|---:|---:|---:|---|---:|---|---|---|---:|",
        ]
    )
    for r in gate_g2_full_rows:
        lines.append(
            f"| **{r['name']}** | {r['mode']} | {r['alerts']} | {r['ep']} | {r['ep_yr']:.2f} | "
            f"`{r['apr5_loyo']}` / `{r['apr5_po']}` | {r['apr26_cnt']} | {r['wide']} | "
            f"{r['pa']:.3f} / {r['ra']:.3f} | {r['pb']:.3f} / {r['rb']:.3f} | {r['inv']} |"
        )

    lines.extend(
        [
            "",
            (
                "### 2B. Strict Split View: `2018-2025` LOYO (Zero 2026 in Train) "
                "vs `2026` Fold (`N=123`)"
            ),
            hdr_sp,
            "|---|---|---|---|---|---|---|",
        ]
    )
    for r18, r26 in zip(gate_g2_pre2026_rows, gate_g2_2026_rows, strict=True):
        lines.append(
            f"| **{r18['name']}** | {r18['alerts']} / {r18['ep']} | {r18['wide']} | "
            f"{r18['pa']:.3f} / {r18['ra']:.3f} | {r26['alerts']} / {r26['ep']} | "
            f"{r26['wide']} | {r26['pa']:.3f} / {r26['ra']:.3f} |"
        )

    dropped_w_str = ", ".join(dropped_by_width) if dropped_by_width else "none (0 dropped)"
    dropped_r_str = ", ".join(dropped_by_rain) if dropped_by_rain else "none (0 dropped)"
    lines.extend(
        [
            "",
            "- **Gate G2 measured comparison (computed directly from tables above):**",
            (
                f"  - **Option A — Ungated image alerts (`M1` + `pw >= 0.50`, rain = `WATCH`):** "
                f"`{opt_a['alerts']}` alerts, `{opt_a['ep']}` alert periods outside April 2026 "
                f"(`{opt_a['ep_yr']:.2f}/yr`), `2026-04-05` = "
                f"`{opt_a['apr5_loyo']}`/`{opt_a['apr5_po']}`, "
                f"`{opt_a['apr26_cnt']}` valid April 2026 `CHECK_NOW` scenes "
                f"(`{', '.join(opt_a_apr_dates)}`), `{opt_a['wide']}` `wide` detected "
                f"(Mode A P/R `{opt_a['pa']:.3f}/{opt_a['ra']:.3f}`, Mode B "
                f"`{opt_a['pb']:.3f}/{opt_a['rb']:.3f}`), `{opt_a['inv']}` invalid."
            ),
            (
                f"  - **Option B — Rain-gated image alerts (`M1` + `pw >= 0.50` AND `B1`):** "
                f"`{opt_b['alerts']}` alerts, `{opt_b['ep']}` alert periods outside April 2026 "
                f"(`{opt_b['ep_yr']:.2f}/yr`), `2026-04-05` = "
                f"`{opt_b['apr5_loyo']}`/`{opt_b['apr5_po']}`, "
                f"`{opt_b['apr26_cnt']}` valid April 2026 `CHECK_NOW` scenes "
                f"(`{', '.join(opt_b_apr_dates)}`), `{opt_b['wide']}` `wide` detected "
                f"(Mode A P/R `{opt_b['pa']:.3f}/{opt_b['ra']:.3f}`). "
                f"Rain gating drops April 2026 scenes: `{dropped_r_str}` (after `B1` ended on "
                "`2026-04-20`) and suppresses all 2019 wet-season plumes (`61.0-89.7 mm < 100 mm`) "
                "plus any dry-season non-rain discharge."
            ),
            (
                f"  - **`M3` reference (`tasks.md` T3.1):** Ungated `M3` yields "
                f"`{m3_un['alerts']}` alerts, `{m3_un['ep']}` non-April-2026 periods, "
                f"`{m3_un['wide']}` `wide`; rain-gated `M3 AND B1` yields `{m3_rg['alerts']}` "
                f"alerts, `{m3_rg['ep']}` non-April-2026 periods, `{m3_rg['wide']}` `wide` "
                "(same recall collapse as Option B)."
            ),
            (
                f"  - **Plume-width risk outcome on April 2026 (`pw >= 0.50` vs `pw >= 0.00`):** "
                f"April 2026 valid `M1` scenes dropped by `pw >= 0.50`: `{dropped_w_str}` "
                f"(full-archive `M1` non-April-2026 periods: `{ref_nw['ep']}` without width gate "
                f"vs `{opt_a['ep']}` with `pw >= 0.50`). Note that `2026-04-22` (`0.5729`) and "
                "`2026-04-24` (`0.5778`) sit within `0.073-0.078` above `0.50`, confirming the "
                "owner's warning that a stricter cutoff (e.g., `0.60`) would have dropped both."
            ),
            "",
            "## 3. State for Every April 2026 Scene (Causal Past-Only `M1` + Causal F6 Rain)",
            (
                "Every April 2026 scene is evaluated causally (`M1` trained on `date < scene_date`"
                "; Hamrin rain on `date <= scene_date`; `pw >= 0.50` locked on `2018-2025` only):"
            ),
            "",
            hdr_apr,
            "|---|---|---|---|---|---:|---|---|---|---|---|",
        ]
    )
    for r in april_scene_rows:
        lines.append(
            f"| `{r['date']}` | `{r['scene_id']}` | `{r['ai_cls']}` | `{r['valid_str']}` | "
            f"`{r['m1_alert']}` | `{r['pw_str']}` | `{r['rain_str']}` | `{r['optical_action']}` | "
            f"**`{r['state_a']}`** | **`{r['state_b']}`** | `{r['state_nowidth']}` |"
        )

    lines.extend(
        [
            "",
            (
                "*Invalid April 2026 scenes (`2026-04-12` `SKIP_CLOUD_SCL`, `2026-04-30` "
                "`SKIP_GLINT_ASYMMETRIC`):* Neither scene produces a new optical alert. In the "
                "daily operational state machine (carrying forward the latest valid scene while "
                "`image_age_days < 7`), `2026-04-12` carries forward `2026-04-07` (`age=5d`) "
                "with `LATEST_SCENE_REJECTED:SKIP_CLOUD_SCL`, and `2026-04-30` carries forward "
                "`2026-04-24` (`age=6d`) with `LATEST_SCENE_REJECTED:SKIP_GLINT_ASYMMETRIC` "
                "(turning `STALE` on `2026-05-01` at `age=7d` if no valid scene arrives)."
            ),
            "",
            "### 3B. April 2026 Day-by-Day Operational States (`2026-04-01..2026-04-30`)",
            "| Date | Last Valid Scene (Age) | Rain Flag | Opt A (Ungated) | Opt B (Rain-Gated) |",
            "|---|---|---|---|---|",
        ]
    )
    for r in april_daily_rows:
        lines.append(
            f"| `{r['date']}` | `{r['last_valid']}` | `{r['rain']}` "
            f"| `{r['state_a']}` | `{r['state_b']}` |"
        )

    lines.extend(
        [
            "",
            "## 4. Historical Verification of F6 Rain Flag (`2018-2026`, `3,282` Days)",
            (
                f"Config: `rolling_days={RAIN_ROLLING_WINDOW_DAYS}`, "
                f"`lookback_days={RAIN_TRIGGER_LOOKBACK_DAYS}`, "
                f"`threshold_mm={RAIN_TRIGGER_THRESHOLD_MM:.1f}` (provisional, configurable)."
            ),
            "",
            "| Episode Start | Episode End | Active Days | Peak 17d Sum (mm) | Period Type |",
            "|---|---|---:|---:|---|",
        ]
    )
    for ep in rain_episodes:
        lines.append(
            f"| `{ep['start']}` | `{ep['end']}` | {ep['days']} "
            f"| {ep['peak_mm']:.1f} | {ep['kind']} |"
        )

    lines.extend(
        [
            "",
            "## 5. Arabic Advisory Template Previews (PRD F8 & F9 — Approved by Owner, ADR-014)",
            (
                "Deterministic Python templates only (zero LLM generation). Every state includes "
                "state, reason, last valid image date (`Asia/Baghdad`), suggested field check, "
                "and disclaimer (never predicts fish deaths, never measures toxicity/oxygen, "
                "never replaces lab tests; `STALE` never shown as safe; F9 ETA always marked "
                "approximate and uncalibrated)."
            ),
            "",
        ]
    )
    for title, text in advisory_previews:
        lines.extend([f"### {title}", "```text", text, "```", ""])

    lines.extend(
        [
            "## 6. Owner Actions Status (Gate G2 & PRD F8)",
            (
                "1. **Gate G2 decision (`tasks.md` T3.1):** **APPROVED BY OWNER (ADR-013)** — "
                "Option A (ungated image alerts + independent `WATCH` for rain)."
            ),
            (
                "2. **Arabic template & rain-availability review (`PRD F8`):** **APPROVED BY "
                "OWNER (ADR-014)** — revised templates + `>=80%` dual-window / `<=2d` "
                "rain-availability rule (`NaN` treated as missing). Known limitations logged: "
                "missing rain days count as `0.0 mm`; ETA expiry is date-level, not hour-level."
            ),
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> int:
    args = build_parser().parse_args()
    settings = get_settings()
    configure_logging(settings.log_level)

    engine = create_db_engine(settings.database_url)
    upgrade_database(settings.database_url)
    SessionFactory = make_session_factory(engine)

    with SessionFactory() as session:
        df, rain_b1, rain_records = _load_data(session)

    m1_spec = next(s for s in DEFAULT_MODEL_SPECS if s.name == "M1")
    m3_spec = next(s for s in DEFAULT_MODEL_SPECS if s.name == "M3")

    # 1. Strictly 2018-2025 width-threshold sweep & pre-2026 LOYO (zero 2026 in any fold)
    df_pre = df[df["year"] <= 2025].copy().reset_index(drop=True)
    m1_pre_loyo = evaluate_model_loyo(df_pre, m1_spec)
    m3_pre_loyo = evaluate_model_loyo(df_pre, m3_spec)
    pre_merged = m1_pre_loyo.predictions_df.copy()
    pre_merged["plume_width_fraction"] = df_pre["plume_width_fraction"].values
    pre_merged["b1_alert"] = df_pre["b1_alert"].values
    m3_pre_merged = m3_pre_loyo.predictions_df.copy()
    m3_pre_merged["plume_width_fraction"] = df_pre["plume_width_fraction"].values
    m3_pre_merged["b1_alert"] = df_pre["b1_alert"].values

    width_sweep_rows: list[dict[str, Any]] = []
    for thr in WIDTH_SWEEP_2018_2025:
        mask = pre_merged["pred_alert"] & (pre_merged["plume_width_fraction"].fillna(-1.0) >= thr)
        ev, _ = _eval_mask(f"M1_pw>={thr:.2f}", "", pre_merged, mask)
        dropped_w = pre_merged[
            pre_merged["pred_alert"] & (~mask) & (pre_merged["label_cls"] == "wide")
        ]["date"].astype(str).tolist()
        width_sweep_rows.append(
            {
                "thr": thr,
                "alerts": int(mask.sum()),
                "ep": ev.non_event_episodes,
                "wide": f"{ev.wide_excl_uncertain.tp}/{ev.wide_excl_uncertain.n_wide}",
                "narrow": int((mask & (pre_merged["label_cls"] == "narrow")).sum()),
                "uncertain": int((mask & (pre_merged["label_cls"] == "uncertain")).sum()),
                "pa": ev.wide_excl_uncertain.precision,
                "ra": ev.wide_excl_uncertain.recall,
                "pb": ev.wide_uncertain_as_non_wide.precision,
                "rb": ev.wide_uncertain_as_non_wide.recall,
                "dropped": ", ".join(dropped_w) if dropped_w else "none",
            }
        )

    # 2. Full 2018-2026 LOYO + causal April 2026 past-only replay for adopted M1 and M3
    m1_loyo = evaluate_model_loyo(df, m1_spec)
    m3_loyo = evaluate_model_loyo(df, m3_spec)
    m1_po = evaluate_model_past_only_replay(df, m1_spec)
    m3_po = evaluate_model_past_only_replay(df, m3_spec)

    m1_full = m1_loyo.predictions_df.copy()
    m1_full["plume_width_fraction"] = df["plume_width_fraction"].values
    m1_full["b1_alert"] = df["b1_alert"].values

    m3_full = m3_loyo.predictions_df.copy()
    m3_full["plume_width_fraction"] = df["plume_width_fraction"].values
    m3_full["b1_alert"] = df["b1_alert"].values

    pw_by_id = dict(zip(df["id"], df["plume_width_fraction"], strict=True))
    b1_by_id = dict(zip(df["id"], df["b1_alert"], strict=True))

    def _po_apr5_and_count(
        po_list: list[Any], *, min_pw: float, rain_gated: bool
    ) -> tuple[bool, int]:
        apr5_hit = False
        cnt = 0
        for p in po_list:
            pw = pw_by_id.get(p.scene_id)
            pw_ok = (pw is not None) and (not pd.isna(pw)) and (float(pw) >= min_pw)
            b1_ok = bool(b1_by_id.get(p.scene_id, False))
            hit = bool(p.valid and p.alert and pw_ok and (b1_ok if rain_gated else True))
            if hit:
                cnt += 1
                if p.test_date == EVAL_TARGET_FIRST_ALERT_DATE:
                    apr5_hit = True
        return apr5_hit, cnt

    m1_pw_ok = m1_full["plume_width_fraction"].fillna(-1.0) >= CHECK_NOW_MIN_PLUME_WIDTH
    m1_pre_pw_ok = pre_merged["plume_width_fraction"].fillna(-1.0) >= CHECK_NOW_MIN_PLUME_WIDTH
    configs = [
        (
            "M1 + width >= 0.50 (Option A)",
            "Ungated (rain = WATCH)",
            m1_full,
            m1_full["pred_alert"] & m1_pw_ok,
            pre_merged,
            pre_merged["pred_alert"] & m1_pre_pw_ok,
            m1_po,
            CHECK_NOW_MIN_PLUME_WIDTH,
            False,
        ),
        (
            "M1 + width >= 0.50 + B1 (Option B)",
            "Rain-gated (`AND B1`)",
            m1_full,
            m1_full["pred_alert"] & m1_pw_ok & m1_full["b1_alert"],
            pre_merged,
            pre_merged["pred_alert"] & m1_pre_pw_ok & pre_merged["b1_alert"],
            m1_po,
            CHECK_NOW_MIN_PLUME_WIDTH,
            True,
        ),
        (
            "M1 no width gate (Ref)",
            "Ungated (`pw >= 0.00`)",
            m1_full,
            m1_full["pred_alert"],
            pre_merged,
            pre_merged["pred_alert"],
            m1_po,
            0.0,
            False,
        ),
        (
            "M1 no width gate + B1 (Ref)",
            "Rain-gated (`pw >= 0.00`)",
            m1_full,
            m1_full["pred_alert"] & m1_full["b1_alert"],
            pre_merged,
            pre_merged["pred_alert"] & pre_merged["b1_alert"],
            m1_po,
            0.0,
            True,
        ),
        (
            "M3 ungated (tasks.md Ref)",
            "Ungated (`M3`)",
            m3_full,
            m3_full["pred_alert"],
            m3_pre_merged,
            m3_pre_merged["pred_alert"],
            m3_po,
            0.0,
            False,
        ),
        (
            "M3 + B1 rain-gated (tasks.md Ref)",
            "Rain-gated (`M3 AND B1`)",
            m3_full,
            m3_full["pred_alert"] & m3_full["b1_alert"],
            m3_pre_merged,
            m3_pre_merged["pred_alert"] & m3_pre_merged["b1_alert"],
            m3_po,
            0.0,
            True,
        ),
    ]

    gate_g2_full_rows: list[dict[str, Any]] = []
    gate_g2_pre2026_rows: list[dict[str, Any]] = []
    gate_g2_2026_rows: list[dict[str, Any]] = []

    for name, mode, frame, mask, pre_frame, pre_mask, po_list, min_pw, rg in configs:
        ev_all, apr5_loyo = _eval_mask(name, mode, frame, mask)
        apr5_po, apr26_cnt = _po_apr5_and_count(po_list, min_pw=min_pw, rain_gated=rg)
        gate_g2_full_rows.append(
            {
                "name": name,
                "mode": mode,
                "alerts": int(mask.sum()),
                "ep": ev_all.non_event_episodes,
                "ep_yr": ev_all.non_event_episodes_per_year,
                "apr5_loyo": apr5_loyo,
                "apr5_po": apr5_po,
                "apr26_cnt": apr26_cnt,
                "wide": f"{ev_all.wide_excl_uncertain.tp}/{ev_all.wide_excl_uncertain.n_wide}",
                "pa": ev_all.wide_excl_uncertain.precision,
                "ra": ev_all.wide_excl_uncertain.recall,
                "pb": ev_all.wide_uncertain_as_non_wide.precision,
                "rb": ev_all.wide_uncertain_as_non_wide.recall,
                "inv": f"{ev_all.alerts_on_labeled_invalid}/{ev_all.labeled_invalid_scenes}",
            }
        )

        m26 = frame["year"] == 2026
        ev18, _ = _eval_mask(name, mode, pre_frame, pre_mask)
        ev26, _ = _eval_mask(name, mode, frame.loc[m26], mask.loc[m26])
        gate_g2_pre2026_rows.append(
            {
                "name": name,
                "alerts": int(pre_mask.sum()),
                "ep": ev18.non_event_episodes,
                "wide": f"{ev18.wide_excl_uncertain.tp}/{ev18.wide_excl_uncertain.n_wide}",
                "pa": ev18.wide_excl_uncertain.precision,
                "ra": ev18.wide_excl_uncertain.recall,
            }
        )
        gate_g2_2026_rows.append(
            {
                "name": name,
                "alerts": int(mask.loc[m26].sum()),
                "ep": ev26.non_event_episodes,
                "wide": f"{ev26.wide_excl_uncertain.tp}/{ev26.wide_excl_uncertain.n_wide}",
                "pa": ev26.wide_excl_uncertain.precision,
                "ra": ev26.wide_excl_uncertain.recall,
            }
        )

    # 3. Every April 2026 scene & full April 2026 day-by-day causal operational replay
    po_by_id = {p.scene_id: p for p in m1_po}
    pre_apr_df = df[df["date"] < EVAL_EVENT_START_DATE].sort_values("acquired_at")
    apr_df = df[
        (df["date"] >= EVAL_EVENT_START_DATE) & (df["date"] <= EVAL_EVENT_END_DATE)
    ].sort_values("acquired_at")

    loyo_alert_by_id = dict(zip(m1_full["id"], m1_full["pred_alert"], strict=True))
    loyo_score_by_id = dict(zip(m1_full["id"], m1_full["anomaly_score"], strict=True))

    valid_pre = pre_apr_df[pre_apr_df["valid"]]
    last_valid_obs: OpticalObservation | None = None
    if not valid_pre.empty:
        r0 = valid_pre.iloc[-1]
        sc0 = loyo_score_by_id.get(str(r0["id"]))
        last_valid_obs = _build_observation_from_row(
            r0,
            is_anomalous=bool(loyo_alert_by_id.get(str(r0["id"]), False)),
            score=None if pd.isna(sc0) else float(sc0),
        )

    apr_by_date: dict[date, pd.Series] = {r["date"]: r for _, r in apr_df.iterrows()}
    april_scene_rows: list[dict[str, Any]] = []
    april_daily_rows: list[dict[str, Any]] = []
    apr5_assessment_a = None

    cur_valid = last_valid_obs
    cur_attempted: OpticalObservation | None = None
    for day_offset in range((EVAL_EVENT_END_DATE - EVAL_EVENT_START_DATE).days + 1):
        d = EVAL_EVENT_START_DATE + timedelta(days=day_offset)
        rain_st = evaluate_rain_flag(rain_records, d)
        scene_row = apr_by_date.get(d)
        if scene_row is not None:
            po_pred = po_by_id[str(scene_row["id"])]
            obs_today = _build_observation_from_row(
                scene_row,
                is_anomalous=bool(po_pred.alert),
                score=po_pred.anomaly_score,
            )
            cur_attempted = obs_today
            if obs_today.valid:
                cur_valid = obs_today

        ass_a = assess_risk_state(
            as_of_date=d,
            latest_valid_scene=cur_valid,
            latest_attempted_scene=cur_attempted,
            rain_status=rain_st,
            min_plume_width=CHECK_NOW_MIN_PLUME_WIDTH,
            rain_gates_image_alerts=False,
        )
        ass_b = assess_risk_state(
            as_of_date=d,
            latest_valid_scene=cur_valid,
            latest_attempted_scene=cur_attempted,
            rain_status=rain_st,
            min_plume_width=CHECK_NOW_MIN_PLUME_WIDTH,
            rain_gates_image_alerts=True,
        )
        ass_nowidth = assess_risk_state(
            as_of_date=d,
            latest_valid_scene=cur_valid,
            latest_attempted_scene=cur_attempted,
            rain_status=rain_st,
            min_plume_width=0.0,
            rain_gates_image_alerts=False,
        )

        if d == EVAL_TARGET_FIRST_ALERT_DATE:
            apr5_assessment_a = ass_a

        lv_label = (
            "none"
            if ass_a.latest_valid_acquired_at is None
            else f"{ass_a.latest_valid_acquired_at.date()} ({ass_a.image_age_days}d)"
        )
        april_daily_rows.append(
            {
                "date": d.isoformat(),
                "last_valid": lv_label,
                "rain": f"{rain_st.is_active} ({rain_st.peak_17d_in_prior_14d_mm:.1f} mm)",
                "state_a": ass_a.state.value,
                "state_b": ass_b.state.value,
            }
        )

        if scene_row is not None:
            po_pred = po_by_id[str(scene_row["id"])]
            pw = scene_row["plume_width_fraction"]
            valid_flag = bool(scene_row["valid"])
            rej = None if pd.isna(scene_row["reject_reason"]) else str(scene_row["reject_reason"])
            if not valid_flag:
                lv_d = (
                    "none"
                    if ass_a.latest_valid_acquired_at is None
                    else f"{ass_a.latest_valid_acquired_at.date()} ({ass_a.image_age_days}d)"
                )
                optical_action = f"SKIPPED (carries {lv_d})"
            elif po_pred.alert and not pd.isna(pw) and float(pw) >= CHECK_NOW_MIN_PLUME_WIDTH:
                optical_action = "NEW CHECK_NOW"
            elif po_pred.alert:
                optical_action = "ANOMALOUS (<0.50 width)"
            else:
                optical_action = "NO OPTICAL ALERT"
            april_scene_rows.append(
                {
                    "date": d.isoformat(),
                    "scene_id": str(scene_row["id"]),
                    "ai_cls": "unlabeled"
                    if pd.isna(scene_row["label_cls"])
                    else str(scene_row["label_cls"]),
                    "valid_str": "VALID" if valid_flag else (rej or "INVALID"),
                    "m1_alert": str(bool(po_pred.alert)) if valid_flag else "SKIP",
                    "pw_str": f"{float(pw):.4f}" if valid_flag and not pd.isna(pw) else "nan",
                    "rain_str": f"{rain_st.is_active} ({rain_st.peak_17d_in_prior_14d_mm:.1f} mm)",
                    "optical_action": optical_action,
                    "state_a": ass_a.state.value,
                    "state_b": ass_b.state.value,
                    "state_nowidth": ass_nowidth.state.value,
                    "note": ", ".join(ass_a.reasons),
                }
            )

    # 4. Historical F6 rain episodes
    active_rain_dates = rain_b1.loc[rain_b1["b1_alert"], "date"].tolist()
    ep_objs = cluster_alert_episodes(active_rain_dates, gap_days=EVAL_EPISODE_GAP_DAYS)
    rain_episodes: list[dict[str, Any]] = []
    for ep in ep_objs:
        sub = rain_b1[(rain_b1["date"] >= ep.start_date) & (rain_b1["date"] <= ep.end_date)]
        rain_episodes.append(
            {
                "start": ep.start_date.isoformat(),
                "end": ep.end_date.isoformat(),
                "days": ep.n_alerts,
                "peak_mm": float(sub["rain_peak_17d_in_prior_14d"].max()),
                "kind": "April 2026 event window" if ep.overlaps_event else "Outside April 2026",
            }
        )

    # 5. Arabic advisory previews for owner review (PRD F8)
    assert apr5_assessment_a is not None
    preview_check_partial_eta = assess_risk_state(
        as_of_date=date(2026, 4, 7),
        latest_valid_scene=OpticalObservation(
            scene_id="S2C_38SMB_20260405_0_L2A",
            acquired_at=datetime(2026, 4, 5, 8, 0, tzinfo=UTC),
            valid=True,
            is_anomalous=True,
            plume_width_fraction=0.9333,
        ),
        rain_status=evaluate_rain_flag(rain_records, date(2026, 4, 7)),
    )
    preview_check_expired_eta = assess_risk_state(
        as_of_date=date(2026, 4, 12),
        latest_valid_scene=OpticalObservation(
            scene_id="S2B_38SMB_20260407_1_L2A",
            acquired_at=datetime(2026, 4, 7, 8, 0, tzinfo=UTC),
            valid=True,
            is_anomalous=True,
            plume_width_fraction=0.7889,
        ),
        latest_attempted_scene=OpticalObservation(
            scene_id="S2C_38SMB_20260412_0_L2A",
            acquired_at=datetime(2026, 4, 12, 8, 0, tzinfo=UTC),
            valid=False,
            reject_reason="SKIP_CLOUD_SCL",
        ),
        rain_status=evaluate_rain_flag(rain_records, date(2026, 4, 12)),
    )
    preview_normal = assess_risk_state(
        as_of_date=date(2026, 4, 21),
        latest_valid_scene=OpticalObservation(
            scene_id="S2B_38SMB_20260417_0_L2A",
            acquired_at=datetime(2026, 4, 17, 7, 45, tzinfo=UTC),
            valid=True,
            is_anomalous=False,
            plume_width_fraction=0.3137,
        ),
        rain_status=evaluate_rain_flag(rain_records, date(2026, 4, 21)),
    )
    preview_normal_no_rain = assess_risk_state(
        as_of_date=date(2026, 4, 21),
        latest_valid_scene=OpticalObservation(
            scene_id="S2B_38SMB_20260417_0_L2A",
            acquired_at=datetime(2026, 4, 17, 7, 45, tzinfo=UTC),
            valid=True,
            is_anomalous=False,
            plume_width_fraction=0.3137,
        ),
        rain_status=evaluate_rain_flag([], date(2026, 4, 21)),
    )
    preview_watch = assess_risk_state(
        as_of_date=date(2026, 4, 1),
        latest_valid_scene=OpticalObservation(
            scene_id="S2A_38SMB_20260328_0_L2A",
            acquired_at=datetime(2026, 3, 28, 7, 45, tzinfo=UTC),
            valid=True,
            is_anomalous=False,
            plume_width_fraction=0.0,
        ),
        rain_status=evaluate_rain_flag(rain_records, date(2026, 4, 1)),
    )
    preview_watch_stale = assess_risk_state(
        as_of_date=date(2026, 4, 4),
        latest_valid_scene=OpticalObservation(
            scene_id="S2A_38SMB_20260328_0_L2A",
            acquired_at=datetime(2026, 3, 28, 7, 45, tzinfo=UTC),
            valid=True,
            is_anomalous=False,
            plume_width_fraction=0.0,
        ),
        rain_status=evaluate_rain_flag(rain_records, date(2026, 4, 4)),
    )
    preview_watch_outdated_rain = assess_risk_state(
        as_of_date=date(2026, 3, 27),
        latest_valid_scene=OpticalObservation(
            scene_id="S2B_38SMB_20260325_0_L2A",
            acquired_at=datetime(2026, 3, 25, 7, 45, tzinfo=UTC),
            valid=True,
            is_anomalous=False,
            plume_width_fraction=0.0,
        ),
        rain_status=evaluate_rain_flag([(date(2026, 3, 22), 150.0)], date(2026, 3, 27)),
    )
    preview_stale = assess_risk_state(
        as_of_date=date(2026, 5, 1),
        latest_valid_scene=OpticalObservation(
            scene_id="S2A_38SMB_20260424_0_L2A",
            acquired_at=datetime(2026, 4, 24, 7, 45, tzinfo=UTC),
            valid=True,
            is_anomalous=True,
            plume_width_fraction=0.5778,
        ),
        latest_attempted_scene=OpticalObservation(
            scene_id="S2B_38SMB_20260430_0_L2A",
            acquired_at=datetime(2026, 4, 30, 7, 45, tzinfo=UTC),
            valid=False,
            reject_reason="SKIP_GLINT_ASYMMETRIC",
        ),
        rain_status=evaluate_rain_flag(rain_records, date(2026, 5, 1)),
    )

    advisory_previews = [
        (
            "5A. `CHECK_NOW` Same-Day (Example: `2026-04-05` — all 5 ETA windows active)",
            render_arabic_advisory(apr5_assessment_a).message_ar,
        ),
        (
            "5B. `CHECK_NOW` Partial ETA Expiry (`2026-04-07` carrying `2026-04-05`)",
            render_arabic_advisory(preview_check_partial_eta).message_ar,
        ),
        (
            "5C. `CHECK_NOW` All ETA Expired (`2026-04-12` carrying `2026-04-07`, `age=5d`)",
            render_arabic_advisory(preview_check_expired_eta).message_ar,
        ),
        (
            "5D. `WATCH` (Example: `2026-04-01`)",
            render_arabic_advisory(preview_watch).message_ar,
        ),
        (
            "5E. `WATCH` with Stale Image (`age=7d`, Example: `2026-04-04` pre-overpass)",
            render_arabic_advisory(preview_watch_stale).message_ar,
        ),
        (
            "5F. `WATCH` with Outdated/Missing Rain (sticky active trigger stays `WATCH`)",
            render_arabic_advisory(preview_watch_outdated_rain).message_ar,
        ),
        (
            "5G. `NORMAL` with Complete Fresh Rain (Example: `2026-04-21`)",
            render_arabic_advisory(preview_normal).message_ar,
        ),
        (
            "5H. `NORMAL` with Unavailable Rain Data (never states rain below threshold)",
            render_arabic_advisory(preview_normal_no_rain).message_ar,
        ),
        (
            "5I. `STALE` (Example: `2026-05-01`, `age=7d`)",
            render_arabic_advisory(preview_stale).message_ar,
        ),
    ]

    report_md = _format_report(
        width_sweep_rows=width_sweep_rows,
        gate_g2_full_rows=gate_g2_full_rows,
        gate_g2_pre2026_rows=gate_g2_pre2026_rows,
        gate_g2_2026_rows=gate_g2_2026_rows,
        april_scene_rows=april_scene_rows,
        april_daily_rows=april_daily_rows,
        rain_episodes=rain_episodes,
        advisory_previews=advisory_previews,
    )
    args.report_md.parent.mkdir(parents=True, exist_ok=True)
    args.report_md.write_text(report_md, encoding="utf-8")
    logger.info("Wrote Gate G2 rules evaluation report to %s", args.report_md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
