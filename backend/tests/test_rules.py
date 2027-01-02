"""Table-driven unit tests for PRD P6 F6-F9 rules (rain flag, states, ETA, Arabic templates)."""

from __future__ import annotations

import math
from datetime import UTC, date, datetime, timedelta

import pytest

from tpw.config import CHECK_NOW_MIN_PLUME_WIDTH, STALE_AFTER_DAYS
from tpw.rules.advisory import render_arabic_advisory
from tpw.rules.eta import ETA_DISCLAIMER_AR, ETA_DISCLAIMER_EN, build_eta_table
from tpw.rules.rain_flag import RainFlagStatus, evaluate_rain_flag
from tpw.rules.state_machine import OpticalObservation, RiskState, assess_risk_state


def _rain_series(start: date, values: list[float | None]) -> list[tuple[date, float | None]]:
    return [(start + timedelta(days=i), mm) for i, mm in enumerate(values)]


# ---------------------------------------------------------------------------
# F6: Causal Rain Flag
# ---------------------------------------------------------------------------


def test_rain_flag_threshold_boundary_and_lookback_window() -> None:
    # Single 100.0 mm storm on 2026-03-10 -> 17d sum stays 100.0 mm on 2026-03-10..2026-03-26.
    # Peak in prior 14 days stays >= 100.0 mm through 2026-03-26 + 13 days = 2026-04-08,
    # then drops to 0.0 on 2026-04-09 (14 days after the last day the 17d sum was >= 100).
    records = _rain_series(date(2026, 3, 1), [0.0] * 45)
    records[9] = (date(2026, 3, 10), 100.0)

    before = evaluate_rain_flag(records, date(2026, 3, 9))
    assert before.is_active is False
    assert before.rain_sum_17d_mm == 0.0

    on_storm = evaluate_rain_flag(records, date(2026, 3, 10))
    assert on_storm.is_active is True
    assert on_storm.rain_sum_17d_mm == 100.0
    assert on_storm.peak_17d_in_prior_14d_mm == 100.0

    last_active = evaluate_rain_flag(records, date(2026, 4, 8))
    assert last_active.is_active is True
    assert last_active.rain_sum_17d_mm == 0.0
    assert last_active.peak_17d_in_prior_14d_mm == 100.0

    first_inactive = evaluate_rain_flag(records, date(2026, 4, 9))
    assert first_inactive.is_active is False
    assert first_inactive.peak_17d_in_prior_14d_mm == 0.0

    # Strictly below threshold (99.9 mm) does not activate
    just_below = list(records)
    just_below[9] = (date(2026, 3, 10), 99.9)
    res_below = evaluate_rain_flag(just_below, date(2026, 3, 10))
    assert res_below.is_active is False
    assert res_below.peak_17d_in_prior_14d_mm == pytest.approx(99.9)


def test_rain_flag_is_strictly_causal_under_future_mutation() -> None:
    base = _rain_series(date(2026, 3, 1), [1.0] * 35)
    mutated = list(base)
    for idx, (d, _) in enumerate(mutated):
        if d > date(2026, 3, 20):
            mutated[idx] = (d, 999.0)

    r_base = evaluate_rain_flag(base, date(2026, 3, 20))
    r_mut = evaluate_rain_flag(mutated, date(2026, 3, 20))
    assert r_base == r_mut
    assert r_base.is_active is False


def test_rain_flag_configurable_parameters_and_empty_data() -> None:
    records = _rain_series(date(2026, 3, 1), [10.0] * 10)
    custom = evaluate_rain_flag(
        records,
        date(2026, 3, 10),
        rolling_days=5,
        lookback_days=3,
        threshold_mm=45.0,
    )
    assert custom.rain_sum_17d_mm == pytest.approx(50.0)
    assert custom.is_active is True
    assert custom.rolling_window_days == 5
    assert custom.lookback_days == 3
    assert custom.threshold_mm == 45.0

    empty = evaluate_rain_flag([], date(2026, 4, 5))
    assert empty.is_active is False
    assert empty.data_available is False
    assert empty.missing_days_in_window > 0


