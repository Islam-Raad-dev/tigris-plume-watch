"""Daily risk state machine: M1 anomaly, plume width, rain flag, and staleness (PRD F7)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime
from enum import StrEnum

from tpw.config import (
    CHECK_NOW_MIN_PLUME_WIDTH,
    RAIN_GATES_IMAGE_ALERTS_DEFAULT,
    STALE_AFTER_DAYS,
)
from tpw.rules.rain_flag import RainFlagStatus


class RiskState(StrEnum):
    """Four operational states defined in PRD P6 F7."""

    NORMAL = "NORMAL"
    WATCH = "WATCH"
    CHECK_NOW = "CHECK_NOW"
    STALE = "STALE"


@dataclass(frozen=True, slots=True)
class OpticalObservation:
    """Per-scene optical observation produced by T2.2+T2.3+T2.4+M1."""

    scene_id: str
    acquired_at: datetime
    valid: bool
    reject_reason: str | None = None
    is_anomalous: bool = False
    anomaly_score: float | None = None
    plume_width_fraction: float | None = None
    dn_over_up: float | None = None
    ndti_shift: float | None = None


@dataclass(frozen=True, slots=True)
class StateAssessment:
    """Result of evaluating PRD F7 state rules for one calendar date."""

    as_of_date: date
    state: RiskState
    is_safe_claim: bool
    is_stale: bool
    rain_flag_active: bool
    rain_data_available: bool
    rain_gated_mode: bool
    latest_valid_scene_id: str | None
    latest_valid_acquired_at: datetime | None
    image_age_days: int | None
    latest_attempted_scene_id: str | None
    latest_attempted_reject_reason: str | None
    plume_width_fraction: float | None
    plume_width_threshold: float
    is_anomalous: bool
    is_wide: bool
    rain_sum_17d_mm: float | None
    rain_peak_17d_in_prior_14d_mm: float | None
    reasons: tuple[str, ...]


def _normalize_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def assess_risk_state(
    *,
    as_of_date: date,
    latest_valid_scene: OpticalObservation | None,
    rain_status: RainFlagStatus,
    latest_attempted_scene: OpticalObservation | None = None,
    min_plume_width: float = CHECK_NOW_MIN_PLUME_WIDTH,
    stale_after_days: int = STALE_AFTER_DAYS,
    rain_gates_image_alerts: bool = RAIN_GATES_IMAGE_ALERTS_DEFAULT,
) -> StateAssessment:
    """Determine the PRD F7 risk state strictly causally for `as_of_date`.

    Precedence rules:
      1. `CHECK_NOW`: fresh valid image (`age < stale_after_days`) AND `is_anomalous`
         AND `plume_width_fraction >= min_plume_width` (AND `rain_status.is_active` if
         `rain_gates_image_alerts` is True).
      2. `WATCH`: `rain_status.is_active` is True (even if imagery is stale during cloudy rain;
         stale imagery is explicitly flagged in `reasons` so it is never hidden).
      3. `STALE`: no valid image within the last `stale_after_days` days (or ever). Never
         returns `NORMAL` when imagery is stale.
      4. `NORMAL`: fresh valid image without `CHECK_NOW` or `WATCH` triggers.

    Anti-leakage check: raises `ValueError` if any supplied scene postdates `as_of_date`.
    """
    reasons: list[str] = []

    valid_obs: OpticalObservation | None = None
    valid_acquired_utc: datetime | None = None
    image_age_days: int | None = None

    if latest_valid_scene is not None:
        valid_acquired_utc = _normalize_utc(latest_valid_scene.acquired_at)
        if valid_acquired_utc.date() > as_of_date:
            raise ValueError(
                f"Future scene {latest_valid_scene.scene_id} ({valid_acquired_utc.date()}) "
                f"cannot be used for assessment on {as_of_date}"
            )
        if latest_valid_scene.valid:
            valid_obs = latest_valid_scene
            image_age_days = (as_of_date - valid_acquired_utc.date()).days

    attempted_id: str | None = None
    attempted_reject: str | None = None
    if latest_attempted_scene is not None:
        attempted_utc = _normalize_utc(latest_attempted_scene.acquired_at)
        if attempted_utc.date() > as_of_date:
            raise ValueError(
                f"Future scene {latest_attempted_scene.scene_id} ({attempted_utc.date()}) "
                f"cannot be used for assessment on {as_of_date}"
            )
        attempted_id = latest_attempted_scene.scene_id
        if not latest_attempted_scene.valid:
            attempted_reject = latest_attempted_scene.reject_reason or "INVALID_SCENE"
            reasons.append(f"LATEST_SCENE_REJECTED:{attempted_reject}")

    is_stale = (
        (valid_obs is None) or (image_age_days is None) or (image_age_days >= stale_after_days)
    )
    rain_active = bool(rain_status.is_active)

    if not rain_status.data_available:
        reasons.append("RAIN_DATA_UNAVAILABLE")
        if rain_status.data_unavailable_reason:
            reasons.append(rain_status.data_unavailable_reason)

    is_anomalous = False
    is_wide = False
    plume_width: float | None = None
    check_now = False

    if not is_stale and valid_obs is not None:
        plume_width = valid_obs.plume_width_fraction
        is_anomalous = bool(valid_obs.is_anomalous)
        if plume_width is not None:
            is_wide = plume_width >= min_plume_width

        image_trigger = is_anomalous and is_wide
        if image_trigger:
            if rain_gates_image_alerts and not rain_active:
                reasons.append("ANOMALOUS_WIDE_SUPPRESSED_BY_RAIN_GATE")
            else:
                check_now = True
        elif is_anomalous:
            if plume_width is None:
                reasons.append("PLUME_WIDTH_MISSING")
            else:
                reasons.append("ANOMALOUS_BELOW_WIDTH_THRESHOLD")

    if check_now:
        state = RiskState.CHECK_NOW
        reasons.append("CHECK_NOW_ANOMALOUS_AND_WIDE")
        if rain_active:
            reasons.append("RAIN_FLAG_ACTIVE")
    elif rain_active:
        state = RiskState.WATCH
        reasons.append("RAIN_FLAG_ACTIVE")
        if is_stale:
            reasons.append("IMAGE_STALE_DURING_WATCH")
    elif is_stale:
        state = RiskState.STALE
        if valid_obs is None:
            reasons.append("NO_VALID_IMAGE_EVER")
        else:
            reasons.append("NO_VALID_IMAGE_7D")
    else:
        state = RiskState.NORMAL
        reasons.append("NORMAL_FRESH_IMAGE_NO_TRIGGER")

    return StateAssessment(
        as_of_date=as_of_date,
        state=state,
        is_safe_claim=False,
        is_stale=is_stale,
        rain_flag_active=rain_active,
        rain_data_available=rain_status.data_available,
        rain_gated_mode=rain_gates_image_alerts,
        latest_valid_scene_id=None if valid_obs is None else valid_obs.scene_id,
        latest_valid_acquired_at=None if valid_obs is None else valid_acquired_utc,
        image_age_days=image_age_days,
        latest_attempted_scene_id=attempted_id,
        latest_attempted_reject_reason=attempted_reject,
        plume_width_fraction=plume_width,
        plume_width_threshold=float(min_plume_width),
        is_anomalous=is_anomalous,
        is_wide=is_wide,
        rain_sum_17d_mm=(
            rain_status.rain_sum_17d_mm
            if (rain_status.data_available or rain_active)
            else None
        ),
        rain_peak_17d_in_prior_14d_mm=(
            rain_status.peak_17d_in_prior_14d_mm
            if (rain_status.data_available or rain_active)
            else None
        ),
        reasons=tuple(reasons),
    )
