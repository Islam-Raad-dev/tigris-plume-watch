"""Approximate, uncalibrated downstream travel-time table (PRD P6 F9)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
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
ETA_EXPIRED_AR: str = (
    "انتهت نطاقات زمن الوصول التقديرية المحسوبة من هذه الصورة الفضائية قبل تاريخ هذا التقييم، "
    "وهذا لا يعني أن النهر آمن؛ يُرجى الاعتماد على الفحص الميداني."
)


def _normalize_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def build_eta_table(
    reference_utc: datetime | None = None,
    *,
    as_of_date: date | None = None,
    stations: tuple[DownstreamEta, ...] = DOWNSTREAM_ETA_TABLE,
) -> dict[str, Any]:
    """Return the PRD F9 travel-time table, omitting any arrival window ended before as_of_date.

    Known limitation (ADR-014): expiry filtering is date-level (`end_bgd.date() < as_of_date`),
    not hour-level within `as_of_date`.
    """
    ref_utc = None if reference_utc is None else _normalize_utc(reference_utc)
    rows: list[dict[str, Any]] = []
    expired_count = 0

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
            if as_of_date is not None and end_bgd.date() < as_of_date:
                expired_count += 1
                continue
            item["estimated_arrival_start_baghdad"] = start_bgd.isoformat(timespec="minutes")
            item["estimated_arrival_end_baghdad"] = end_bgd.isoformat(timespec="minutes")
        rows.append(item)

    all_expired = ref_utc is not None and as_of_date is not None and len(rows) == 0
    return {
        "is_approximate": True,
        "is_calibrated": False,
        "reference_utc": None if ref_utc is None else ref_utc.isoformat(),
        "as_of_date": None if as_of_date is None else as_of_date.isoformat(),
        "display_timezone": "Asia/Baghdad",
        "expired_count": expired_count,
        "all_expired": all_expired,
        "disclaimer_en": ETA_DISCLAIMER_EN,
        "disclaimer_ar": ETA_DISCLAIMER_AR,
        "stations": rows,
    }


def format_eta_summary_ar(
    reference_utc: datetime | None = None,
    *,
    as_of_date: date | None = None,
    stations: tuple[DownstreamEta, ...] = DOWNSTREAM_ETA_TABLE,
) -> str:
    """Format the PRD F9 travel-time table in plain Arabic, never showing expired windows."""
    eta = build_eta_table(reference_utc=reference_utc, as_of_date=as_of_date, stations=stations)
    if eta["all_expired"]:
        return "\n".join(
            [
                "نطاقات زمن الوصول التقريبية (تقديرية وغير معايرة):",
                ETA_EXPIRED_AR,
            ]
        )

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

    if eta["expired_count"] > 0:
        lines.append(
            "ملاحظة: تم استبعاد المحطات التي انتهى نطاق وصولها التقديري قبل تاريخ هذا التقييم "
            "(وهذا لا يعني أن النهر آمن)."
        )
    return "\n".join(lines)