# ---------------------------------------------------------------------------
# F7: Table-Driven State Machine
# ---------------------------------------------------------------------------


def _obs(
    d: date,
    *,
    anomalous: bool = False,
    width: float | None = 0.0,
    valid: bool = True,
    reject_reason: str | None = None,
) -> OpticalObservation:
    return OpticalObservation(
        scene_id=f"S2A_38SMB_{d.strftime('%Y%m%d')}_0_L2A",
        acquired_at=datetime(d.year, d.month, d.day, 7, 45, tzinfo=UTC),
        valid=valid,
        reject_reason=reject_reason,
        is_anomalous=anomalous,
        anomaly_score=-0.72 if anomalous else -0.42,
        plume_width_fraction=width,
        dn_over_up=0.58 if anomalous else 0.96,
        ndti_shift=0.06 if anomalous else -0.01,
    )


def _rain_status(d: date, *, active: bool, available: bool = True) -> RainFlagStatus:
    return RainFlagStatus(
        as_of_date=d,
        rain_sum_17d_mm=160.0 if active else 5.0,
        peak_17d_in_prior_14d_mm=204.0 if active else 5.0,
        threshold_mm=100.0,
        rolling_window_days=17,
        lookback_days=14,
        is_active=active,
        missing_days_in_window=0 if available else 30,
        data_available=available,
    )


@pytest.mark.parametrize(
    (
        "case_name",
        "age_days",
        "anomalous",
        "width",
        "rain_active",
        "rain_gates_image",
        "expected_state",
        "expected_reason_fragment",
    ),
    [
        ("fresh_normal", 0, False, 0.05, False, False, RiskState.NORMAL, "NORMAL"),
        ("fresh_normal_day6", 6, False, 0.05, False, False, RiskState.NORMAL, "NORMAL"),
        (
            "fresh_check_now_exact_width_boundary",
            0,
            True,
            CHECK_NOW_MIN_PLUME_WIDTH,
            False,
            False,
            RiskState.CHECK_NOW,
            "CHECK_NOW",
        ),
        ("fresh_check_now_with_rain", 1, True, 0.93, True, False, RiskState.CHECK_NOW, "CHECK_NOW"),
        (
            "fresh_anomalous_below_width_no_rain",
            0,
            True,
            CHECK_NOW_MIN_PLUME_WIDTH - 0.01,
            False,
            False,
            RiskState.NORMAL,
            "ANOMALOUS_BELOW_WIDTH_THRESHOLD",
        ),
        (
            "fresh_anomalous_below_width_with_rain",
            0,
            True,
            0.35,
            True,
            False,
            RiskState.WATCH,
            "ANOMALOUS_BELOW_WIDTH_THRESHOLD",
        ),
        (
            "fresh_anomalous_missing_width",
            0,
            True,
            None,
            False,
            False,
            RiskState.NORMAL,
            "PLUME_WIDTH_MISSING",
        ),
        ("fresh_watch_rain_only", 2, False, 0.20, True, False, RiskState.WATCH, "RAIN_FLAG_ACTIVE"),
        (
            "rain_gated_check_now_with_rain",
            0,
            True,
            0.80,
            True,
            True,
            RiskState.CHECK_NOW,
            "CHECK_NOW",
        ),
        (
            "rain_gated_suppressed_without_rain",
            0,
            True,
            0.80,
            False,
            True,
            RiskState.NORMAL,
            "ANOMALOUS_WIDE_SUPPRESSED_BY_RAIN_GATE",
        ),
        (
            "stale_exact_day7_normal",
            STALE_AFTER_DAYS,
            False,
            0.0,
            False,
            False,
            RiskState.STALE,
            "NO_VALID_IMAGE_7D",
        ),
        (
            "stale_day10_old_anomaly_not_check_now_not_normal",
            10,
            True,
            0.95,
            False,
            False,
            RiskState.STALE,
            "NO_VALID_IMAGE_7D",
        ),
        (
            "stale_no_valid_image_ever",
            None,
            False,
            None,
            False,
            False,
            RiskState.STALE,
            "NO_VALID_IMAGE_EVER",
        ),
        (
            "stale_image_during_active_rain_watch",
            8,
            False,
            0.0,
            True,
            False,
            RiskState.WATCH,
            "IMAGE_STALE_DURING_WATCH",
        ),
    ],
)
def test_state_machine_table_driven(
    case_name: str,
    age_days: int | None,
    anomalous: bool,
    width: float | None,
    rain_active: bool,
    rain_gates_image: bool,
    expected_state: RiskState,
    expected_reason_fragment: str,
) -> None:
    as_of = date(2026, 4, 15)
    latest_valid = (
        None
        if age_days is None
        else _obs(as_of - timedelta(days=age_days), anomalous=anomalous, width=width)
    )
    assessment = assess_risk_state(
        as_of_date=as_of,
        latest_valid_scene=latest_valid,
        rain_status=_rain_status(as_of, active=rain_active),
        rain_gates_image_alerts=rain_gates_image,
    )
    assert assessment.state == expected_state, f"Failed case: {case_name}"
    assert any(expected_reason_fragment in r for r in assessment.reasons), (
        f"Expected reason containing {expected_reason_fragment!r}, got {assessment.reasons}"
    )
    assert assessment.is_safe_claim is False


