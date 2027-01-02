"""Unsupervised anomaly detection models M1-M3 and Gate G1 evaluator (T2.5, T2.6, PRD F5/P10).

Strict anti-leakage contract:
- Every statistic (median, MAD, monthly/orbit baseline, RobustScaler, IsolationForest, and
  anomaly score quantile threshold) is fitted strictly inside `train_ids` for each LOYO fold
  or past-only replay step (`date < test_date`).
- Training is strictly unsupervised (never reads `label` rows).
- Scenes with `valid=False` always output `alert=False`.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import RobustScaler
from sqlalchemy.orm import Session

from tpw.config import (
    EVAL_EPISODE_GAP_DAYS,
    EVAL_EVENT_END_DATE,
    EVAL_EVENT_START_DATE,
    EVAL_TARGET_FIRST_ALERT_DATE,
    G1_B0_MAX_NON_EVENT_EPISODES,
    G1_ML_MAX_INVALID_ALERTS,
    G1_ML_MAX_NON_EVENT_EPISODES,
    G1_ML_MIN_VALID_SCENES,
    G1_ML_MIN_WIDE_DETECTED,
    MODEL_CONTAMINATION_Q,
    MODEL_MIN_DARKENING_RZ,
    MODEL_N_ESTIMATORS,
    MODEL_RANDOM_STATE,
)
from tpw.db.models import ModelRun, utc_now
from tpw.model.eval import (
    DetectorEvaluation,
    evaluate_detector,
    make_loyo_splits,
    make_past_only_splits,
)

M1_FEATURES: tuple[str, ...] = (
    "darkening_pos",
    "seasonal_darkening_pos",
    "ndti_shift_pos",
)
M2_FEATURES: tuple[str, ...] = M1_FEATURES + (
    "plume_width_fraction",
    "contiguous_width_fraction",
    "west_half_dark_fraction",
    "east_half_dark_fraction",
)
M3_FEATURES: tuple[str, ...] = M2_FEATURES + (
    "log_rain_17d",
    "log_rain_30d",
)
M1_RAW_F3_FEATURES: tuple[str, ...] = (
    "dn_over_up",
    "ndti_shift",
    "up_br",
    "dn_br",
    "up_px",
    "dn_px",
    "month_sin",
    "month_cos",
    "is_orbit_r135",
)


@dataclass(frozen=True, slots=True)
class ModelSpec:
    """Versioned unsupervised anomaly detector specification (PRD P6 F5)."""

    name: str
    run_id: str
    description: str
    features: tuple[str, ...]
    contamination_q: float = MODEL_CONTAMINATION_Q
    min_darkening_rz: float = MODEL_MIN_DARKENING_RZ
    n_estimators: int = MODEL_N_ESTIMATORS
    random_state: int = MODEL_RANDOM_STATE
    require_b1_rain_gate: bool = False
    is_ablation: bool = False

    def to_params_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "algorithm": "IsolationForest",
            "scaler": "RobustScaler",
            "features": list(self.features),
            "contamination_q": self.contamination_q,
            "min_darkening_rz": self.min_darkening_rz,
            "n_estimators": self.n_estimators,
            "random_state": self.random_state,
            "require_b1_rain_gate": self.require_b1_rain_gate,
            "is_ablation": self.is_ablation,
        }


DEFAULT_MODEL_SPECS: tuple[ModelSpec, ...] = (
    ModelSpec(
        name="M1",
        run_id="m1_iforest_v1",
        description=(
            "IsolationForest on directional optical F3 features "
            "(darkening, month/orbit-adjusted darkening, NDTI turbidity shift; no width, no rain)"
        ),
        features=M1_FEATURES,
    ),
    ModelSpec(
        name="M2",
        run_id="m2_iforest_v1",
        description="M1 + T2.4 cross-river plume width F4 features (no rain)",
        features=M2_FEATURES,
    ),
    ModelSpec(
        name="M3",
        run_id="m3_iforest_v1",
        description="M2 + causal Hamrin rainfall features (log1p 17d & 30d sums)",
        features=M3_FEATURES,
    ),
    ModelSpec(
        name="M1_raw_f3",
        run_id="m1_raw_f3_ablation_v1",
        description=(
            "Failure ablation: IsolationForest on raw untransformed 9-feature F3 vector "
            "(directional guard rz >= 0)"
        ),
        features=M1_RAW_F3_FEATURES,
        min_darkening_rz=0.0,
        is_ablation=True,
    ),
    ModelSpec(
        name="M3_b1_gated",
        run_id="m3_b1_gated_ablation_v1",
        description="Diagnostic G2 preview: M2 hard-gated by B1 rain flag (17d >= 100 mm)",
        features=M2_FEATURES,
        require_b1_rain_gate=True,
        is_ablation=True,
    ),
)


@dataclass(frozen=True, slots=True)
class FittedFoldDetector:
    """Fold-local fitted scaler, IsolationForest, and strictly training-derived statistics."""

    spec: ModelSpec
    train_median_ratio: float
    train_mad_ratio: float
    train_median_ndti: float
    month_orbit_medians: dict[tuple[int, int], float]
    month_medians: dict[int, float]
    scaler: RobustScaler
    model: IsolationForest
    score_threshold: float
    n_train_valid: int
    train_min_date: date
    train_max_date: date

    def build_feature_matrix(self, df: pd.DataFrame) -> np.ndarray:
        """Transform a valid scene DataFrame into the model's feature matrix using train stats."""
        cols: list[np.ndarray] = []
        ratios = df["dn_over_up"].to_numpy(dtype=float)
        ndti_vals = df["ndti_shift"].to_numpy(dtype=float)
        for col in self.spec.features:
            if col == "darkening_pos":
                vals = np.maximum(0.0, self.train_median_ratio - ratios)
            elif col == "seasonal_darkening_pos":
                months = df["month"].astype(int).tolist()
                orbits = df["is_orbit_r135"].astype(int).tolist()
                expected = np.array(
                    [
                        self.month_orbit_medians.get(
                            (m, o), self.month_medians.get(m, self.train_median_ratio)
                        )
                        for m, o in zip(months, orbits, strict=True)
                    ],
                    dtype=float,
                )
                vals = np.maximum(0.0, expected - ratios)
            elif col == "ndti_shift_pos":
                vals = np.maximum(0.0, ndti_vals - self.train_median_ndti)
            elif col == "log_rain_17d":
                raw = df["rain_sum_17d"].fillna(0.0).to_numpy(dtype=float)
                vals = np.log1p(np.maximum(0.0, raw))
            elif col == "log_rain_30d":
                raw = df["rain_sum_30d"].fillna(0.0).to_numpy(dtype=float)
                vals = np.log1p(np.maximum(0.0, raw))
            else:
                vals = df[col].to_numpy(dtype=float)
            cols.append(vals)
        return np.column_stack(cols)

    def score_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """Score scenes without mutating any training state; invalid scenes never alert."""
        out = pd.DataFrame(
            {
                "anomaly_score": np.nan,
                "train_rz_dark": np.nan,
                "alert": False,
            },
            index=df.index,
        )
        valid_mask = df["valid"].astype(bool)
        if not bool(valid_mask.any()):
            return out

        sub = df.loc[valid_mask]
        x_raw = self.build_feature_matrix(sub)
        x_scaled = self.scaler.transform(x_raw)
        scores = self.model.score_samples(x_scaled)

        ratios = sub["dn_over_up"].to_numpy(dtype=float)
        rz_dark = (self.train_median_ratio - ratios) / max(self.train_mad_ratio, 1e-6)
        alerts = (scores <= self.score_threshold) & (rz_dark >= self.spec.min_darkening_rz)
        if self.spec.require_b1_rain_gate:
            b1_flags = sub["b1_rain_alert"].astype(bool).to_numpy()
            alerts = alerts & b1_flags

        out.loc[valid_mask, "anomaly_score"] = np.round(scores, 6)
        out.loc[valid_mask, "train_rz_dark"] = np.round(rz_dark, 4)
        out.loc[valid_mask, "alert"] = alerts
        return out


