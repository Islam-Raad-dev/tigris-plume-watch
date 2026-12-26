"""Open-Meteo daily rainfall history (ERA5) and recent rain ingestion (D2, D3).

Weather data by Open-Meteo.com (CC BY 4.0, non-commercial free tier).
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from tpw.config import (
    DEFAULT_HTTP_MAX_RETRIES,
    DEFAULT_HTTP_TIMEOUT_SECONDS,
    HAMRIN_LAT,
    HAMRIN_LON,
    OPEN_METEO_ARCHIVE_URL,
    OPEN_METEO_FORECAST_URL,
)
from tpw.db.models import RainDay, utc_now
from tpw.ingest.http import request_with_retries

logger = logging.getLogger(__name__)

SOURCE_ARCHIVE = "open-meteo-archive"
SOURCE_FORECAST = "open-meteo-forecast"


@dataclass(frozen=True, slots=True)
class RainRecord:
    """Single calendar day of daily precipitation total (mm) at Hamrin basin."""

    date: date
    mm: float | None
    source: str


@dataclass(frozen=True, slots=True)
class RainGapReport:
    """Completeness and gap summary across a calendar date range."""

    start_date: date
    end_date: date
    expected_days: int
    present_days: int
    missing_dates: tuple[date, ...]
    null_value_dates: tuple[date, ...]
    archive_days: int
    forecast_days: int

    @property
    def total_gap_days(self) -> int:
        return len(self.missing_dates) + len(self.null_value_dates)


@dataclass(frozen=True, slots=True)
class RainIngestSummary:
    """Counts and gap analysis for a rainfall ingestion run."""

    inserted: int
    updated: int
    skipped: int
    archive_rows: int
    forecast_rows: int
    gaps: RainGapReport


def parse_open_meteo_daily(
    payload: Mapping[str, Any],
    *,
    source: str,
    max_date: date | None = None,
) -> list[RainRecord]:
    """Parse Open-Meteo daily precipitation_sum payload, blocking dates beyond max_date."""
    daily = payload.get("daily")
    if not isinstance(daily, Mapping):
        raise ValueError("Open-Meteo response missing 'daily' section")

    times = daily.get("time")
    precip = daily.get("precipitation_sum")
    if not isinstance(times, Sequence) or not isinstance(precip, Sequence):
        raise ValueError("Open-Meteo 'daily' section missing 'time' or 'precipitation_sum'")
    if len(times) != len(precip):
        raise ValueError(
            f"Open-Meteo daily array length mismatch: time={len(times)} vs precip={len(precip)}"
        )

    records: list[RainRecord] = []
    for raw_day, raw_mm in zip(times, precip, strict=True):
        day = date.fromisoformat(str(raw_day))
        if max_date is not None and day > max_date:
            continue
        mm = float(raw_mm) if raw_mm is not None else None
        records.append(RainRecord(date=day, mm=mm, source=source))
    return records


def load_rain_json(
    path: Path,
    *,
    source: str = SOURCE_ARCHIVE,
    max_date: date | None = None,
) -> list[RainRecord]:
    """Load Open-Meteo daily rainfall records from a local cached JSON file."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    return parse_open_meteo_daily(payload, source=source, max_date=max_date)


def fetch_rain_archive(
    *,
    start_date: date,
    end_date: date,
    latitude: float = HAMRIN_LAT,
    longitude: float = HAMRIN_LON,
    url: str = OPEN_METEO_ARCHIVE_URL,
    cache_path: Path | None = None,
    client: httpx.Client | None = None,
    timeout_seconds: float = DEFAULT_HTTP_TIMEOUT_SECONDS,
    max_retries: int = DEFAULT_HTTP_MAX_RETRIES,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> list[RainRecord]:
    """Fetch ERA5 historical daily precipitation from Open-Meteo Archive API (D2)."""
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "daily": "precipitation_sum",
        "timezone": "UTC",
    }
    own_client = client is None
    http_client = client or httpx.Client(timeout=timeout_seconds)
    try:
        response = request_with_retries(
            http_client,
            "GET",
            url,
            params=params,
            timeout=timeout_seconds,
            max_retries=max_retries,
            sleep_fn=sleep_fn,
        )
        payload = response.json()
    finally:
        if own_client:
            http_client.close()

    if cache_path is not None:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps(payload), encoding="utf-8")

    return parse_open_meteo_daily(payload, source=SOURCE_ARCHIVE, max_date=end_date)


def fetch_rain_recent(
    *,
    past_days: int = 14,
    as_of_date: date | None = None,
    latitude: float = HAMRIN_LAT,
    longitude: float = HAMRIN_LON,
    url: str = OPEN_METEO_FORECAST_URL,
    cache_path: Path | None = None,
    client: httpx.Client | None = None,
    timeout_seconds: float = DEFAULT_HTTP_TIMEOUT_SECONDS,
    max_retries: int = DEFAULT_HTTP_MAX_RETRIES,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> list[RainRecord]:
    """Fetch recent daily precipitation via Open-Meteo Forecast API past_days (D3).

    Verified parameters: daily=precipitation_sum, past_days=<1..92>, forecast_days=1, timezone=UTC.
    Dates strictly after as_of_date (default today UTC) are discarded to prevent future leakage.
    """
    cutoff = as_of_date or datetime.now(UTC).date()
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "daily": "precipitation_sum",
        "past_days": past_days,
        "forecast_days": 1,
        "timezone": "UTC",
    }
    own_client = client is None
    http_client = client or httpx.Client(timeout=timeout_seconds)
    try:
        response = request_with_retries(
            http_client,
            "GET",
            url,
            params=params,
            timeout=timeout_seconds,
            max_retries=max_retries,
            sleep_fn=sleep_fn,
        )
        payload = response.json()
    finally:
        if own_client:
            http_client.close()

    if cache_path is not None:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps(payload), encoding="utf-8")

    return parse_open_meteo_daily(payload, source=SOURCE_FORECAST, max_date=cutoff)


