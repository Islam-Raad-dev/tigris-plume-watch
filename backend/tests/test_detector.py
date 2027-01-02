"""Offline unit and anti-leakage tests for M1-M3 anomaly detectors and Gate G1 (T2.5/T2.6)."""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from tpw.db.models import Base, ModelRun
from tpw.model.detector import (
    DEFAULT_MODEL_SPECS,
    M1_FEATURES,
    M2_FEATURES,
    M3_FEATURES,
    ModelSpec,
    PastOnlyPrediction,
    check_gate_g1_criteria,
    evaluate_model_loyo,
    evaluate_model_past_only_replay,
    persist_model_runs,
)
from tpw.model.eval import DetectorEvaluation, WideBinaryMetrics


def _make_synthetic_f3_df(n_per_year: int = 30) -> pd.DataFrame:
    """Create a deterministic multi-year synthetic F3 table with normal + dark-wide anomalies."""
    rng = np.random.default_rng(1234)
    rows: list[dict[str, object]] = []
    idx = 0
    for year in (2023, 2024, 2025, 2026):
        start = date(year, 1, 5)
        for k in range(n_per_year):
            d = start + timedelta(days=k * 10)
            if d.year != year:
                continue
            is_event = (year == 2026 and d.month == 4 and k == 9) or (
                year == 2024 and d.month == 2 and k == 4
            )
            if year == 2026 and k == 9:
                d = date(2026, 4, 5)
            dn_over_up = 0.55 if is_event else float(np.clip(rng.normal(0.97, 0.03), 0.86, 1.08))
            ndti_shift = 0.09 if is_event else float(rng.normal(-0.01, 0.01))
            pw = 0.90 if is_event else float(np.clip(rng.normal(0.03, 0.04), 0.0, 0.20))
            cwf = 0.80 if is_event else pw * 0.7
            west = 0.85 if is_event else pw * 0.5
            east = 1.00 if is_event else pw * 0.6
            rain17 = 120.0 if is_event else float(rng.uniform(0.0, 15.0))
            rain30 = 180.0 if is_event else rain17 * 1.3
            rows.append(
                {
                    "id": f"S2A_SYN_{idx:04d}",
                    "date": d,
                    "year": d.year,
                    "valid": True,
                    "reject_reason": None,
                    "dn_over_up": round(dn_over_up, 4),
                    "ndti_shift": round(ndti_shift, 4),
                    "up_br": 1100.0,
                    "dn_br": round(1100.0 * dn_over_up, 1),
                    "up_px": 1000,
                    "dn_px": 1000,
                    "plume_width_fraction": round(pw, 4),
                    "contiguous_width_fraction": round(cwf, 4),
                    "west_half_dark_fraction": round(west, 4),
                    "east_half_dark_fraction": round(east, 4),
                    "month": d.month,
                    "month_sin": float(np.sin(2.0 * np.pi * d.month / 12.0)),
                    "month_cos": float(np.cos(2.0 * np.pi * d.month / 12.0)),
                    "is_orbit_r135": idx % 2,
                    "rain_sum_17d": round(rain17, 2),
                    "rain_sum_30d": round(rain30, 2),
                    "b1_rain_alert": rain17 >= 100.0,
                    "label_cls": "wide" if is_event else "normal",
                }
            )
            idx += 1
    # Add a boundary scene on 2025-12-30 (within 7 days of 2026-01-05)
    rows.append(
        {
            "id": "S2B_BOUNDARY_20251230",
            "date": date(2025, 12, 30),
            "year": 2025,
            "valid": True,
            "reject_reason": None,
            "dn_over_up": 0.96,
            "ndti_shift": -0.01,
            "up_br": 900.0,
            "dn_br": 864.0,
            "up_px": 1000,
            "dn_px": 1000,
            "plume_width_fraction": 0.0,
            "contiguous_width_fraction": 0.0,
            "west_half_dark_fraction": 0.0,
            "east_half_dark_fraction": 0.0,
            "month": 12,
            "month_sin": 0.0,
            "month_cos": 1.0,
            "is_orbit_r135": 0,
            "rain_sum_17d": 5.0,
            "rain_sum_30d": 10.0,
            "b1_rain_alert": False,
            "label_cls": "normal",
        }
    )
    # Add an invalid scene with extreme numbers to verify invalid scenes never alert
    rows.append(
        {
            "id": "S2B_INVALID_20250615",
            "date": date(2025, 6, 15),
            "year": 2025,
            "valid": False,
            "reject_reason": "SKIP_CLOUD_SCL",
            "dn_over_up": 0.10,
            "ndti_shift": 0.50,
            "up_br": 900.0,
            "dn_br": 90.0,
            "up_px": 10,
            "dn_px": 10,
            "plume_width_fraction": 1.0,
            "contiguous_width_fraction": 1.0,
            "west_half_dark_fraction": 1.0,
            "east_half_dark_fraction": 1.0,
            "month": 6,
            "month_sin": 0.0,
            "month_cos": -1.0,
            "is_orbit_r135": 1,
            "rain_sum_17d": 200.0,
            "rain_sum_30d": 200.0,
            "b1_rain_alert": True,
            "label_cls": "invalid",
        }
    )
    return pd.DataFrame(rows).sort_values("date").reset_index(drop=True)