@dataclass(frozen=True, slots=True)
class ModelLoyoOutput:
    """Out-of-fold LOYO predictions and PRD P10 evaluation for one model."""

    spec: ModelSpec
    evaluation: DetectorEvaluation
    predictions_df: pd.DataFrame
    fold_train_counts: dict[int, int]


@dataclass(frozen=True, slots=True)
class PastOnlyPrediction:
    """Single causal past-only replay prediction (strictly train_date < test_date)."""

    test_date: date
    scene_id: str
    valid: bool
    reject_reason: str | None
    label_cls: str | None
    anomaly_score: float | None
    train_rz_dark: float | None
    alert: bool
    n_train_valid: int
    train_max_date: date | None


@dataclass(frozen=True, slots=True)
class GateG1Check:
    """Evaluation of a detector against both original B0 target and locked ADR-009 G1 criteria."""

    name: str
    valid_scenes: int
    non_event_episodes: int
    alert_on_apr5_loyo: bool
    alert_on_apr5_past_only: bool | None
    wide_detected: int
    wide_total: int
    alerts_on_labeled_invalid: int
    passes_b0_target: bool
    passes_non_event_ep: bool
    passes_apr5: bool
    passes_wide_detected: bool
    passes_invalid_zero: bool
    passes_valid_scenes: bool
    passes_all_g1: bool