def upsert_rain_days(
    session: Session,
    records: Sequence[RainRecord],
) -> tuple[int, int, int]:
    """Idempotently upsert rain records with ERA5 archive taking precedence over forecast."""
    inserted = 0
    updated = 0
    skipped = 0
    seen_in_batch: dict[date, RainDay] = {}

    for rec in records:
        existing = seen_in_batch.get(rec.date) or session.get(RainDay, rec.date)
        if existing is None:
            row = RainDay(
                date=rec.date,
                mm=rec.mm,
                source=rec.source,
                updated_at=utc_now(),
            )
            session.add(row)
            seen_in_batch[rec.date] = row
            inserted += 1
            continue

        # Never downgrade a non-null ERA5 archive value with provisional forecast data.
        if (
            existing.source == SOURCE_ARCHIVE
            and existing.mm is not None
            and rec.source == SOURCE_FORECAST
        ):
            skipped += 1
            continue

        # Never overwrite an existing numeric observation with a null gap.
        if rec.mm is None and existing.mm is not None:
            skipped += 1
            continue

        if existing.mm == rec.mm and existing.source == rec.source:
            skipped += 1
            continue

        existing.mm = rec.mm
        existing.source = rec.source
        existing.updated_at = utc_now()
        seen_in_batch[rec.date] = existing
        updated += 1

    session.flush()
    return inserted, updated, skipped


def analyze_rain_gaps(
    session: Session,
    start_date: date,
    end_date: date,
) -> RainGapReport:
    """Compute missing calendar dates and null-value dates across [start_date, end_date]."""
    if end_date < start_date:
        raise ValueError(f"end_date ({end_date}) cannot be earlier than start_date ({start_date})")

    stmt = select(RainDay).where(RainDay.date >= start_date, RainDay.date <= end_date)
    rows = {row.date: row for row in session.scalars(stmt).all()}

    expected_days = (end_date - start_date).days + 1
    missing: list[date] = []
    null_dates: list[date] = []
    archive_days = 0
    forecast_days = 0

    cursor = start_date
    while cursor <= end_date:
        row = rows.get(cursor)
        if row is None:
            missing.append(cursor)
        elif row.mm is None:
            null_dates.append(cursor)
        else:
            if row.source == SOURCE_ARCHIVE:
                archive_days += 1
            elif row.source == SOURCE_FORECAST:
                forecast_days += 1
        cursor += timedelta(days=1)

    return RainGapReport(
        start_date=start_date,
        end_date=end_date,
        expected_days=expected_days,
        present_days=len(rows),
        missing_dates=tuple(missing),
        null_value_dates=tuple(null_dates),
        archive_days=archive_days,
        forecast_days=forecast_days,
    )


def format_gap_report(report: RainGapReport, *, max_dates_shown: int = 10) -> str:
    """Format a concise human-readable gap summary for logs and reports."""
    missing_preview = ", ".join(d.isoformat() for d in report.missing_dates[:max_dates_shown])
    null_preview = ", ".join(d.isoformat() for d in report.null_value_dates[:max_dates_shown])
    if len(report.missing_dates) > max_dates_shown:
        missing_preview += f" (+{len(report.missing_dates) - max_dates_shown} more)"
    if len(report.null_value_dates) > max_dates_shown:
        null_preview += f" (+{len(report.null_value_dates) - max_dates_shown} more)"

    return (
        f"rain_range={report.start_date.isoformat()}..{report.end_date.isoformat()} "
        f"expected={report.expected_days} present={report.present_days} "
        f"archive_valid={report.archive_days} forecast_valid={report.forecast_days} "
        f"total_gaps={report.total_gap_days} "
        f"missing=[{missing_preview}] null_values=[{null_preview}]"
    )


def ingest_rain(
    session: Session,
    *,
    start_date: date,
    end_date: date,
    archive_records: Sequence[RainRecord],
    recent_records: Sequence[RainRecord] = (),
) -> RainIngestSummary:
    """Upsert archive and recent rain records, commit, and report gaps across the range."""
    ins_a, upd_a, skip_a = upsert_rain_days(session, archive_records)
    ins_r, upd_r, skip_r = upsert_rain_days(session, recent_records)
    session.commit()

    gaps = analyze_rain_gaps(session, start_date, end_date)
    logger.info("Rain gap report: %s", format_gap_report(gaps))

    return RainIngestSummary(
        inserted=ins_a + ins_r,
        updated=upd_a + upd_r,
        skipped=skip_a + skip_r,
        archive_rows=len(archive_records),
        forecast_rows=len(recent_records),
        gaps=gaps,
    )