def test_state_machine_records_latest_rejected_scene_and_blocks_future_scene() -> None:
    as_of = date(2026, 4, 12)
    latest_valid = _obs(date(2026, 4, 7), anomalous=True, width=0.79)
    rejected_today = _obs(
        as_of,
        anomalous=False,
        width=None,
        valid=False,
        reject_reason="SKIP_CLOUD_SCL",
    )
    assessment = assess_risk_state(
        as_of_date=as_of,
        latest_valid_scene=latest_valid,
        latest_attempted_scene=rejected_today,
        rain_status=_rain_status(as_of, active=True),
    )
    assert assessment.state == RiskState.CHECK_NOW
    assert assessment.image_age_days == 5
    assert assessment.latest_attempted_reject_reason == "SKIP_CLOUD_SCL"
    assert "LATEST_SCENE_REJECTED:SKIP_CLOUD_SCL" in assessment.reasons

    future_scene = _obs(date(2026, 4, 13), anomalous=True, width=0.90)
    with pytest.raises(ValueError, match="Future scene"):
        assess_risk_state(
            as_of_date=as_of,
            latest_valid_scene=future_scene,
            rain_status=_rain_status(as_of, active=False),
        )


# ---------------------------------------------------------------------------
# F8 & F9: Arabic Advisory Templates & Downstream ETA Table
# ---------------------------------------------------------------------------


def test_eta_table_matches_prd_f9_and_is_always_marked_approximate() -> None:
    ref_utc = datetime(2026, 4, 5, 7, 45, tzinfo=UTC)
    eta = build_eta_table(reference_utc=ref_utc)
    assert eta["is_approximate"] is True
    assert eta["is_calibrated"] is False
    assert eta["disclaimer_en"] == ETA_DISCLAIMER_EN
    assert eta["disclaimer_ar"] == ETA_DISCLAIMER_AR

    stations = eta["stations"]
    assert [(s["station_en"], s["min_hours"], s["max_hours"]) for s in stations] == [
        ("Suwaira", 17.5, 29.2),
        ("Aziziyah", 26.1, 43.5),
        ("Zubaydiyah", 33.7, 56.2),
        ("Numaniyah", 46.9, 78.1),
        ("Kut", 60.7, 101.1),
    ]
    assert all("estimated_arrival_start_baghdad" in s for s in stations)
    assert all("+03:00" in s["estimated_arrival_start_baghdad"] for s in stations)


