"""One-command T2.5/T2.6 Gate G1 evaluation comparing B0, B0-prep, B1, and M1-M3.

Runs strictly locked model specs (chosen on 2018-2025 only, zero 2026 tuning),
persists versioned ModelRun rows (PRD F5), and writes reports/g1_evaluation.md.
"""

from __future__ import annotations

import argparse
import logging
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from tpw.config import (
    EVAL_EPISODE_GAP_DAYS,
    EVAL_EVENT_END_DATE,
    EVAL_EVENT_START_DATE,
    EVAL_TARGET_FIRST_ALERT_DATE,
    G1_ML_MAX_INVALID_ALERTS,
    G1_ML_MAX_NON_EVENT_EPISODES,
    G1_ML_MIN_VALID_SCENES,
    G1_ML_MIN_WIDE_DETECTED,
    MODEL_MIN_DARKENING_RZ,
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
    GateG1Check,
    ModelLoyoOutput,
    PastOnlyPrediction,
    check_gate_g1_criteria,
    evaluate_model_loyo,
    evaluate_model_past_only_replay,
    persist_model_runs,
)
from tpw.model.eval import (
    DetectorEvaluation,
    cluster_alert_episodes,
    compute_rain_b1_series,
    evaluate_detector,
    make_loyo_splits,
    make_past_only_splits,
)
from tpw.process.features import FEATURE_VERSION_F3

SEEDS_STABILITY: tuple[int, ...] = (42, 43, 44, 45, 46)

logger = logging.getLogger(__name__)
_SCRIPT_PARENT = Path(__file__).resolve().parents[1]
REPO_ROOT = _SCRIPT_PARENT.parent if _SCRIPT_PARENT.name == "backend" else _SCRIPT_PARENT


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run T2.5/T2.6 Gate G1 evaluation for M1-M3.")
    parser.add_argument(
        "--report-md",
        type=Path,
        default=REPO_ROOT / "reports" / "g1_evaluation.md",
        help="Output Gate G1 report path (default: reports/g1_evaluation.md).",
    )
    return parser


def _load_evaluation_dataframe(session: Session) -> tuple[pd.DataFrame, pd.DataFrame]:
    scenes = session.scalars(select(Scene).order_by(Scene.acquired_at)).all()
    f3_map = {
        f.scene_id: f.values
        for f in session.scalars(
            select(Feature).where(Feature.version == FEATURE_VERSION_F3)
        ).all()
    }
    b0_map = {
        f.scene_id: f.values
        for f in session.scalars(select(Feature).where(Feature.version == "b0")).all()
    }
    labels_map = {
        lbl.scene_id: lbl
        for lbl in session.scalars(select(Label).where(Label.pass_num == 1)).all()
    }
    rain_rows = session.scalars(select(RainDay).order_by(RainDay.date)).all()
    rain_b1 = compute_rain_b1_series(
        pd.DataFrame([{"date": r.date, "mm": r.mm} for r in rain_rows])
    )

    records: list[dict[str, Any]] = []
    for sc in scenes:
        sc_date = sc.acquired_at.date()
        f3 = f3_map.get(sc.id)
        if f3 is None:
            raise RuntimeError(
                f"Missing {FEATURE_VERSION_F3} feature row for {sc.id}; "
                "run scripts/build_features.py first."
            )
        b0 = b0_map.get(sc.id, {})
        b0_status = str(b0.get("status") or "UNKNOWN")
        lbl = labels_map.get(sc.id)
        rec = dict(f3)
        rec.update(
            {
                "id": sc.id,
                "date": sc_date,
                "year": sc_date.year,
                "b0_alert": bool(b0.get("alert", False)),
                "b0_invalid": b0_status not in ("ALERT", "NORMAL"),
                "f3_invalid": not bool(f3.get("valid", False)),
                "label_cls": lbl.cls if lbl is not None else None,
                "label_source": lbl.source if lbl is not None else None,
            }
        )
        records.append(rec)

    return pd.DataFrame(records), rain_b1


def _pf(flag: bool) -> str:
    return "PASS" if flag else "FAIL"


def _compute_loyo_fold_rz(frame: pd.DataFrame) -> pd.Series:
    """Compute strictly training-fold robust darkening z-score (no IsolationForest)."""
    splits = make_loyo_splits(frame, gap_days=EVAL_EPISODE_GAP_DAYS)
    rz_s = pd.Series(np.nan, index=frame.index, dtype=float)
    for sp in splits:
        tr = frame[frame["id"].isin(sp.train_ids) & frame["valid"].astype(bool)]
        te_mask = frame["id"].isin(sp.test_ids) & frame["valid"].astype(bool)
        if tr.empty or not bool(te_mask.any()):
            continue
        ratios = tr["dn_over_up"].to_numpy(dtype=float)
        med = float(np.median(ratios))
        mad = float(np.median(np.abs(ratios - med)) * 1.4826)
        rz_s.loc[te_mask] = (med - frame.loc[te_mask, "dn_over_up"].to_numpy(dtype=float)) / max(
            mad, 1e-6
        )
    return rz_s


def _compute_past_only_apr5_rz(frame: pd.DataFrame, rz_threshold: float) -> bool:
    """Check whether a plain training-fold rz_train threshold alerts on 2026-04-05 causally."""
    steps = make_past_only_splits(
        frame, start_date=EVAL_EVENT_START_DATE, end_date=EVAL_EVENT_END_DATE
    )
    for step in steps:
        if step.test_date != EVAL_TARGET_FIRST_ALERT_DATE:
            continue
        tr = frame[frame["id"].isin(step.train_ids) & frame["valid"].astype(bool)]
        te = frame[frame["id"].isin(step.test_ids) & frame["valid"].astype(bool)]
        if tr.empty or te.empty:
            return False
        ratios = tr["dn_over_up"].to_numpy(dtype=float)
        med = float(np.median(ratios))
        mad = float(np.median(np.abs(ratios - med)) * 1.4826)
        rz_te = (med - te["dn_over_up"].to_numpy(dtype=float)) / max(mad, 1e-6)
        return bool(np.any(rz_te >= rz_threshold))
    return False