def test_loyo_has_no_test_or_boundary_leakage_and_is_deterministic() -> None:
    base_df = _make_synthetic_f3_df()
    spec = ModelSpec(
        name="M2",
        run_id="m2_test",
        description="test",
        features=M2_FEATURES,
        n_estimators=50,
        random_state=42,
    )

    out1 = evaluate_model_loyo(base_df, spec)
    out2 = evaluate_model_loyo(base_df, spec)
    pd.testing.assert_frame_equal(out1.predictions_df, out2.predictions_df)

    # Invalid scene must NEVER alert
    inv_row = out1.predictions_df[out1.predictions_df["id"] == "S2B_INVALID_20250615"].iloc[0]
    assert bool(inv_row["pred_alert"]) is False
    assert pd.isna(inv_row["anomaly_score"])

    # Mutate ONLY the excluded boundary scene (2025-12-30) to extreme outlier values;
    # the 2026 test fold predictions MUST stay bit-for-bit identical (boundary guard works).
    mut_boundary = base_df.copy()
    b_mask = mut_boundary["id"] == "S2B_BOUNDARY_20251230"
    mut_boundary.loc[
        b_mask, ["dn_over_up", "ndti_shift", "plume_width_fraction"]
    ] = [0.05, 0.9, 1.0]
    out_b = evaluate_model_loyo(mut_boundary, spec)

    p1_2026 = out1.predictions_df[out1.predictions_df["year"] == 2026].reset_index(drop=True)
    pb_2026 = out_b.predictions_df[out_b.predictions_df["year"] == 2026].reset_index(drop=True)
    pd.testing.assert_frame_equal(p1_2026, pb_2026)

    # Mutate ALL 2026 test-year scenes (except 2026-04-05) to extreme values;
    # the 2026-04-05 score MUST stay bit-for-bit identical (no test-fold leakage into scaler/model).
    mut_test = base_df.copy()
    t_mask = (mut_test["year"] == 2026) & (mut_test["date"] != date(2026, 4, 5))
    mut_test.loc[t_mask, ["dn_over_up", "ndti_shift", "plume_width_fraction"]] = [0.05, 0.9, 1.0]
    out_t = evaluate_model_loyo(mut_test, spec)

    apr5_base = out1.predictions_df[out1.predictions_df["date"] == date(2026, 4, 5)].iloc[0]
    apr5_mut = out_t.predictions_df[out_t.predictions_df["date"] == date(2026, 4, 5)].iloc[0]
    assert apr5_base["anomaly_score"] == pytest.approx(apr5_mut["anomaly_score"], abs=0.0)
    assert apr5_base["train_rz_dark"] == pytest.approx(apr5_mut["train_rz_dark"], abs=0.0)
    assert bool(apr5_base["pred_alert"]) is bool(apr5_mut["pred_alert"])