@pytest.mark.parametrize("state_case", ["NORMAL", "WATCH", "WATCH_STALE", "CHECK_NOW", "STALE"])
def test_arabic_advisory_templates_required_fields_and_safety_guards(state_case: str) -> None:
    as_of = date(2026, 4, 5)
    if state_case == "NORMAL":
        assessment = assess_risk_state(
            as_of_date=as_of,
            latest_valid_scene=_obs(as_of, anomalous=False, width=0.02),
            rain_status=_rain_status(as_of, active=False),
        )
    elif state_case == "WATCH":
        assessment = assess_risk_state(
            as_of_date=as_of,
            latest_valid_scene=_obs(as_of, anomalous=False, width=0.10),
            rain_status=_rain_status(as_of, active=True),
        )
    elif state_case == "WATCH_STALE":
        assessment = assess_risk_state(
            as_of_date=as_of,
            latest_valid_scene=_obs(as_of - timedelta(days=9), anomalous=False, width=0.0),
            rain_status=_rain_status(as_of, active=True),
        )
    elif state_case == "CHECK_NOW":
        assessment = assess_risk_state(
            as_of_date=as_of,
            latest_valid_scene=_obs(as_of, anomalous=True, width=0.93),
            rain_status=_rain_status(as_of, active=True),
        )
    else:  # STALE
        assessment = assess_risk_state(
            as_of_date=as_of,
            latest_valid_scene=None,
            rain_status=_rain_status(as_of, active=False),
        )

    adv1 = render_arabic_advisory(assessment)
    adv2 = render_arabic_advisory(assessment)
    assert adv1 == adv2  # strictly deterministic, no LLM generation

    # All 5 PRD F8 elements present and non-empty
    assert adv1.title_ar.strip()
    assert adv1.reason_ar.strip()
    assert adv1.last_valid_image_ar.strip()
    assert adv1.field_check_ar.strip()
    assert adv1.disclaimer_ar.strip()
    assert adv1.message_ar.strip()

    # Disclaimer must reject fish-death prediction, toxicity/oxygen claims, and lab replacement
    assert "لا يتنبأ بنفوق الأسماك" in adv1.disclaimer_ar
    assert "لا يغني عن الفحص المختبري" in adv1.disclaimer_ar

    # Never use forbidden claim phrases
    for forbidden in ("احتمال نفوق الأسماك", "مستوى السمية المقاس", "نسبة الأكسجين المقاسة"):
        assert forbidden not in adv1.message_ar

    if state_case == "STALE":
        # PRD F7: STALE must NEVER be shown as safe
        assert "لا تعني أن النهر آمن" in adv1.message_ar
        for safe_phrase in ("الوضع آمن", "المياه آمنة", "النهر آمن تماماً", "لا يوجد خطر"):
            assert safe_phrase not in adv1.message_ar

    if state_case == "WATCH_STALE":
        assert "لا توجد صورة فضائية صالحة" in adv1.reason_ar or "قديمة" in adv1.reason_ar

    if state_case == "CHECK_NOW":
        assert adv1.eta_summary_ar is not None
        assert "تقديرية" in adv1.eta_summary_ar
        assert "غير معايرة" in adv1.eta_summary_ar
        for station_ar in ("الصويرة", "العزيزية", "الزبيدية", "النعمانية", "الكوت"):
            assert station_ar in adv1.eta_summary_ar