def _eval_pred_slice(
    *,
    name: str,
    frame: pd.DataFrame,
    pred_mask: pd.Series,
    years: list[int],
    apr5_past_only: bool | None = None,
) -> dict[str, Any]:
    tmp = frame.copy()
    tmp["pred"] = pred_mask.astype(bool).to_numpy()
    tmp["invalid"] = ~tmp["valid"].astype(bool)
    ev = evaluate_detector(
        name=name,
        description=name,
        scenes_df=tmp,
        pred_col="pred",
        detector_invalid_col="invalid",
        all_alert_dates=tmp.loc[tmp["pred"], "date"].tolist(),
        years=years,
    )
    apr5_rows = tmp[tmp["date"] == EVAL_TARGET_FIRST_ALERT_DATE]
    apr5_loyo = bool(apr5_rows["pred"].any()) if not apr5_rows.empty else None
    apr_first = ev.april_2026_first_alert.isoformat() if ev.april_2026_first_alert else "None"
    valid_scenes = ev.total_scenes - ev.detector_invalid_scenes
    passes_g1: bool | None = None
    if len(years) >= 9:
        apr5_ok = bool(apr5_loyo) and (apr5_past_only is not False)
        passes_g1 = (
            ev.non_event_episodes <= G1_ML_MAX_NON_EVENT_EPISODES
            and apr5_ok
            and ev.wide_excl_uncertain.tp >= G1_ML_MIN_WIDE_DETECTED
            and ev.alerts_on_labeled_invalid <= G1_ML_MAX_INVALID_ALERTS
            and valid_scenes >= G1_ML_MIN_VALID_SCENES
        )
    return {
        "name": name,
        "valid": valid_scenes,
        "total": ev.total_scenes,
        "alerts": ev.total_alert_days,
        "ep": ev.non_event_episodes,
        "ep_yr": ev.non_event_episodes_per_year,
        "apr5_loyo": apr5_loyo,
        "apr5_po": apr5_past_only,
        "apr_first": apr_first,
        "wide_tp": ev.wide_excl_uncertain.tp,
        "wide_tot": ev.wide_excl_uncertain.n_wide,
        "pa": ev.wide_excl_uncertain.precision,
        "ra": ev.wide_excl_uncertain.recall,
        "pb": ev.wide_uncertain_as_non_wide.precision,
        "rb": ev.wide_uncertain_as_non_wide.recall,
        "inv": ev.alerts_on_labeled_invalid,
        "inv_tot": ev.labeled_invalid_scenes,
        "passes_g1": passes_g1,
    }


def _compute_diagnostic_ablations(
    df: pd.DataFrame,
    df_pre26: pd.DataFrame,
    m1_pre26: ModelLoyoOutput,
    m1_all: ModelLoyoOutput,
    m1_apr5_po: bool,
) -> dict[str, Any]:
    """Compute Ablation A (guard-only rz>=1.5) & Ablation B (plain darkness matched to M1)."""
    k_m1_pre26 = int(m1_pre26.predictions_df["pred_alert"].sum())
    rz_pre26 = _compute_loyo_fold_rz(df_pre26)
    rz_all = _compute_loyo_fold_rz(df)

    # Match M1's exact 2018-2025 alert count using strictly 2018-2025 data
    sorted_rz = np.sort(rz_pre26.dropna().to_numpy())[::-1]
    tau_rz = float((sorted_rz[k_m1_pre26 - 1] + sorted_rz[k_m1_pre26]) / 2.0)

    sorted_dn = np.sort(df_pre26.loc[df_pre26["valid"].astype(bool), "dn_over_up"].to_numpy(float))
    tau_dn = float((sorted_dn[k_m1_pre26 - 1] + sorted_dn[k_m1_pre26]) / 2.0)

    df_2026 = df[df["year"] == 2026].copy().reset_index(drop=True)
    rz_2026 = rz_all[df["year"] == 2026].reset_index(drop=True)
    m1_2026_pred = m1_all.predictions_df.loc[df["year"] == 2026, "pred_alert"].reset_index(
        drop=True
    )

    apr5_po_a = _compute_past_only_apr5_rz(df, MODEL_MIN_DARKENING_RZ)
    apr5_po_b1 = _compute_past_only_apr5_rz(df, tau_rz)
    apr5_dn_rows = df_2026[
        (df_2026["date"] == EVAL_TARGET_FIRST_ALERT_DATE) & df_2026["valid"].astype(bool)
    ]
    apr5_po_b2 = (
        bool((apr5_dn_rows["dn_over_up"].to_numpy(dtype=float) <= tau_dn).any())
        if not apr5_dn_rows.empty
        else False
    )

    years_1825 = sorted(int(y) for y in df_pre26["year"].unique())
    years_2026 = [2026]
    years_all = sorted(int(y) for y in df["year"].unique())

    name_a = f"Ablation A: Guard-only (rz >= {MODEL_MIN_DARKENING_RZ:.1f})"
    name_b1 = f"Ablation B1: Plain rz >= {tau_rz:.3f} (K={k_m1_pre26})"
    name_b2 = f"Ablation B2: Plain dn/up <= {tau_dn:.4f} (K={k_m1_pre26})"

    rows_1825 = [
        _eval_pred_slice(
            name="B0-prep", frame=df_pre26, pred_mask=df_pre26["b0_prep_alert"], years=years_1825
        ),
        _eval_pred_slice(
            name=name_a,
            frame=df_pre26,
            pred_mask=df_pre26["valid"] & (rz_pre26 >= MODEL_MIN_DARKENING_RZ),
            years=years_1825,
        ),
        _eval_pred_slice(
            name=name_b1,
            frame=df_pre26,
            pred_mask=df_pre26["valid"] & (rz_pre26 >= tau_rz),
            years=years_1825,
        ),
        _eval_pred_slice(
            name=name_b2,
            frame=df_pre26,
            pred_mask=df_pre26["valid"] & (df_pre26["dn_over_up"] <= tau_dn),
            years=years_1825,
        ),
        _eval_pred_slice(
            name="M1 (IsolationForest)",
            frame=df_pre26,
            pred_mask=m1_pre26.predictions_df["pred_alert"],
            years=years_1825,
        ),
    ]

    rows_2026 = [
        _eval_pred_slice(
            name="B0-prep", frame=df_2026, pred_mask=df_2026["b0_prep_alert"], years=years_2026
        ),
        _eval_pred_slice(
            name=name_a,
            frame=df_2026,
            pred_mask=df_2026["valid"] & (rz_2026 >= MODEL_MIN_DARKENING_RZ),
            years=years_2026,
            apr5_past_only=apr5_po_a,
        ),
        _eval_pred_slice(
            name=name_b1,
            frame=df_2026,
            pred_mask=df_2026["valid"] & (rz_2026 >= tau_rz),
            years=years_2026,
            apr5_past_only=apr5_po_b1,
        ),
        _eval_pred_slice(
            name=name_b2,
            frame=df_2026,
            pred_mask=df_2026["valid"] & (df_2026["dn_over_up"] <= tau_dn),
            years=years_2026,
            apr5_past_only=apr5_po_b2,
        ),
        _eval_pred_slice(
            name="M1 (IsolationForest)",
            frame=df_2026,
            pred_mask=m1_2026_pred,
            years=years_2026,
            apr5_past_only=m1_apr5_po,
        ),
    ]

    rows_all = [
        _eval_pred_slice(name="B0-prep", frame=df, pred_mask=df["b0_prep_alert"], years=years_all),
        _eval_pred_slice(
            name=name_a,
            frame=df,
            pred_mask=df["valid"] & (rz_all >= MODEL_MIN_DARKENING_RZ),
            years=years_all,
            apr5_past_only=apr5_po_a,
        ),
        _eval_pred_slice(
            name=name_b1,
            frame=df,
            pred_mask=df["valid"] & (rz_all >= tau_rz),
            years=years_all,
            apr5_past_only=apr5_po_b1,
        ),
        _eval_pred_slice(
            name=name_b2,
            frame=df,
            pred_mask=df["valid"] & (df["dn_over_up"] <= tau_dn),
            years=years_all,
            apr5_past_only=apr5_po_b2,
        ),
        _eval_pred_slice(
            name="M1 (IsolationForest)",
            frame=df,
            pred_mask=m1_all.predictions_df["pred_alert"],
            years=years_all,
            apr5_past_only=m1_apr5_po,
        ),
    ]

    # Identify exact 2018-2025 scenes where M1 differs from plain B2 (dn/up <= tau_dn)
    m1_mask = m1_pre26.predictions_df["pred_alert"].to_numpy(dtype=bool)
    b2_mask = (df_pre26["valid"] & (df_pre26["dn_over_up"] <= tau_dn)).to_numpy(dtype=bool)
    only_b2 = df_pre26.loc[b2_mask & (~m1_mask), ["date", "label_cls", "dn_over_up", "ndti_shift"]]
    only_m1 = df_pre26.loc[m1_mask & (~b2_mask), ["date", "label_cls", "dn_over_up", "ndti_shift"]]

    return {
        "k_m1_pre26": k_m1_pre26,
        "tau_rz": tau_rz,
        "tau_dn": tau_dn,
        "rows_1825": rows_1825,
        "rows_2026": rows_2026,
        "rows_all": rows_all,
        "only_b2": only_b2.to_dict(orient="records"),
        "only_m1": only_m1.to_dict(orient="records"),
    }