def test_past_only_replay_has_zero_future_leakage() -> None:
    base_df = _make_synthetic_f3_df()
    spec = ModelSpec(
        name="M3",
        run_id="m3_test",
        description="test",
        features=M3_FEATURES,
        n_estimators=50,
        random_state=42,
    )

    replay_base = evaluate_model_past_only_replay(
        base_df, spec, start_date=date(2026, 4, 1), end_date=date(2026, 4, 30)
    )
    assert len(replay_base) >= 1

    # Corrupt EVERY scene strictly after 2026-04-05 with extreme outliers
    mut_future = base_df.copy()
    f_mask = mut_future["date"] > date(2026, 4, 5)
    mut_future.loc[
        f_mask, ["dn_over_up", "ndti_shift", "plume_width_fraction", "rain_sum_17d", "rain_sum_30d"]
    ] = [0.01, 0.99, 1.0, 9999.0, 9999.0]

    replay_mut = evaluate_model_past_only_replay(
        mut_future, spec, start_date=date(2026, 4, 1), end_date=date(2026, 4, 30)
    )
    base_apr5 = [p for p in replay_base if p.test_date <= date(2026, 4, 5)]
    mut_apr5 = [p for p in replay_mut if p.test_date <= date(2026, 4, 5)]
    assert base_apr5 == mut_apr5
    for p in base_apr5:
        assert p.train_max_date is not None and p.train_max_date < p.test_date


def test_brightening_anomaly_never_triggers_dark_plume_alert() -> None:
    df = _make_synthetic_f3_df()
    # Inject a strongly BRIGHTER downstream artifact (dn_over_up = 1.45)
    bright_idx = df[(df["year"] == 2025) & (df["valid"])].index[0]
    df.loc[bright_idx, "dn_over_up"] = 1.45
    df.loc[bright_idx, "ndti_shift"] = 0.25

    spec = ModelSpec(
        name="M1",
        run_id="m1_bright_test",
        description="test",
        features=M1_FEATURES,
        n_estimators=50,
        random_state=42,
    )
    out = evaluate_model_loyo(df, spec)
    assert bool(out.predictions_df.loc[bright_idx, "pred_alert"]) is False


def test_unsupervised_fit_is_invariant_to_label_shuffling() -> None:
    base_df = _make_synthetic_f3_df()
    shuffled_df = base_df.copy()
    shuffled_df["label_cls"] = list(reversed(base_df["label_cls"].tolist()))

    spec = ModelSpec(
        name="M2",
        run_id="m2_unsupervised_test",
        description="test",
        features=M2_FEATURES,
        n_estimators=50,
        random_state=42,
    )
    out_base = evaluate_model_loyo(base_df, spec)
    out_shuf = evaluate_model_loyo(shuffled_df, spec)

    for col in ("anomaly_score", "train_rz_dark", "pred_alert"):
        pd.testing.assert_series_equal(
            out_base.predictions_df[col],
            out_shuf.predictions_df[col],
            check_names=True,
        )