def test_arabic_advisory_displays_last_valid_image_in_asia_baghdad_timezone() -> None:
    # 2026-04-05 21:30 UTC == 2026-04-06 00:30 Asia/Baghdad (UTC+3)
    obs = OpticalObservation(
        scene_id="S2C_38SMB_20260405_0_L2A",
        acquired_at=datetime(2026, 4, 5, 21, 30, tzinfo=UTC),
        valid=True,
        is_anomalous=True,
        anomaly_score=-0.74,
        plume_width_fraction=0.93,
        dn_over_up=0.55,
        ndti_shift=0.08,
    )
    assessment = assess_risk_state(
        as_of_date=date(2026, 4, 6),
        latest_valid_scene=obs,
        rain_status=_rain_status(date(2026, 4, 6), active=True),
    )
    adv = render_arabic_advisory(assessment)
    assert "2026-04-06" in adv.last_valid_image_ar
    assert "00:30" in adv.last_valid_image_ar


def test_rain_flag_on_march_april_2026_historical_profile() -> None:
    # Synthetic profile mirroring March 15-31 2026 heavy Hamrin storm (~204 mm over 17 days)
    # followed by dry April 1-22: 2026-04-05 must stay active even though its trailing 14d sum
    # is below 100 mm, while 2026-04-22 must deactivate after the 14-day persistence window ends.
    records = _rain_series(date(2026, 3, 1), [0.0] * 55)
    storm_days = {
        date(2026, 3, 15): 40.0,
        date(2026, 3, 18): 55.0,
        date(2026, 3, 21): 60.0,
        date(2026, 3, 22): 49.3,
    }
    records = [(d, storm_days.get(d, 0.0)) for d, _ in records]

    apr5 = evaluate_rain_flag(records, date(2026, 4, 5))
    assert apr5.is_active is True
    assert apr5.peak_17d_in_prior_14d_mm == pytest.approx(204.3)

    apr22 = evaluate_rain_flag(records, date(2026, 4, 22))
    assert apr22.is_active is False


def test_invalid_scene_passed_as_latest_valid_yields_stale_never_normal() -> None:
    as_of = date(2026, 4, 12)
    invalid_scene = _obs(
        as_of, anomalous=False, width=None, valid=False, reject_reason="SKIP_CLOUD_SCL"
    )
    assessment = assess_risk_state(
        as_of_date=as_of,
        latest_valid_scene=invalid_scene,
        latest_attempted_scene=invalid_scene,
        rain_status=_rain_status(as_of, active=False),
    )
    assert assessment.state == RiskState.STALE
    assert assessment.is_stale is True
    assert "NO_VALID_IMAGE_EVER" in assessment.reasons
    assert "LATEST_SCENE_REJECTED:SKIP_CLOUD_SCL" in assessment.reasons


def test_arabic_advisory_surfaces_rain_unavailable_and_suppressed_notes() -> None:
    as_of = date(2026, 4, 22)
    assessment = assess_risk_state(
        as_of_date=as_of,
        latest_valid_scene=_obs(as_of, anomalous=True, width=0.58),
        rain_status=_rain_status(as_of, active=False, available=False),
        rain_gates_image_alerts=True,
    )
    assert assessment.state == RiskState.NORMAL
    adv = render_arabic_advisory(assessment)
    assert "بوابة الأمطار" in adv.reason_ar
    assert "تعذّر تحديث قراءات أمطار حمرين" in adv.reason_ar
    assert "(اليوم)" in adv.last_valid_image_ar


def test_eta_omits_arrival_windows_ended_before_assessment_date() -> None:
    # Image on 2026-04-05 08:00 UTC (11:00 Baghdad):
    # - Suwaira (17.5-29.2h) ends 2026-04-06 16:12 Baghdad -> ended before 2026-04-07 (must omit)
    # - Aziziyah (26.1-43.5h) ends 2026-04-07 06:30 Baghdad -> active on 2026-04-07 (must keep)
    ref_utc = datetime(2026, 4, 5, 8, 0, tzinfo=UTC)
    eta = build_eta_table(reference_utc=ref_utc, as_of_date=date(2026, 4, 7))
    assert eta["all_expired"] is False
    assert eta["expired_count"] == 1
    assert [s["station_en"] for s in eta["stations"]] == [
        "Aziziyah",
        "Zubaydiyah",
        "Numaniyah",
        "Kut",
    ]

    obs = OpticalObservation(
        scene_id="S2C_38SMB_20260405_0_L2A",
        acquired_at=ref_utc,
        valid=True,
        is_anomalous=True,
        plume_width_fraction=0.93,
    )
    assessment = assess_risk_state(
        as_of_date=date(2026, 4, 7),
        latest_valid_scene=obs,
        rain_status=_rain_status(date(2026, 4, 7), active=True),
    )
    adv = render_arabic_advisory(assessment)
    assert adv.eta_summary_ar is not None
    assert "الصويرة" not in adv.eta_summary_ar
    for station_ar in ("العزيزية", "الزبيدية", "النعمانية", "الكوت"):
        assert station_ar in adv.eta_summary_ar