def fit_plume_detector(train_df: pd.DataFrame, spec: ModelSpec) -> FittedFoldDetector:
    """Fit scaler, directional stats, and IsolationForest strictly on valid training rows."""
    valid_train = train_df[train_df["valid"].astype(bool)].copy()
    if len(valid_train) < 10:
        raise ValueError(f"Need at least 10 valid training scenes, got {len(valid_train)}")

    ratios = valid_train["dn_over_up"].to_numpy(dtype=float)
    tr_med_ratio = float(np.median(ratios))
    tr_mad_ratio = float(np.median(np.abs(ratios - tr_med_ratio)) * 1.4826)
    tr_med_ndti = float(np.median(valid_train["ndti_shift"].to_numpy(dtype=float)))

    mo_orb_med = {
        (int(k[0]), int(k[1])): float(v)
        for k, v in valid_train.groupby(["month", "is_orbit_r135"])["dn_over_up"]
        .median()
        .items()
    }
    mo_med = {
        int(k): float(v)
        for k, v in valid_train.groupby("month")["dn_over_up"].median().items()
    }

    placeholder = FittedFoldDetector(
        spec=spec,
        train_median_ratio=tr_med_ratio,
        train_mad_ratio=tr_mad_ratio,
        train_median_ndti=tr_med_ndti,
        month_orbit_medians=mo_orb_med,
        month_medians=mo_med,
        scaler=RobustScaler(),
        model=IsolationForest(
            n_estimators=spec.n_estimators,
            random_state=spec.random_state,
            n_jobs=1,
        ),
        score_threshold=0.0,
        n_train_valid=len(valid_train),
        train_min_date=min(valid_train["date"].tolist()),
        train_max_date=max(valid_train["date"].tolist()),
    )

    x_train = placeholder.build_feature_matrix(valid_train)
    scaler = RobustScaler()
    x_train_s = scaler.fit_transform(x_train)

    iso = IsolationForest(
        n_estimators=spec.n_estimators,
        random_state=spec.random_state,
        n_jobs=1,
    )
    iso.fit(x_train_s)
    train_scores = iso.score_samples(x_train_s)
    threshold = float(np.quantile(train_scores, spec.contamination_q))

    return FittedFoldDetector(
        spec=spec,
        train_median_ratio=tr_med_ratio,
        train_mad_ratio=tr_mad_ratio,
        train_median_ndti=tr_med_ndti,
        month_orbit_medians=mo_orb_med,
        month_medians=mo_med,
        scaler=scaler,
        model=iso,
        score_threshold=threshold,
        n_train_valid=len(valid_train),
        train_min_date=placeholder.train_min_date,
        train_max_date=placeholder.train_max_date,
    )