def test_gate_g1_criteria_requires_all_five_adr009_conditions() -> None:
    def _mk_eval(
        *, non_event_ep: int, wide_tp: int, inv_alerts: int, invalid_scenes: int
    ) -> DetectorEvaluation:
        wm = WideBinaryMetrics(
            mode="exclude",
            n_evaluated=150,
            n_wide=19,
            tp=wide_tp,
            fp=5,
            fn=19 - wide_tp,
            tn=126,
            precision=wide_tp / max(wide_tp + 5, 1),
            recall=wide_tp / 19.0,
            f1=0.0,
        )
        return DetectorEvaluation(
            name="M2",
            description="test",
            total_scenes=1001,
            detector_invalid_scenes=invalid_scenes,
            detector_invalid_share=invalid_scenes / 1001,
            labeled_invalid_scenes=21,
            labeled_invalid_share=21 / 200,
            alerts_on_labeled_invalid=inv_alerts,
            total_alert_days=30,
            episodes=(),
            non_event_episodes=non_event_ep,
            non_event_episodes_per_year=non_event_ep / 9.0,
            non_event_episodes_by_year={},
            april_2026_first_alert=date(2026, 4, 4),
            event_episode_first_alert=date(2026, 4, 4),
            delay_vs_apr5_days=-1,
            wide_excl_uncertain=wm,
            wide_uncertain_as_non_wide=wm,
        )

    pred_ok = pd.DataFrame([{"date": date(2026, 4, 5), "pred_alert": True}])
    pred_miss_apr5 = pd.DataFrame([{"date": date(2026, 4, 5), "pred_alert": False}])

    # Passing all 5
    ok = check_gate_g1_criteria(
        _mk_eval(non_event_ep=14, wide_tp=16, inv_alerts=0, invalid_scenes=140), pred_ok
    )
    assert ok.passes_all_g1 is True

    # Fail each single criterion one by one
    assert not check_gate_g1_criteria(
        _mk_eval(non_event_ep=15, wide_tp=16, inv_alerts=0, invalid_scenes=140), pred_ok
    ).passes_all_g1
    assert not check_gate_g1_criteria(
        _mk_eval(non_event_ep=14, wide_tp=16, inv_alerts=0, invalid_scenes=140), pred_miss_apr5
    ).passes_all_g1
    assert not check_gate_g1_criteria(
        _mk_eval(non_event_ep=14, wide_tp=15, inv_alerts=0, invalid_scenes=140), pred_ok
    ).passes_all_g1
    assert not check_gate_g1_criteria(
        _mk_eval(non_event_ep=14, wide_tp=16, inv_alerts=1, invalid_scenes=140), pred_ok
    ).passes_all_g1
    assert not check_gate_g1_criteria(
        _mk_eval(non_event_ep=14, wide_tp=16, inv_alerts=0, invalid_scenes=141), pred_ok
    ).passes_all_g1

    # Passing LOYO Apr 5 but failing causal past-only Apr 5 MUST fail passes_apr5 and passes_all_g1
    failed_past_only = [
        PastOnlyPrediction(
            test_date=date(2026, 4, 5),
            scene_id="S2C_20260405",
            valid=True,
            reject_reason=None,
            label_cls="wide",
            anomaly_score=-0.45,
            train_rz_dark=3.5,
            alert=False,
            n_train_valid=700,
            train_max_date=date(2026, 4, 4),
        )
    ]
    chk_po_fail = check_gate_g1_criteria(
        _mk_eval(non_event_ep=10, wide_tp=16, inv_alerts=0, invalid_scenes=140),
        pred_ok,
        past_only_replay=failed_past_only,
    )
    assert chk_po_fail.alert_on_apr5_loyo is True
    assert chk_po_fail.alert_on_apr5_past_only is False
    assert chk_po_fail.passes_apr5 is False
    assert chk_po_fail.passes_all_g1 is False


def test_persist_model_runs_idempotent() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        n1 = persist_model_runs(session, DEFAULT_MODEL_SPECS[:3], train_range="2018-2026 LOYO")
        n2 = persist_model_runs(session, DEFAULT_MODEL_SPECS[:3], train_range="2018-2026 LOYO")
        assert n1 == 3 and n2 == 3
        row = session.get(ModelRun, "m2_iforest_v1")
        assert row is not None
        assert row.train_range == "2018-2026 LOYO"
        assert row.params["random_state"] == 42
        assert "plume_width_fraction" in row.params["features"]