def test_eta_all_windows_expired_shows_arabic_expiry_and_not_safe_notice() -> None:
    # Image on 2026-04-07 08:00 UTC (11:00 Baghdad): Kut max 101.1h ends 2026-04-11 16:06 Baghdad.
    # On 2026-04-12 (carried forward during clouds), all 5 arrival windows ended before 2026-04-12.
    ref_utc = datetime(2026, 4, 7, 8, 0, tzinfo=UTC)
    eta = build_eta_table(reference_utc=ref_utc, as_of_date=date(2026, 4, 12))
    assert eta["all_expired"] is True
    assert eta["expired_count"] == 5
    assert eta["stations"] == []

    obs = OpticalObservation(
        scene_id="S2B_38SMB_20260407_1_L2A",
        acquired_at=ref_utc,
        valid=True,
        is_anomalous=True,
        plume_width_fraction=0.79,
    )
    assessment = assess_risk_state(
        as_of_date=date(2026, 4, 12),
        latest_valid_scene=obs,
        rain_status=_rain_status(date(2026, 4, 12), active=True),
    )
    adv = render_arabic_advisory(assessment)
    assert adv.eta_summary_ar is not None
    assert "انتهت" in adv.eta_summary_ar
    assert "لا يعني أن النهر آمن" in adv.eta_summary_ar
    for station_ar in ("الصويرة", "العزيزية", "الزبيدية", "النعمانية", "الكوت"):
        assert station_ar not in adv.eta_summary_ar


def test_advisory_never_states_rain_below_threshold_when_rain_unavailable() -> None:
    as_of = date(2026, 4, 21)
    assessment = assess_risk_state(
        as_of_date=as_of,
        latest_valid_scene=_obs(as_of, anomalous=False, width=0.05),
        rain_status=_rain_status(as_of, active=False, available=False),
    )
    assert assessment.state == RiskState.NORMAL
    adv = render_arabic_advisory(assessment)
    assert "دون عتبة" not in adv.message_ar
    assert "أقل من عتبة" not in adv.message_ar
    assert "غير متوفرة" in adv.reason_ar or "غير مكتملة" in adv.reason_ar


def test_rain_flag_mostly_missing_or_outdated_counts_as_unavailable() -> None:
    as_of = date(2026, 4, 20)

    # Case A: mostly missing (only 5 of 30 days present, even including today)
    sparse = [(as_of - timedelta(days=i), 0.0) for i in range(5)]
    st_sparse = evaluate_rain_flag(sparse, as_of)
    assert st_sparse.data_available is False
    assert st_sparse.is_active is False

    # Case B: outdated (full history up to d-3, missing last 3 days -> rain_age_days=3 > 2)
    outdated = [(as_of - timedelta(days=i), 0.0) for i in range(3, 35)]
    st_outdated = evaluate_rain_flag(outdated, as_of)
    assert st_outdated.data_available is False
    assert st_outdated.rain_age_days == 3

    # Case C: brief 2-day lag with high coverage (28/30 span, 15/17 rolling) still counts available
    brief_lag = [(as_of - timedelta(days=i), 0.0) for i in range(2, 35)]
    st_lag = evaluate_rain_flag(brief_lag, as_of)
    assert st_lag.data_available is True
    assert st_lag.rain_age_days == 2

    # Case D: 24/30 (80%) overall span, but trailing 17-day storm window has only 11/17 (64.7%)
    rolling_gap = [(as_of - timedelta(days=i), 0.0) for i in range(17, 30)] + [
        (as_of - timedelta(days=i), 0.0) for i in range(11)
    ]
    st_rolling_gap = evaluate_rain_flag(rolling_gap, as_of)
    assert st_rolling_gap.valid_days_in_span == 24
    assert st_rolling_gap.valid_days_in_rolling_window == 11
    assert st_rolling_gap.data_available is False
    assert st_rolling_gap.data_unavailable_reason == "RAIN_DATA_MOSTLY_MISSING"


