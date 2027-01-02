"""Strictly causal upstream Hamrin rainfall risk flag (PRD P6 F6, ADR-006, ADR-013)."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from typing import TYPE_CHECKING

from tpw.config import (
    RAIN_MAX_STALE_DAYS,
    RAIN_MIN_VALID_FRACTION,
    RAIN_ROLLING_WINDOW_DAYS,
    RAIN_TRIGGER_LOOKBACK_DAYS,
    RAIN_TRIGGER_THRESHOLD_MM,
)

if TYPE_CHECKING:
    import pandas as pd


@dataclass(frozen=True, slots=True)
class RainFlagStatus:
    """Strictly causal Hamrin rainfall flag status on a given calendar date."""

    as_of_date: date
    rain_sum_17d_mm: float
    peak_17d_in_prior_14d_mm: float
    threshold_mm: float
    rolling_window_days: int
    lookback_days: int
    is_active: bool
    missing_days_in_window: int
    data_available: bool
    latest_rain_date: date | None = None
    rain_age_days: int | None = None
    valid_days_in_span: int = 0
    span_days: int = 30
    valid_days_in_rolling_window: int = 0
    data_unavailable_reason: str | None = None


def evaluate_rain_flag(
    rain_records: Sequence[tuple[date, float | None]],
    as_of_date: date,
    *,
    rolling_days: int = RAIN_ROLLING_WINDOW_DAYS,
    lookback_days: int = RAIN_TRIGGER_LOOKBACK_DAYS,
    threshold_mm: float = RAIN_TRIGGER_THRESHOLD_MM,
    min_valid_fraction: float = RAIN_MIN_VALID_FRACTION,
    max_stale_days: int = RAIN_MAX_STALE_DAYS,
) -> RainFlagStatus:
    """Evaluate the PRD F6 rain flag on `as_of_date` using strictly causal records (<= as_of_date).

    On day `d`:
      - For every day `k` in `[d - lookback_days + 1 .. d]`, sum non-null rainfall over
        `[k - rolling_days + 1 .. k]`.
      - `rain_sum_17d_mm` is the trailing `rolling_days` sum ending on `d`.
      - `peak_17d_in_prior_14d_mm` is the maximum of those rolling sums across the lookback window.
      - `is_active` is True iff `peak_17d_in_prior_14d_mm >= threshold_mm`. An already-triggered
        rain flag stays active even if subsequent days are missing or outdated.
      - `data_available` is True ONLY when BOTH hold:
        (1) coverage >= `min_valid_fraction` (default 80%) in BOTH the full evaluation span
            (`>= 24/30` days) and the trailing `rolling_days` window (`>= 14/17` days), AND
        (2) freshness: newest non-null record is within `max_stale_days` (default `<= 2` days)
            of `as_of_date`.
      - Any record with `record_date > as_of_date` is ignored to guarantee zero future leakage.
      - Non-finite values (`NaN`, `inf`, `-inf`) are treated identically to `None` (missing).
      - Known limitation (ADR-014): missing/`NaN` rain days contribute `0.0 mm` to rolling sums
        (mitigated by `data_available=False` and sticky `is_active` for already-triggered flags).
    """
    if rolling_days <= 0 or lookback_days <= 0:
        raise ValueError("rolling_days and lookback_days must be positive integers")
    if not (0.0 < min_valid_fraction <= 1.0):
        raise ValueError("min_valid_fraction must be in (0, 1]")
    if max_stale_days < 0:
        raise ValueError("max_stale_days must be non-negative")

    span_days = rolling_days + lookback_days - 1
    window_start = as_of_date - timedelta(days=span_days - 1)
    rolling_start = as_of_date - timedelta(days=rolling_days - 1)

    by_date: dict[date, float | None] = {}
    for rec_date, mm in rain_records:
        if window_start <= rec_date <= as_of_date:
            if mm is None:
                by_date[rec_date] = None
            else:
                mm_float = float(mm)
                by_date[rec_date] = mm_float if math.isfinite(mm_float) else None

    daily_mm: list[float] = []
    missing_days = 0
    valid_days_span = 0
    valid_days_rolling = 0
    latest_rain_date: date | None = None

    for offset in range(span_days):
        cur_date = window_start + timedelta(days=offset)
        val = by_date.get(cur_date)
        if val is None:
            missing_days += 1
            daily_mm.append(0.0)
        else:
            valid_days_span += 1
            if cur_date >= rolling_start:
                valid_days_rolling += 1
            latest_rain_date = cur_date
            daily_mm.append(val)

    rolling_sums: list[float] = []
    for k_idx in range(rolling_days - 1, span_days):
        start_idx = k_idx - rolling_days + 1
        rolling_sums.append(round(sum(daily_mm[start_idx : k_idx + 1]), 3))

    rain_sum_today = rolling_sums[-1]
    peak_in_lookback = max(rolling_sums)
    is_active = peak_in_lookback >= threshold_mm

    rain_age_days = (
        None if latest_rain_date is None else (as_of_date - latest_rain_date).days
    )
    min_span_valid = math.ceil(span_days * min_valid_fraction)
    min_rolling_valid = math.ceil(rolling_days * min_valid_fraction)
    has_coverage = (
        valid_days_span >= min_span_valid and valid_days_rolling >= min_rolling_valid
    )
    is_fresh = rain_age_days is not None and rain_age_days <= max_stale_days
    data_available = has_coverage and is_fresh

    unavailable_reason: str | None
    if data_available:
        unavailable_reason = None
    elif valid_days_span == 0:
        unavailable_reason = "NO_RAIN_DATA"
    elif (not is_fresh) and (not has_coverage):
        unavailable_reason = "RAIN_DATA_OUTDATED_AND_MISSING"
    elif not is_fresh:
        unavailable_reason = "RAIN_DATA_OUTDATED"
    else:
        unavailable_reason = "RAIN_DATA_MOSTLY_MISSING"

    return RainFlagStatus(
        as_of_date=as_of_date,
        rain_sum_17d_mm=rain_sum_today,
        peak_17d_in_prior_14d_mm=peak_in_lookback,
        threshold_mm=float(threshold_mm),
        rolling_window_days=rolling_days,
        lookback_days=lookback_days,
        is_active=is_active,
        missing_days_in_window=missing_days,
        data_available=data_available,
        latest_rain_date=latest_rain_date,
        rain_age_days=rain_age_days,
        valid_days_in_span=valid_days_span,
        span_days=span_days,
        valid_days_in_rolling_window=valid_days_rolling,
        data_unavailable_reason=unavailable_reason,
    )


def evaluate_rain_flag_series(
    rain_df: pd.DataFrame,
    *,
    rolling_days: int = RAIN_ROLLING_WINDOW_DAYS,
    lookback_days: int = RAIN_TRIGGER_LOOKBACK_DAYS,
    threshold_mm: float = RAIN_TRIGGER_THRESHOLD_MM,
) -> pd.DataFrame:
    """Compute historical daily causal F6 rain flags across a rain DataFrame."""
    from tpw.model.eval import compute_rain_b1_series

    return compute_rain_b1_series(
        rain_df,
        rolling_days=rolling_days,
        lookback_days=lookback_days,
        threshold_mm=threshold_mm,
    )
