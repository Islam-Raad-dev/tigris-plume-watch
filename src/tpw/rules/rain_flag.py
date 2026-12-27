"""Strictly causal upstream Hamrin rainfall risk flag (PRD P6 F6, ADR-006)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

import pandas as pd

from tpw.config import (
    RAIN_ROLLING_WINDOW_DAYS,
    RAIN_TRIGGER_LOOKBACK_DAYS,
    RAIN_TRIGGER_THRESHOLD_MM,
)
from tpw.model.eval import compute_rain_b1_series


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


def evaluate_rain_flag(
    rain_records: Sequence[tuple[date, float | None]],
    as_of_date: date,
    *,
    rolling_days: int = RAIN_ROLLING_WINDOW_DAYS,
    lookback_days: int = RAIN_TRIGGER_LOOKBACK_DAYS,
    threshold_mm: float = RAIN_TRIGGER_THRESHOLD_MM,
) -> RainFlagStatus:
    """Evaluate the PRD F6 rain flag on `as_of_date` using strictly causal records (<= as_of_date).

    On day `d`:
      - For every day `k` in `[d - lookback_days + 1 .. d]`, sum non-null rainfall over
        `[k - rolling_days + 1 .. k]`.
      - `rain_sum_17d_mm` is the trailing `rolling_days` sum ending on `d`.
      - `peak_17d_in_prior_14d_mm` is the maximum of those rolling sums across the lookback window.
      - `is_active` is True iff `peak_17d_in_prior_14d_mm >= threshold_mm`.
      - Any record with `record_date > as_of_date` is ignored to guarantee zero future leakage.
    """
    if rolling_days <= 0 or lookback_days <= 0:
        raise ValueError("rolling_days and lookback_days must be positive integers")

    span_days = rolling_days + lookback_days - 1
    window_start = as_of_date - timedelta(days=span_days - 1)

    by_date: dict[date, float | None] = {}
    for rec_date, mm in rain_records:
        if window_start <= rec_date <= as_of_date:
            by_date[rec_date] = None if mm is None else float(mm)

    daily_mm: list[float] = []
    missing_days = 0
    valid_days = 0
    for offset in range(span_days):
        cur_date = window_start + timedelta(days=offset)
        val = by_date.get(cur_date)
        if val is None:
            missing_days += 1
            daily_mm.append(0.0)
        else:
            valid_days += 1
            daily_mm.append(val)

    rolling_sums: list[float] = []
    for k_idx in range(rolling_days - 1, span_days):
        start_idx = k_idx - rolling_days + 1
        rolling_sums.append(round(sum(daily_mm[start_idx : k_idx + 1]), 3))

    rain_sum_today = rolling_sums[-1]
    peak_in_lookback = max(rolling_sums)
    is_active = peak_in_lookback >= threshold_mm

    return RainFlagStatus(
        as_of_date=as_of_date,
        rain_sum_17d_mm=rain_sum_today,
        peak_17d_in_prior_14d_mm=peak_in_lookback,
        threshold_mm=float(threshold_mm),
        rolling_window_days=rolling_days,
        lookback_days=lookback_days,
        is_active=is_active,
        missing_days_in_window=missing_days,
        data_available=valid_days > 0,
    )


def evaluate_rain_flag_series(
    rain_df: pd.DataFrame,
    *,
    rolling_days: int = RAIN_ROLLING_WINDOW_DAYS,
    lookback_days: int = RAIN_TRIGGER_LOOKBACK_DAYS,
    threshold_mm: float = RAIN_TRIGGER_THRESHOLD_MM,
) -> pd.DataFrame:
    """Compute historical daily causal F6 rain flags across a rain DataFrame."""
    return compute_rain_b1_series(
        rain_df,
        rolling_days=rolling_days,
        lookback_days=lookback_days,
        threshold_mm=threshold_mm,
    )