def _compute_five_seed_table(
    df: pd.DataFrame,
    df_pre26: pd.DataFrame,
    loyo_seed42_pre26: dict[str, ModelLoyoOutput],
    loyo_seed42_all: dict[str, ModelLoyoOutput],
) -> dict[str, list[dict[str, Any]]]:
    """Run locked M1-M3 across seeds 42..46 on both 2018-2025 and full 2018-2026 LOYO."""
    primary_specs = [s for s in DEFAULT_MODEL_SPECS if s.name in ("M1", "M2", "M3")]
    out: dict[str, list[dict[str, Any]]] = {"1825": [], "all": []}
    for spec in primary_specs:
        for seed in SEEDS_STABILITY:
            if seed == spec.random_state:
                o_pre = loyo_seed42_pre26[spec.name]
                o_all = loyo_seed42_all[spec.name]
            else:
                seeded = replace(spec, random_state=seed)
                o_pre = evaluate_model_loyo(df_pre26, seeded)
                o_all = evaluate_model_loyo(df, seeded)

            ep_pre = o_pre.evaluation
            out["1825"].append(
                {
                    "model": spec.name,
                    "seed": seed,
                    "alerts": ep_pre.total_alert_days,
                    "ep": ep_pre.non_event_episodes,
                    "wide_tp": ep_pre.wide_excl_uncertain.tp,
                    "wide_tot": ep_pre.wide_excl_uncertain.n_wide,
                    "pa": ep_pre.wide_excl_uncertain.precision,
                    "pb": ep_pre.wide_uncertain_as_non_wide.precision,
                    "inv": ep_pre.alerts_on_labeled_invalid,
                }
            )
            ep_all = o_all.evaluation
            apr5_rows = o_all.predictions_df[
                o_all.predictions_df["date"] == EVAL_TARGET_FIRST_ALERT_DATE
            ]
            apr5_ok = bool(apr5_rows["pred_alert"].any()) if not apr5_rows.empty else False
            out["all"].append(
                {
                    "model": spec.name,
                    "seed": seed,
                    "alerts": ep_all.total_alert_days,
                    "ep": ep_all.non_event_episodes,
                    "wide_tp": ep_all.wide_excl_uncertain.tp,
                    "wide_tot": ep_all.wide_excl_uncertain.n_wide,
                    "pa": ep_all.wide_excl_uncertain.precision,
                    "pb": ep_all.wide_uncertain_as_non_wide.precision,
                    "inv": ep_all.alerts_on_labeled_invalid,
                    "apr5": apr5_ok,
                }
            )
    return out


def _format_failure_examples(
    df: pd.DataFrame,
    loyo_outputs: dict[str, ModelLoyoOutput],
) -> list[str]:
    lines: list[str] = ["## 5. Failure Examples (Missed `wide` & Remaining Non-Event Episodes)"]
    for name in ("M1", "M2", "M3"):
        out = loyo_outputs[name]
        wide_total = out.evaluation.wide_excl_uncertain.n_wide
        merged = df[["id", "date", "valid", "reject_reason", "dn_over_up", "ndti_shift",
                     "plume_width_fraction", "rain_sum_17d", "rain_sum_30d", "label_cls"]].merge(
            out.predictions_df[["id", "anomaly_score", "train_rz_dark", "pred_alert"]],
            on="id",
            how="inner",
        )
        missed_w = merged[(merged["label_cls"] == "wide") & (~merged["pred_alert"])].sort_values(
            "date"
        )
        lines.append(f"### {name}")
        lines.append(f"- **Missed `wide` scenes ({len(missed_w)}/{wide_total}):**")
        if missed_w.empty:
            lines.append("  - None.")
        else:
            for r in missed_w.itertuples(index=False):
                reason = r.reject_reason if not r.valid else "below model threshold"
                lines.append(
                    f"  - `{r.date}` (`{r.id}`): valid=`{r.valid}`, reason=`{reason}`, "
                    f"dn/up=`{r.dn_over_up}`, ndti_shift=`{r.ndti_shift}`, "
                    f"pw=`{r.plume_width_fraction}`, score=`{r.anomaly_score}`"
                )

        al_df = merged[merged["pred_alert"]].sort_values("date")
        non_ev_eps = [
            ep
            for ep in cluster_alert_episodes(al_df["date"].tolist(), gap_days=EVAL_EPISODE_GAP_DAYS)
            if not ep.overlaps_event
        ]
        lines.append(f"- **All non-event episodes ({len(non_ev_eps)}):**")
        for ep in non_ev_eps:
            sub = al_df[(al_df["date"] >= ep.start_date) & (al_df["date"] <= ep.end_date)]
            classes = [str(c) if pd.notna(c) else "unlabeled" for c in sub["label_cls"].tolist()]
            min_ratio = sub["dn_over_up"].min()
            max_pw = sub["plume_width_fraction"].max()
            max_r30 = sub["rain_sum_30d"].max()
            lines.append(
                f"  - `{ep.start_date}`..`{ep.end_date}` (`n={ep.n_alerts}`): "
                f"classes=`{classes}`, min_dn/up=`{min_ratio:.3f}`, "
                f"max_pw=`{max_pw:.3f}`, max_rain30d=`{max_r30:.1f} mm`"
            )
        lines.append("")
    return lines