def test_rain_flag_already_triggered_stays_active_when_recent_data_missing_or_outdated() -> None:
    as_of = date(2026, 3, 27)
    # 150 mm storm on 2026-03-22 (5 days ago), then 5 consecutive missing days -> outdated & sparse
    records = [(date(2026, 3, 22), 150.0)]
    st = evaluate_rain_flag(records, as_of)
    assert st.data_available is False
    assert st.is_active is True
    assert st.peak_17d_in_prior_14d_mm == pytest.approx(150.0)

    assessment = assess_risk_state(
        as_of_date=as_of,
        latest_valid_scene=_obs(as_of, anomalous=False, width=0.05),
        rain_status=st,
    )
    assert assessment.state == RiskState.WATCH
    assert "RAIN_DATA_UNAVAILABLE" in assessment.reasons
    adv = render_arabic_advisory(assessment)
    assert "دون عتبة" not in adv.message_ar
    assert "تبقى مفعّلة" in adv.reason_ar or "غير مكتملة" in adv.reason_ar


def test_check_now_farmer_message_omits_technical_threshold_phrase() -> None:
    as_of = date(2026, 4, 5)
    assessment = assess_risk_state(
        as_of_date=as_of,
        latest_valid_scene=_obs(as_of, anomalous=True, width=0.93),
        rain_status=_rain_status(as_of, active=True),
    )
    adv = render_arabic_advisory(assessment)
    assert "العتبة المعتمدة" not in adv.message_ar
    assert "50%" not in adv.reason_ar


def test_rain_flag_treats_nan_as_missing_and_preserves_triggered_sum() -> None:
    as_of = date(2026, 4, 20)
    # 25 days of NaN + 5 valid 0.0 mm days -> NaN must count as missing, not valid,
    # and must never poison rolling sums with NaN.
    nan_heavy = [(as_of - timedelta(days=i), 0.0) for i in range(5)] + [
        (as_of - timedelta(days=i), float("nan")) for i in range(5, 30)
    ]
    st_nan = evaluate_rain_flag(nan_heavy, as_of)
    assert st_nan.valid_days_in_span == 5
    assert st_nan.missing_days_in_window == 25
    assert st_nan.data_available is False
    assert math.isfinite(st_nan.rain_sum_17d_mm)
    assert st_nan.rain_sum_17d_mm == 0.0
    assert st_nan.is_active is False

    # 150 mm storm followed by 5 days of NaN -> NaN must NOT poison peak sum or reset rain_age_days
    storm_then_nan = [(date(2026, 3, 22), 150.0)] + [
        (date(2026, 3, 23) + timedelta(days=i), float("nan")) for i in range(5)
    ]
    st_storm = evaluate_rain_flag(storm_then_nan, date(2026, 3, 27))
    assert st_storm.is_active is True
    assert st_storm.peak_17d_in_prior_14d_mm == pytest.approx(150.0)
    assert st_storm.latest_rain_date == date(2026, 3, 22)
    assert st_storm.rain_age_days == 5
    assert st_storm.data_available is False




