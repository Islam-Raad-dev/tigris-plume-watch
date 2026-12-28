"""Offline unit tests for PRD P10 evaluation harness (B0, B1, LOYO, dual wide metrics) (T2.1)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pandas as pd

from tpw.db import (
    Feature,
    Label,
    RainDay,
    Scene,
    create_db_engine,
    make_session_factory,
    upgrade_database,
)
from tpw.model.eval import (
    cluster_alert_episodes,
    compute_rain_b1_series,
    compute_wide_metrics,
    evaluate_baselines_from_session,
    format_eval_markdown,
    make_loyo_splits,
    make_past_only_splits,
)


def test_cluster_alert_episodes_merges_within_7_days_and_flags_april_2026() -> None:
    dates = [
        date(2018, 7, 1),
        date(2018, 7, 8),  # 7 days later -> same episode
        date(2018, 7, 16),  # 8 days later -> new episode
        date(2026, 3, 25),
        date(2026, 4, 1),  # 7 days later -> overlaps April 2026 event
    ]
    episodes = cluster_alert_episodes(dates, gap_days=7)
    assert len(episodes) == 3
    assert episodes[0].start_date == date(2018, 7, 1)
    assert episodes[0].end_date == date(2018, 7, 8)
    assert episodes[0].overlaps_event is False
    assert episodes[1].start_date == date(2018, 7, 16)
    assert episodes[1].overlaps_event is False
    assert episodes[2].start_date == date(2026, 3, 25)
    assert episodes[2].end_date == date(2026, 4, 1)
    assert episodes[2].overlaps_event is True


def test_compute_rain_b1_series_is_strictly_causal_with_no_future_leakage() -> None:
    start = date(2026, 3, 15)
    days = [start + timedelta(days=i) for i in range(30)]
    mm_a = [0.0] * 30
    mm_a[5] = 60.0  # 2026-03-20
    mm_a[7] = 50.0  # 2026-03-22 -> 17d sum crosses 110 >= 100

    mm_b = list(mm_a)
    mm_b[25] = 500.0  # massive future rain on 2026-04-09

    df_a = compute_rain_b1_series(pd.DataFrame({"date": days, "mm": mm_a}))
    df_b = compute_rain_b1_series(pd.DataFrame({"date": days, "mm": mm_b}))

    cutoff = date(2026, 4, 8)
    sub_a = df_a[df_a["date"] <= cutoff].reset_index(drop=True)
    sub_b = df_b[df_b["date"] <= cutoff].reset_index(drop=True)
    pd.testing.assert_frame_equal(sub_a, sub_b)

    # Triggered on 2026-03-22, persists across 17d window + 14d lookback
    row_mar21 = df_a.loc[df_a["date"] == date(2026, 3, 21)].iloc[0]
    row_mar22 = df_a.loc[df_a["date"] == date(2026, 3, 22)].iloc[0]
    row_apr05 = df_a.loc[df_a["date"] == date(2026, 4, 5)].iloc[0]
    assert bool(row_mar21["b1_alert"]) is False
    assert bool(row_mar22["b1_alert"]) is True
    assert bool(row_apr05["b1_alert"]) is True


def test_loyo_and_past_only_splits_never_leak_events_or_future_data() -> None:
    df = pd.DataFrame(
        [
            {"id": "S1", "date": date(2024, 6, 1), "year": 2024},
            {"id": "S2", "date": date(2025, 12, 30), "year": 2025},
            {"id": "S3", "date": date(2026, 1, 2), "year": 2026},  # 3 days after S2
            {"id": "S4", "date": date(2026, 4, 5), "year": 2026},
        ]
    )

    splits = make_loyo_splits(df, gap_days=7)
    split_2026 = next(s for s in splits if s.test_year == 2026)
    # S2 (2025-12-30) is within 7 days of S3 (2026-01-02), so S2 must be excluded from train
    assert set(split_2026.test_ids) == {"S3", "S4"}
    assert "S2" not in set(split_2026.train_ids)
    assert "S1" in set(split_2026.train_ids)

    replay = make_past_only_splits(df, start_date=date(2026, 1, 1), end_date=date(2026, 4, 10))
    assert len(replay) == 2
    for step in replay:
        train_dates = df.loc[df["id"].isin(step.train_ids), "date"]
        assert all(d < step.test_date for d in train_dates)


def test_compute_wide_metrics_dual_modes_exclude_vs_negative_uncertain() -> None:
    classes = ["wide", "wide", "narrow", "normal", "uncertain", "uncertain"]
    preds = [True, False, True, False, True, False]

    m_excl = compute_wide_metrics(classes, preds, uncertain_mode="exclude")
    m_neg = compute_wide_metrics(classes, preds, uncertain_mode="negative")

    assert m_excl.n_evaluated == 4
    assert (m_excl.tp, m_excl.fp, m_excl.fn, m_excl.tn) == (1, 1, 1, 1)
    assert m_excl.precision == 0.5
    assert m_excl.recall == 0.5

    assert m_neg.n_evaluated == 6
    assert (m_neg.tp, m_neg.fp, m_neg.fn, m_neg.tn) == (1, 2, 1, 2)
    assert round(m_neg.precision, 4) == round(1 / 3, 4)
    assert m_neg.recall == 0.5


def test_evaluate_baselines_from_session_writes_complete_eval_markdown(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'eval.db'}"
    upgrade_database(db_url)
    engine = create_db_engine(db_url)
    session_factory = make_session_factory(engine)

    try:
        with session_factory() as session:
            # Rain history across 2025-2026 with March 2026 surge
            start = date(2025, 1, 1)
            for i in range(470):
                d = start + timedelta(days=i)
                mm = 40.0 if d in (date(2026, 3, 20), date(2026, 3, 21), date(2026, 3, 22)) else 0.0
                session.add(RainDay(date=d, mm=mm, source="open-meteo-archive"))

            # Scenes: 2025 false alert (uncertain), 2025 wide outside Apr 2026, Apr 5 2026 wide
            scenes_spec = [
                ("S_2025_UNC", date(2025, 7, 10), True, "ALERT", True, 2.0, "uncertain"),
                ("S_2025_WIDE", date(2025, 8, 10), True, "ALERT", True, 3.1, "wide"),
                ("S_2025_GLINT", date(2025, 9, 10), False, "SKIP_GLINT", False, 0.2, "invalid"),
                ("S_2026_APR05", date(2026, 4, 5), True, "ALERT", True, 3.52, "wide"),
            ]
            for sid, dt_val, valid, status, _alert, _rz, _cls in scenes_spec:
                acquired = datetime(
                    dt_val.year, dt_val.month, dt_val.day, 7, 50, tzinfo=UTC
                )
                session.add(
                    Scene(
                        id=sid,
                        acquired_at=acquired,
                        platform="sentinel-2a",
                        cloud=1.0,
                        valid=valid,
                        reject_reason=None if valid else status,
                    )
                )
            session.flush()
            for sid, _dt, _valid, status, alert, rz, cls in scenes_spec:
                session.add(
                    Feature(
                        scene_id=sid,
                        version="b0",
                        values={"status": status, "alert": alert, "rz_dark": rz, "dn_over_up": 0.7},
                    )
                )
                session.add(
                    Label(
                        scene_id=sid,
                        pass_num=1,
                        cls=cls,
                        labeled_at=datetime(2026, 12, 26, 18, 0, tzinfo=UTC),
                        source="ai_consensus_5round",
                    )
                )
            session.commit()

            bundle = evaluate_baselines_from_session(session)
            md = format_eval_markdown(bundle)

            assert len(bundle.evaluations) == 2
            assert {e.name for e in bundle.evaluations} == {"B0", "B1"}
            assert bundle.wide_date_summary.in_april_2026 == 1
            assert bundle.wide_date_summary.outside_april_2026 == 1
            assert "AI labels, not ground truth" in md
            assert "One documented event" in md
            assert "excluding `uncertain`" in md
            assert "`uncertain` as non-`wide`" in md
            assert "2026-04-05" in md
            assert "2025-08-10" in md
    finally:
        engine.dispose()