def evaluate_model_loyo(
    scenes_df: pd.DataFrame,
    spec: ModelSpec,
    *,
    gap_days: int = EVAL_EPISODE_GAP_DAYS,
) -> ModelLoyoOutput:
    """Evaluate a ModelSpec via leave-one-year-out cross-validation with boundary guard."""
    df = scenes_df.copy()
    df["date"] = pd.to_datetime(df["date"]).dt.date
    splits = make_loyo_splits(df, gap_days=gap_days)

    pred_df = pd.DataFrame(
        {
            "id": df["id"].astype(str),
            "date": df["date"],
            "year": df["year"].astype(int),
            "valid": df["valid"].astype(bool),
            "invalid": ~df["valid"].astype(bool),
            "label_cls": df["label_cls"],
            "anomaly_score": np.nan,
            "train_rz_dark": np.nan,
            "pred_alert": False,
        },
        index=df.index,
    )
    fold_train_counts: dict[int, int] = {}

    for sp in splits:
        train_set = set(sp.train_ids)
        test_set = set(sp.test_ids)
        if not train_set.isdisjoint(test_set):
            raise RuntimeError(f"LOYO leakage detected in year {sp.test_year}")

        tr_df = df[df["id"].isin(train_set)]
        te_mask = df["id"].isin(test_set)
        te_df = df.loc[te_mask]

        fitted = fit_plume_detector(tr_df, spec)
        fold_train_counts[sp.test_year] = fitted.n_train_valid
        scored = fitted.score_dataframe(te_df)

        pred_df.loc[te_mask, "anomaly_score"] = scored["anomaly_score"]
        pred_df.loc[te_mask, "train_rz_dark"] = scored["train_rz_dark"]
        pred_df.loc[te_mask, "pred_alert"] = scored["alert"].astype(bool)

    years = tuple(sorted(int(y) for y in pred_df["year"].unique()))
    alert_dates = pred_df.loc[pred_df["pred_alert"], "date"].tolist()
    ev = evaluate_detector(
        name=spec.name,
        description=spec.description,
        scenes_df=pred_df,
        pred_col="pred_alert",
        detector_invalid_col="invalid",
        all_alert_dates=alert_dates,
        years=years,
    )
    return ModelLoyoOutput(
        spec=spec,
        evaluation=ev,
        predictions_df=pred_df,
        fold_train_counts=fold_train_counts,
    )


def evaluate_model_past_only_replay(
    scenes_df: pd.DataFrame,
    spec: ModelSpec,
    *,
    start_date: date = EVAL_EVENT_START_DATE,
    end_date: date = EVAL_EVENT_END_DATE,
) -> list[PastOnlyPrediction]:
    """Run strictly causal past-only replay (every training date strictly < test_date)."""
    df = scenes_df.copy()
    df["date"] = pd.to_datetime(df["date"]).dt.date
    steps = make_past_only_splits(df, start_date=start_date, end_date=end_date)

    predictions: list[PastOnlyPrediction] = []
    for step in steps:
        train_set = set(step.train_ids)
        test_set = set(step.test_ids)
        tr_df = df[df["id"].isin(train_set)]
        te_df = df[df["id"].isin(test_set)].sort_values("id")

        if not tr_df.empty and max(tr_df["date"].tolist()) >= step.test_date:
            raise RuntimeError(f"Future date leaked into past-only step {step.test_date}")

        fitted = fit_plume_detector(tr_df, spec)
        scored = fitted.score_dataframe(te_df)

        for idx, row in te_df.iterrows():
            srow = scored.loc[idx]
            score_val = None if pd.isna(srow["anomaly_score"]) else float(srow["anomaly_score"])
            rz_val = None if pd.isna(srow["train_rz_dark"]) else float(srow["train_rz_dark"])
            lbl = None if pd.isna(row.get("label_cls")) else str(row["label_cls"])
            rej = None if pd.isna(row.get("reject_reason")) else str(row["reject_reason"])
            predictions.append(
                PastOnlyPrediction(
                    test_date=step.test_date,
                    scene_id=str(row["id"]),
                    valid=bool(row["valid"]),
                    reject_reason=rej,
                    label_cls=lbl,
                    anomaly_score=score_val,
                    train_rz_dark=rz_val,
                    alert=bool(srow["alert"]),
                    n_train_valid=fitted.n_train_valid,
                    train_max_date=fitted.train_max_date,
                )
            )
    return predictions