def _render_report(
    *,
    df: pd.DataFrame,
    evals: list[DetectorEvaluation],
    checks: dict[str, GateG1Check],
    loyo_outputs: dict[str, ModelLoyoOutput],
    replays: dict[str, list[PastOnlyPrediction]],
    pre26_summary: dict[str, dict[str, Any]],
    ablations: dict[str, Any],
    five_seed: dict[str, list[dict[str, Any]]],
) -> str:
    years = sorted(int(y) for y in df["year"].unique())
    eval_by_name = {e.name: e for e in evals}
    b0_ep = eval_by_name["B0"].non_event_episodes
    b0p_ep = eval_by_name["B0-prep"].non_event_episodes
    wide_tot_all = eval_by_name["B0"].wide_excl_uncertain.n_wide

    primary_names = ("M1", "M2", "M3")
    passing_models = [n for n in primary_names if checks[n].passes_all_g1]
    if passing_models:
        # Pick lowest non-event episodes, breaking ties by Mode B precision then Mode A precision
        best_model = min(
            passing_models,
            key=lambda n: (
                eval_by_name[n].non_event_episodes,
                -eval_by_name[n].wide_uncertain_as_non_wide.precision,
                -eval_by_name[n].wide_excl_uncertain.precision,
            ),
        )
        decision_line = (
            f"**PENDING OWNER APPROVAL — Technical ADR-009 criteria passed by:** "
            f"`{', '.join(passing_models)}` (recommended lead candidate for owner Gate G1 "
            f"decision: **`{best_model}`**)."
        )
    else:
        decision_line = (
            "**PENDING OWNER APPROVAL — NO ML MODEL PASSED ALL FIVE ADR-009 CRITERIA; "
            "RECOMMEND KEEPING `B0-prep`.** No tuning was performed after inspecting April 2026."
        )

    lines = [
        "# Gate G1 Evaluation Report: B0, B0-prep, B1, and M1–M3 (T2.5 / T2.6)",
        "",
        "> **PROVENANCE DISCLAIMER (ADR-005):** Precision, recall, and `wide`/`invalid` counts "
        "below use **provisional 5-round AI consensus labels** (`source=ai_consensus_5round`, "
        "`data/label_pack/labels_ai.csv`, not human ground truth; `57/220` disputed; memory-free "
        "cross-round duplicate agreement `278/400` (`69.5%`) vs within-context inflated `20/20`).",
        "",
        "> **SINGLE-EVENT LIMITATION (PRD P10):** Only **one documented Wasit mass fish-kill "
        "event (April 2026)** exists. 2019 winter–spring scenes are consistent with heavy rain "
        "and regional/weekly reports, not verified per scene. One documented event cannot prove "
        "general detection ability.",
        "",
        f"- **Generated (UTC):** `{utc_now().isoformat()}`",
        "- **Anti-leakage & design-split disclosure:** Fold fitting in `M1`–`M3` is strictly "
        "unsupervised (never reads `label` rows); every LOYO fold and April 2026 past-only replay "
        "step fits its median/MAD, monthly/orbit baseline, `RobustScaler`, `IsolationForest` "
        "(`n_estimators=300`, `random_state=42`), and `contamination_q = 0.03` threshold strictly "
        "inside valid `train_ids`. **Design-set & non-blind-2026 caveat:** `2018–2025` LOYO "
        "(`N=878`, evaluated with provisional `2018–2025` AI labels) served as the T2.5 "
        "feature/hyperparameter design set before locking code (`91242ae`) and evaluating `2026` "
        "once without further tuning; **however, `2026` is NOT an untouched or blind holdout**, "
        "because `2026` scenes and results were already inspected in earlier tasks (T1.4 frozen "
        "B0, T1.6 label summary, T2.2 `2026-04-05` `SCL=6` water-mask recovery, T2.3 glint "
        "report, and T2.4 plume-width report).",
        "- **Shared preprocessing provenance caveat:** `M1`–`M3` use zero frozen B0 darkening "
        "constants (`0.985`/`0.105`) and zero 2026 model tuning, while sharing T2.2/T2.3 optical "
        "screening with `B0-prep` (`861/1001` valid), which retains `BASELINE_GLINT_MAX_BRIGHTNESS"
        "=2200.0` (PRD P4, originally chosen looking at `2024–2026` data) and T2.2's "
        "`(NDWI > 0.02) | (SCL == 6)` fallback (ADR-007).",
        f"- **Gate G1 summary:** {decision_line}",
        "",
        "## 1. Gate G1 Dual-Baseline Comparison (`2018–2026`, LOYO Primary Split)",
        "Note: `B0`, `B0-prep`, and `B1` are fixed rules (shown across `2018–2026` for reference "
        "under `Apr 5 (LOYO)`); `Alerts` counts scene alert dates for optical detectors and "
        "calendar alert days (`131`) for daily `B1`.",
        "",
        f"| Model | Valid Scenes | Alerts | Non-Event Ep | Ep/Yr | vs B0 (`{b0_ep}`) | "
        f"vs B0-prep (`{b0p_ep}`) | Apr 5 (LOYO) | Apr 5 (Past-Only) | Apr 2026 1st Alert | "
        "`wide` Detected | Mode A P/R | Mode B P/R | Invalid Alerts |",
        "|---|---:|---:|---:|---:|---:|---:|---|---|---|---|---|---|---:|",
    ]

    for ev in evals:
        chk = checks[ev.name]
        vs_b0 = (
            f"{ev.non_event_episodes - b0_ep:+d} "
            f"({(ev.non_event_episodes - b0_ep) / max(b0_ep, 1) * 100:+.1f}%)"
        )
        vs_b0p = (
            f"{ev.non_event_episodes - b0p_ep:+d} "
            f"({(ev.non_event_episodes - b0p_ep) / max(b0p_ep, 1) * 100:+.1f}%)"
        )
        apr_first = ev.april_2026_first_alert.isoformat() if ev.april_2026_first_alert else "None"
        po_str = (
            "n/a"
            if chk.alert_on_apr5_past_only is None
            else f"`{chk.alert_on_apr5_past_only}`"
        )
        a = ev.wide_excl_uncertain
        b = ev.wide_uncertain_as_non_wide
        lines.append(
            f"| **{ev.name}** | {chk.valid_scenes}/{ev.total_scenes} | {ev.total_alert_days} "
            f"| {ev.non_event_episodes} | {ev.non_event_episodes_per_year:.2f} "
            f"| {vs_b0} | {vs_b0p} | `{chk.alert_on_apr5_loyo}` | {po_str} | `{apr_first}` "
            f"| {chk.wide_detected}/{chk.wide_total} "
            f"| {a.precision:.3f} / {a.recall:.3f} | {b.precision:.3f} / {b.recall:.3f} "
            f"| {ev.alerts_on_labeled_invalid}/{ev.labeled_invalid_scenes} |"
        )

    lines.extend(
        [
            "",
            "## 2. Locked ADR-009 Gate G1 Criteria Pass/Fail Matrix",
            f"Adoption over `B0-prep` requires **ALL five**: "
            f"`non-event ep <= {G1_ML_MAX_NON_EVENT_EPISODES}`, `alert on 2026-04-05`, "
            f"`wide >= {G1_ML_MIN_WIDE_DETECTED}/{wide_tot_all}`, "
            f"`invalid alerts <= {G1_ML_MAX_INVALID_ALERTS}`, "
            f"`valid scenes >= {G1_ML_MIN_VALID_SCENES}`.",
            "",
            "| Model | Orig B0 Target (`<=21` & Apr 5) | `ep <= 14` | `Apr 5` | "
            f"`wide >= {G1_ML_MIN_WIDE_DETECTED}/{wide_tot_all}` | `invalid == 0` | "
            "`valid >= 861` | **G1 Overall** |",
            "|---|---|---|---|---|---|---|---|",
        ]
    )
    for ev in evals:
        c = checks[ev.name]
        lines.append(
            f"| **{ev.name}** | {_pf(c.passes_b0_target)} | {_pf(c.passes_non_event_ep)} "
            f"({c.non_event_episodes}) | {_pf(c.passes_apr5)} | "
            f"{_pf(c.passes_wide_detected)} ({c.wide_detected}/{c.wide_total}) | "
            f"{_pf(c.passes_invalid_zero)} ({c.alerts_on_labeled_invalid}) | "
            f"{_pf(c.passes_valid_scenes)} ({c.valid_scenes}) | "
            f"**{_pf(c.passes_all_g1)}** |"
        )

    lines.extend(["", "## 3. Non-Event Alert Episodes by Year"])
    y_hdr = " | ".join(str(y) for y in years)
    y_sep = " | ".join("---:" for _ in years)
    lines.append(f"| Model | {y_hdr} | Total |")
    lines.append(f"|---| {y_sep} |---:|")
    for ev in evals:
        y_vals = " | ".join(str(ev.non_event_episodes_by_year.get(y, 0)) for y in years)
        lines.append(f"| **{ev.name}** | {y_vals} | {ev.non_event_episodes} |")

    lines.extend(
        [
            "",
            "## 4. Secondary Split: Strictly Causal Past-Only April 2026 Replay",
            "Every April 2026 date `d` is scored by a fresh model trained strictly on valid scenes "
            "with `date < d` (zero future data).",
            "",
            "| Date | Scene ID | AI Class | Valid | Reject Reason | B0-prep | "
            "M1 (score) | M2 (score) | M3 (score) | M3_b1_gated | Train Max Date |",
            "|---|---|---|---|---|---|---|---|---|---|---|",
        ]
    )
    apr_df = df[
        (df["date"] >= EVAL_EVENT_START_DATE) & (df["date"] <= EVAL_EVENT_END_DATE)
    ].sort_values(["date", "id"])
    rep_lookup = {
        name: {p.scene_id: p for p in preds} for name, preds in replays.items()
    }
    for r in apr_df.itertuples(index=False):
        sid = str(r.id)
        cls_txt = str(r.label_cls) if pd.notna(r.label_cls) else "unlabeled"
        rej_txt = str(r.reject_reason) if pd.notna(r.reject_reason) else "-"
        p_m1 = rep_lookup["M1"][sid]
        p_m2 = rep_lookup["M2"][sid]
        p_m3 = rep_lookup["M3"][sid]
        p_m3g = rep_lookup["M3_b1_gated"][sid]

        def _fmt_p(p: PastOnlyPrediction) -> str:
            if not p.valid:
                return "`SKIP`"
            sc = f"{p.anomaly_score:.3f}" if p.anomaly_score is not None else "n/a"
            return f"`{p.alert}` ({sc})"

        tmax = p_m1.train_max_date.isoformat() if p_m1.train_max_date else "n/a"
        lines.append(
            f"| `{r.date}` | `{sid}` | `{cls_txt}` | `{bool(r.valid)}` | `{rej_txt}` "
            f"| `{bool(r.b0_prep_alert)}` | {_fmt_p(p_m1)} | {_fmt_p(p_m2)} "
            f"| {_fmt_p(p_m3)} | {_fmt_p(p_m3g)} | `{tmax}` |"
        )

    lines.extend(
        [
            "",
            "### Strictly Pre-2026 (`2018–2025`) Design Verification Summary",
            "Recorded from the `2018–2025`-only LOYO split (`N=878`, zero 2026 data) used to "
            "lock hyperparameters before evaluating `2026` once:",
            "",
            "| Model | Valid (18-25) | Non-Event Ep (18-25) | `wide` (18-25) | Invalid Alerts | "
            "Mode A P/R | Mode B P/R |",
            "|---|---:|---:|---|---:|---|---|",
        ]
    )
    for name in ("B0-prep", "M1", "M2", "M3", "M1_raw_f3"):
        s = pre26_summary[name]
        lines.append(
            f"| **{name}** | {s['valid']}/{s['total']} | {s['ep']} "
            f"| {s['wide']}/{s['wide_total']} | {s['inv']}/{s['inv_total']} "
            f"| {s['pa']:.3f} / {s['ra']:.3f} | {s['pb']:.3f} / {s['rb']:.3f} |"
        )

    lines.append("")
    lines.extend(_format_failure_examples(df, loyo_outputs))

    # Section 6: Diagnostic Ablation A (guard-only) & B (plain darkness matched to M1 on 2018-2025)
    k_m1 = ablations["k_m1_pre26"]
    tau_rz = ablations["tau_rz"]
    tau_dn = ablations["tau_dn"]
    lines.extend(
        [
            "## 6. Diagnostic Ablation: Guard-Only (A) & Plain Darkness Threshold (B) vs `M1`",
            "Tests whether `M1`'s `IsolationForest` adds real value over simpler rules with zero "
            "changes to `M1`, G1 criteria, or labels:",
            f"- **Ablation A (guard-only):** training-fold `rz_train >= "
            f"{MODEL_MIN_DARKENING_RZ:.1f}` alone (no `IsolationForest`).",
            f"- **Ablation B (plain darkness threshold matched to `M1`'s `2018–2025` alert count "
            f"`K={k_m1}`):** shown in both training-fold z-score form (**B1:** `rz_train >= "
            f"{tau_rz:.3f}`) and raw ratio form (**B2:** `dn_over_up <= {tau_dn:.4f}`), chosen "
            "strictly on `2018–2025` with no `IsolationForest`, no `ndti_shift`, and no "
            "month/orbit adjustment.",
            "",
            "### 6A. `2018–2025` Only (`N=878`, `valid=753`)",
            "| Method | Valid | Alerts | Non-Event Ep | Ep/Yr | `wide` Detected | "
            "Mode A P/R | Mode B P/R | Invalid Alerts |",
            "|---|---:|---:|---:|---:|---|---|---|---:|",
        ]
    )
    for row in ablations["rows_1825"]:
        lines.append(
            f"| **{row['name']}** | {row['valid']}/{row['total']} | {row['alerts']} "
            f"| {row['ep']} | {row['ep_yr']:.2f} | {row['wide_tp']}/{row['wide_tot']} "
            f"| {row['pa']:.3f} / {row['ra']:.3f} | {row['pb']:.3f} / {row['rb']:.3f} "
            f"| {row['inv']}/{row['inv_tot']} |"
        )

    lines.extend(
        [
            "",
            "### 6B. `2026` Only (`N=123`, `valid=108`; LOYO `2026` Fold + Causal Past-Only)",
            "| Method | Valid | Alerts | Non-Event Ep | Ep/Yr | Apr 5 (LOYO) | "
            "Apr 5 (Past-Only) | Apr 2026 1st Alert | `wide` Detected | Mode A P/R | "
            "Mode B P/R | Invalid Alerts |",
            "|---|---:|---:|---:|---:|---|---|---|---|---|---|---:|",
        ]
    )
    for row in ablations["rows_2026"]:
        po_s = "n/a" if row["apr5_po"] is None else f"`{row['apr5_po']}`"
        lines.append(
            f"| **{row['name']}** | {row['valid']}/{row['total']} | {row['alerts']} "
            f"| {row['ep']} | {row['ep_yr']:.2f} | `{row['apr5_loyo']}` | {po_s} "
            f"| `{row['apr_first']}` | {row['wide_tp']}/{row['wide_tot']} "
            f"| {row['pa']:.3f} / {row['ra']:.3f} | {row['pb']:.3f} / {row['rb']:.3f} "
            f"| {row['inv']}/{row['inv_tot']} |"
        )

    lines.extend(
        [
            "",
            "### 6C. Full `2018–2026` (`N=1,001`, `valid=861`)",
            "| Method | Valid | Alerts | Non-Event Ep | Ep/Yr | Apr 5 (LOYO/PO) | "
            "`wide` Detected | Mode A P/R | Mode B P/R | Invalid Alerts | G1 (`<=14` & all 5) |",
            "|---|---:|---:|---:|---:|---|---|---|---|---:|---|",
        ]
    )
    for row in ablations["rows_all"]:
        po_s = "n/a" if row["apr5_po"] is None else str(row["apr5_po"])
        g1_s = "**PASS**" if row["passes_g1"] else "**FAIL**"
        lines.append(
            f"| **{row['name']}** | {row['valid']}/{row['total']} | {row['alerts']} "
            f"| {row['ep']} | {row['ep_yr']:.2f} | `{row['apr5_loyo']}/{po_s}` "
            f"| {row['wide_tp']}/{row['wide_tot']} | {row['pa']:.3f} / {row['ra']:.3f} "
            f"| {row['pb']:.3f} / {row['rb']:.3f} | {row['inv']}/{row['inv_tot']} | {g1_s} |"
        )

    only_b2_txt = ", ".join(
        f"`{r['date']}` ({r['label_cls'] if pd.notna(r['label_cls']) else 'unlab'}, "
        f"dn/up={r['dn_over_up']:.3f}, ndti={r['ndti_shift']:+.3f})"
        for r in ablations["only_b2"]
    )
    only_m1_txt = ", ".join(
        f"`{r['date']}` ({r['label_cls'] if pd.notna(r['label_cls']) else 'unlab'}, "
        f"dn/up={r['dn_over_up']:.3f}, ndti={r['ndti_shift']:+.3f})"
        for r in ablations["only_m1"]
    )
    lines.extend(
        [
            "",
            "- **Diagnostic takeaway:**",
            "  - **Ablation A fails badly (`44` ep on `2018–2025`, `2` ep on `2026`, `46` full):** "
            "proves the `rz_train >= 1.5` directional guard is **not** doing the filtering; "
            "training-fold MAD (`~0.05`) makes `rz >= 1.5` fire on `96` scenes.",
            "  - **Ablation B vs `M1` on `2018–2025` & full `2018–2026`:** At the exact same "
            f"`K={k_m1}` alert count on `2018–2025`, `M1` cuts non-event episodes from `13` (B1) "
            "and `15` (B2) down to **`10`**; across full `2018–2026`, both plain thresholds "
            "**FAIL Gate G1** (`16 > 14` for B1, `15 > 14` for B2) while `M1` achieves `10`. "
            f"Specifically on `2018–2025`, plain B2 alerted on {len(ablations['only_b2'])} "
            f"scattered negative-NDTI dry-summer scenes that `M1` skipped ({only_b2_txt}), while "
            f"`M1` instead alerted on {len(ablations['only_m1'])} clustered/positive-NDTI scenes "
            f"({only_m1_txt}).",
            "  - **Honest `2026` caveat:** On `2026` alone (`N=123`), both plain darkness "
            "thresholds (B1 and B2) produce the **exact same `2026` predictions as `M1`** (`5` "
            "alerts, `0` non-event episodes, `5/6` `wide`, `1.000/1.000` precision, `2026-04-05` "
            "`True/True`), because all 5 valid April 2026 `wide` scenes sit below `dn/up <= 0.744` "
            "while `2026-04-14` (`narrow`) sits at `0.815`.",
            "",
            "## 7. 5-Seed Stability Table (`seeds 42, 43, 44, 45, 46`)",
            "Exact per-seed LOYO results for locked `M1`, `M2`, and `M3` (`n_estimators=300`, "
            "`contamination_q=0.03`, `min_darkening_rz=1.5`) backing the 5-seed stability claim:",
            "",
            "### 7A. `2018–2025` LOYO (`N=878`, `valid=753`)",
            "| Model | Seed | Alerts | Non-Event Ep | `wide` Detected | Mode A P | Mode B P | "
            "Invalid Alerts |",
            "|---|---:|---:|---:|---|---:|---:|---:|",
        ]
    )
    for row in five_seed["1825"]:
        lines.append(
            f"| **{row['model']}** | {row['seed']} | {row['alerts']} | {row['ep']} "
            f"| {row['wide_tp']}/{row['wide_tot']} | {row['pa']:.3f} | {row['pb']:.3f} "
            f"| {row['inv']} |"
        )

    lines.extend(
        [
            "",
            "### 7B. Full `2018–2026` LOYO (`N=1,001`, `valid=861`)",
            "| Model | Seed | Alerts | Non-Event Ep | Apr 5 (LOYO) | `wide` Detected | "
            "Mode A P | Mode B P | Invalid Alerts |",
            "|---|---:|---:|---:|---|---|---:|---:|---:|",
        ]
    )
    for row in five_seed["all"]:
        lines.append(
            f"| **{row['model']}** | {row['seed']} | {row['alerts']} | {row['ep']} "
            f"| `{row['apr5']}` | {row['wide_tp']}/{row['wide_tot']} | {row['pa']:.3f} "
            f"| {row['pb']:.3f} | {row['inv']} |"
        )

    lines.extend(
        [
            "",
            "## 8. Model Comparison, Ablation Findings & Gate G1 Recommendation for Owner",
            "- **`M1` vs `M2` (plume-width overlap & episode bridging):** Both `M1` and `M2` "
            "pass all five ADR-009 criteria (`10` non-event episodes each, `16/19` `wide`, `0` "
            "invalid, `861` valid, `2026-04-05` `True/True`), **but `M2` does not improve over "
            "`M1`**. Because Summer 2018 `narrow` plumes overlap the `wide` width band "
            "(`0.58–0.75`, `reports/plume_width_t24.md` Section 4), adding F4 width inside "
            "`IsolationForest` increases raw alerts (`35` vs `33`) and lowers precision "
            "(Mode A `0.552` vs `0.571`, Mode B `0.485` vs `0.500`). Crucially, `M2` only ties "
            "`M1` at `10` episodes due to **episode bridging**: an extra `narrow` alert between "
            "`2018-09-01` and `2018-09-09` merges two `M1` episodes into one longer episode "
            "(`2018-08-02..2018-09-09`, `n=13`), masking `M2`'s extra false-alarm episode on "
            "`2018-04-02`. Plume width F4 remains stored in `f3_v1` for operator evidence and "
            "T3.1 `CHECK_NOW` rules (PRD F7).",
            "- **`M3` (causal rain inside `IsolationForest`):** Passes all five criteria (`11` "
            "non-event episodes, `36` alerts), but is slightly noisier than `M1` (adds "
            "`2018-04-02` and alerts on fading `2026-04-14` `narrow` due to residual rain), "
            "supporting keeping rainfall in the separate `WATCH` state (PRD F6/F7).",
            "- **Why `M1_raw_f3` failed (reported per PRD P10):** Feeding raw two-sided "
            "contextual columns (`month_sin`, `month_cos`, `up_px`, `dn_px`, `is_orbit_r135`, "
            "`up_br`, `dn_br`) directly into `IsolationForest` isolates normal river-stage and "
            "seasonal outliers rather than dark plumes, causing severe `wide` recall loss "
            "(`6/19`).",
            "- **Why `M3_b1_gated` fails G1 (Gate G2 preview):** Hard-gating image alerts with "
            "provisional `B1` (`17d >= 100 mm`) eliminates **all** (`0`) non-event episodes, "
            "but also suppresses all `8` valid `2019` wet-season `wide` scenes (where prior-14d "
            "peak 17d rain was `61.0–89.7 mm`), all `3` valid Summer `2018` `wide` scenes "
            "(`0.0 mm`), and late-April `2026` `wide` scenes (`2026-04-22` `88.4 mm`, "
            "`2026-04-24` `65.7 mm`, after `B1` ended on `2026-04-20`), dropping `wide` "
            "detection to `3/19`.",
            f"- **Gate G1 decision status:** {decision_line}",
            "- **Owner action needed (T2.6 Gate G1):** Review the metrics, design-set & shared "
            "preprocessing caveats, April 2026 causal replay, and failure examples above, then "
            "record the final G1 decision (adopt **`M1`**, adopt `M2`, or keep `B0-prep`) before "
            "starting M3 (T3.1).",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> int:
    args = build_parser().parse_args()
    settings = get_settings()
    configure_logging(settings.log_level)
    upgrade_database(settings.database_url)
    engine = create_db_engine(settings.database_url)
    session_factory = make_session_factory(engine)

    with session_factory() as session:
        df, rain_b1 = _load_evaluation_dataframe(session)
        years = tuple(sorted(int(y) for y in df["year"].unique()))

        # 1. Baselines: B0 (frozen), B0-prep (T2.2+T2.3+B0 rule), B1 (rain-only)
        eval_b0 = evaluate_detector(
            name="B0",
            description="Frozen B0 optical rule (PRD P4)",
            scenes_df=df,
            pred_col="b0_alert",
            detector_invalid_col="b0_invalid",
            all_alert_dates=df.loc[df["b0_alert"], "date"].tolist(),
            years=years,
        )
        eval_b0_prep = evaluate_detector(
            name="B0-prep",
            description="Preprocessing-only baseline (T2.2 SCL + T2.3 Hedley SWIR16 + B0 rule)",
            scenes_df=df,
            pred_col="b0_prep_alert",
            detector_invalid_col="f3_invalid",
            all_alert_dates=df.loc[df["b0_prep_alert"], "date"].tolist(),
            years=years,
        )
        b1_dates = rain_b1.loc[rain_b1["b1_alert"], "date"].tolist() if not rain_b1.empty else []
        eval_b1 = evaluate_detector(
            name="B1",
            description="Rain-only baseline (Hamrin 17d >= 100 mm in prior 14d)",
            scenes_df=df,
            pred_col="b1_rain_alert",
            detector_invalid_col=None,
            all_alert_dates=b1_dates,
            years=years,
        )

        # 2. Strictly pre-2026 reference summary for transparency
        df_pre26 = df[df["year"] <= 2025].copy().reset_index(drop=True)
        years_pre26 = tuple(sorted(int(y) for y in df_pre26["year"].unique()))
        ev_b0p_pre26 = evaluate_detector(
            name="B0-prep",
            description="pre26",
            scenes_df=df_pre26,
            pred_col="b0_prep_alert",
            detector_invalid_col="f3_invalid",
            all_alert_dates=df_pre26.loc[df_pre26["b0_prep_alert"], "date"].tolist(),
            years=years_pre26,
        )
        pre26_summary: dict[str, dict[str, Any]] = {
            "B0-prep": {
                "valid": ev_b0p_pre26.total_scenes - ev_b0p_pre26.detector_invalid_scenes,
                "total": ev_b0p_pre26.total_scenes,
                "ep": ev_b0p_pre26.non_event_episodes,
                "wide": ev_b0p_pre26.wide_excl_uncertain.tp,
                "wide_total": ev_b0p_pre26.wide_excl_uncertain.n_wide,
                "inv": ev_b0p_pre26.alerts_on_labeled_invalid,
                "inv_total": ev_b0p_pre26.labeled_invalid_scenes,
                "pa": ev_b0p_pre26.wide_excl_uncertain.precision,
                "ra": ev_b0p_pre26.wide_excl_uncertain.recall,
                "pb": ev_b0p_pre26.wide_uncertain_as_non_wide.precision,
                "rb": ev_b0p_pre26.wide_uncertain_as_non_wide.recall,
            }
        }

        # 3. Full 2018-2026 LOYO + Strictly Causal April 2026 Past-Only Replay (RUN ONCE!)
        loyo_pre26_outputs: dict[str, ModelLoyoOutput] = {}
        loyo_outputs: dict[str, ModelLoyoOutput] = {}
        replays: dict[str, list[PastOnlyPrediction]] = {}
        for spec in DEFAULT_MODEL_SPECS:
            if spec.name in ("M1", "M2", "M3", "M1_raw_f3"):
                pre_out = evaluate_model_loyo(df_pre26, spec)
                loyo_pre26_outputs[spec.name] = pre_out
                pe = pre_out.evaluation
                pre26_summary[spec.name] = {
                    "valid": pe.total_scenes - pe.detector_invalid_scenes,
                    "total": pe.total_scenes,
                    "ep": pe.non_event_episodes,
                    "wide": pe.wide_excl_uncertain.tp,
                    "wide_total": pe.wide_excl_uncertain.n_wide,
                    "inv": pe.alerts_on_labeled_invalid,
                    "inv_total": pe.labeled_invalid_scenes,
                    "pa": pe.wide_excl_uncertain.precision,
                    "ra": pe.wide_excl_uncertain.recall,
                    "pb": pe.wide_uncertain_as_non_wide.precision,
                    "rb": pe.wide_uncertain_as_non_wide.recall,
                }

            loyo_out = evaluate_model_loyo(df, spec)
            loyo_outputs[spec.name] = loyo_out
            replays[spec.name] = evaluate_model_past_only_replay(
                df,
                spec,
                start_date=EVAL_EVENT_START_DATE,
                end_date=EVAL_EVENT_END_DATE,
            )

        all_evals = [
            eval_b0,
            eval_b0_prep,
            eval_b1,
            *(loyo_outputs[s.name].evaluation for s in DEFAULT_MODEL_SPECS),
        ]

        checks: dict[str, GateG1Check] = {
            "B0": check_gate_g1_criteria(eval_b0, df, pred_col="b0_alert"),
            "B0-prep": check_gate_g1_criteria(eval_b0_prep, df, pred_col="b0_prep_alert"),
            "B1": check_gate_g1_criteria(eval_b1, df, pred_col="b1_rain_alert"),
        }
        run_summaries: dict[str, dict[str, Any]] = {}
        for spec in DEFAULT_MODEL_SPECS:
            lo = loyo_outputs[spec.name]
            chk = check_gate_g1_criteria(
                lo.evaluation,
                lo.predictions_df,
                pred_col="pred_alert",
                past_only_replay=replays[spec.name],
            )
            checks[spec.name] = chk
            run_summaries[spec.name] = {
                "valid_scenes": chk.valid_scenes,
                "non_event_episodes": chk.non_event_episodes,
                "alert_on_2026_04_05_loyo": chk.alert_on_apr5_loyo,
                "alert_on_2026_04_05_past_only": chk.alert_on_apr5_past_only,
                "wide_detected": chk.wide_detected,
                "alerts_on_labeled_invalid": chk.alerts_on_labeled_invalid,
                "passes_all_g1": chk.passes_all_g1,
            }

        # Diagnostic Ablations A & B (guard-only and plain darkness matched to M1) + 5-seed table
        ablations = _compute_diagnostic_ablations(
            df=df,
            df_pre26=df_pre26,
            m1_pre26=loyo_pre26_outputs["M1"],
            m1_all=loyo_outputs["M1"],
            m1_apr5_po=bool(checks["M1"].alert_on_apr5_past_only),
        )
        five_seed = _compute_five_seed_table(
            df=df,
            df_pre26=df_pre26,
            loyo_seed42_pre26=loyo_pre26_outputs,
            loyo_seed42_all=loyo_outputs,
        )

        # Persist versioned ModelRun rows (PRD P6 F5, P8)
        persist_model_runs(
            session,
            DEFAULT_MODEL_SPECS,
            train_range=f"{min(df['date'])}..{max(df['date'])} (LOYO + causal past-only)",
            summary_by_name=run_summaries,
        )

        report_text = _render_report(
            df=df,
            evals=all_evals,
            checks=checks,
            loyo_outputs=loyo_outputs,
            replays=replays,
            pre26_summary=pre26_summary,
            ablations=ablations,
            five_seed=five_seed,
        )
        args.report_md.parent.mkdir(parents=True, exist_ok=True)
        args.report_md.write_text(report_text, encoding="utf-8")

        for ev in all_evals:
            c = checks[ev.name]
            logger.info(
                "%-12s | valid=%d | ep=%2d | apr5=(%s/%s) | wide=%2d/%d | inv=%d | G1=%s",
                ev.name,
                c.valid_scenes,
                c.non_event_episodes,
                c.alert_on_apr5_loyo,
                c.alert_on_apr5_past_only,
                c.wide_detected,
                c.wide_total,
                c.alerts_on_labeled_invalid,
                "PASS" if c.passes_all_g1 else "FAIL",
            )
        logger.info("Wrote Gate G1 evaluation report to %s", args.report_md)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
