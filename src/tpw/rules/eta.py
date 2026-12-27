"""Approximate, uncalibrated downstream travel-time table (PRD P6 F9)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from tpw.config import BAGHDAD_TZ, DOWNSTREAM_ETA_TABLE, DownstreamEta

ETA_DISCLAIMER_EN: str = (
    "Approximate, uncalibrated travel-time estimates from the Diyala-Tigris confluence; "
    "actual arrival times vary with Tigris discharge, water level, and local flow."
)
ETA_DISCLAIMER_AR: str = (
    "أوقات الوصول التالية تقديرية وغير معايرة ميدانياً من مصب ديالى في دجلة، "
    "وتختلف فعلياً حسب تصريف النهر ومنسوب المياه."
)


def _normalize_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def build_eta_table(
    reference_utc: datetime | None = None,
    *,
    stations: tuple[DownstreamEta, ...] = DOWNSTREAM_ETA_TABLE,
) -> dict[str, Any]:
    """Return the PRD F9 travel-time table, always explicitly flagged as approximate estimate."""
    ref_utc = None if reference_utc is None else _normalize_utc(reference_utc)
    rows: list[dict[str, Any]] = []
    for st in stations:
        item: dict[str, Any] = {
            "station_en": st.station_en,
            "station_ar": st.station_ar,
            "min_hours": st.min_hours,
            "max_hours": st.max_hours,
            "is_approximate": True,
            "is_calibrated": False,
        }
        if ref_utc is not None:
            start_bgd = (ref_utc + timedelta(hours=st.min_hours)).astimezone(BAGHDAD_TZ)
            end_bgd = (ref_utc + timedelta(hours=st.max_hours)).astimezone(BAGHDAD_TZ)
            item["estimated_arrival_start_baghdad"] = start_bgd.isoformat(timespec="minutes")
            item["estimated_arrival_end_baghdad"] = end_bgd.isoformat(timespec="minutes")
        rows.append(item)

    return {
        "is_approximate": True,
        "is_calibrated": False,
        "reference_utc": None if ref_utc is None else ref_utc.isoformat(),
        "display_timezone": "Asia/Baghdad",
        "disclaimer_en": ETA_DISCLAIMER_EN,
        "disclaimer_ar": ETA_DISCLAIMER_AR,
        "stations": rows,
    }


def format_eta_summary_ar(
    reference_utc: datetime | None = None,
    *,
    stations: tuple[DownstreamEta, ...] = DOWNSTREAM_ETA_TABLE,
) -> str:
    """Format the PRD F9 downstream travel-time table in plain Arabic as an approximate estimate."""
    eta = build_eta_table(reference_utc=reference_utc, stations=stations)
    lines: list[str] = [
        "نطاقات زمن الوصول التقريبية (تقديرية وغير معايرة):",
        ETA_DISCLAIMER_AR,
    ]
    for st in eta["stations"]:
        line = f"• {st['station_ar']}: من {st['min_hours']:.1f} إلى {st['max_hours']:.1f} ساعة"
        if "estimated_arrival_start_baghdad" in st:
            start_short = str(st["estimated_arrival_start_baghdad"])[:16].replace("T", " ")
            end_short = str(st["estimated_arrival_end_baghdad"])[:16].replace("T", " ")
            line += f" (تقديرياً بين {start_short} و {end_short} بتوقيت بغداد)"
        lines.append(line)
    return "\n".join(lines)