def check_gate_g1_criteria(
    eval_result: DetectorEvaluation,
    predictions_df: pd.DataFrame,
    *,
    pred_col: str = "pred_alert",
    past_only_replay: Sequence[PastOnlyPrediction] | None = None,
) -> GateG1Check:
    """Evaluate one detector against original B0 target and all five locked ADR-009 G1 criteria."""
    valid_scenes = eval_result.total_scenes - eval_result.detector_invalid_scenes
    apr5_rows = predictions_df[predictions_df["date"] == EVAL_TARGET_FIRST_ALERT_DATE]
    apr5_loyo = bool(apr5_rows[pred_col].astype(bool).any()) if not apr5_rows.empty else False

    apr5_past_only: bool | None = None
    if past_only_replay is not None:
        apr5_steps = [p for p in past_only_replay if p.test_date == EVAL_TARGET_FIRST_ALERT_DATE]
        apr5_past_only = any(p.alert for p in apr5_steps)

    apr5_ok = apr5_loyo and (apr5_past_only is not False)
    wide_det = eval_result.wide_excl_uncertain.tp
    wide_tot = eval_result.wide_excl_uncertain.n_wide

    passes_b0 = (eval_result.non_event_episodes <= G1_B0_MAX_NON_EVENT_EPISODES) and apr5_ok
    passes_ep = eval_result.non_event_episodes <= G1_ML_MAX_NON_EVENT_EPISODES
    passes_wide = wide_det >= G1_ML_MIN_WIDE_DETECTED
    passes_inv = eval_result.alerts_on_labeled_invalid <= G1_ML_MAX_INVALID_ALERTS
    passes_valid = valid_scenes >= G1_ML_MIN_VALID_SCENES
    passes_all = passes_ep and apr5_ok and passes_wide and passes_inv and passes_valid

    return GateG1Check(
        name=eval_result.name,
        valid_scenes=valid_scenes,
        non_event_episodes=eval_result.non_event_episodes,
        alert_on_apr5_loyo=apr5_loyo,
        alert_on_apr5_past_only=apr5_past_only,
        wide_detected=wide_det,
        wide_total=wide_tot,
        alerts_on_labeled_invalid=eval_result.alerts_on_labeled_invalid,
        passes_b0_target=passes_b0,
        passes_non_event_ep=passes_ep,
        passes_apr5=apr5_ok,
        passes_wide_detected=passes_wide,
        passes_invalid_zero=passes_inv,
        passes_valid_scenes=passes_valid,
        passes_all_g1=passes_all,
    )


def persist_model_runs(
    session: Session,
    specs: Sequence[ModelSpec],
    *,
    train_range: str,
    summary_by_name: Mapping[str, dict[str, Any]] | None = None,
) -> int:
    """Persist versioned ModelRun records idempotently in SQLite (PRD P6 F5, P8)."""
    updated = 0
    for spec in specs:
        params = spec.to_params_dict()
        if summary_by_name and spec.name in summary_by_name:
            params["evaluation_summary"] = summary_by_name[spec.name]
        existing = session.get(ModelRun, spec.run_id)
        if existing is None:
            session.add(
                ModelRun(
                    id=spec.run_id,
                    params=params,
                    train_range=train_range,
                    created_at=utc_now(),
                )
            )
        else:
            existing.params = params
            existing.train_range = train_range
            existing.created_at = utc_now()
        updated += 1
    session.commit()
    return updated
