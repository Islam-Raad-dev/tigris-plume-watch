"""Central configuration and domain constants for Tigris Plume Watch.

Every domain constant records its origin in a comment per AGENTS.md section 7.
Timestamps are stored in UTC and displayed in Asia/Baghdad.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Timezones (origin: AGENTS.md section 7)
TIMEZONE_STORAGE = "UTC"
TIMEZONE_DISPLAY = "Asia/Baghdad"
UTC_TZ = ZoneInfo(TIMEZONE_STORAGE)
BAGHDAD_TZ = ZoneInfo(TIMEZONE_DISPLAY)

# External data endpoints (origin: PRD P5 D1-D3)
STAC_API_URL = "https://earth-search.aws.element84.com/v1/search"
STAC_COLLECTION = "sentinel-2-l2a"
OPEN_METEO_ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

# Diyala-Tigris confluence AOI and baseline B0 constants
# Origin: PRD P4 and frozen Phase 5 feasibility script (test_frozen_backtest_2018_2026.py).
# Caveat (PRD P4): MEDIAN_RATIO / MAD_RATIO / GLINT_MAX were selected using 2024-2026 data
# including the April 2026 event; kept strictly frozen for baseline B0 reproduction.
CONFLUENCE_BBOX: tuple[float, float, float, float] = (44.475, 33.190, 44.540, 33.255)
CONFLUENCE_OUT_SHAPE: tuple[int, int] = (300, 300)
BASELINE_NDWI_THRESHOLD: float = 0.02
BASELINE_MIN_WATER_PX: int = 20
BASELINE_UP_SLICE: tuple[int, int, int, int] = (100, 180, 0, 110)  # row0, row1, col0, col1
BASELINE_DN_SLICE: tuple[int, int, int, int] = (210, 298, 10, 120)  # row0, row1, col0, col1
BASELINE_GLINT_MAX_BRIGHTNESS: float = 2200.0
BASELINE_MEDIAN_RATIO: float = 0.985
BASELINE_MAD_RATIO: float = 0.105
BASELINE_RZ_ALERT_THRESHOLD: float = 1.5

# Upstream Hamrin rainfall point (origin: PRD P5 D2)
HAMRIN_LAT: float = 34.12
HAMRIN_LON: float = 44.97

# Provisional rainfall risk flag parameters (origin: PRD P6 F6)
RAIN_ROLLING_WINDOW_DAYS: int = 17
RAIN_TRIGGER_LOOKBACK_DAYS: int = 14
RAIN_TRIGGER_THRESHOLD_MM: float = 100.0

# Freshness threshold for STALE state (origin: PRD P6 F7)
STALE_AFTER_DAYS: int = 7

# Evaluation protocol constants (origin: PRD P4, P10)
EVAL_EPISODE_GAP_DAYS: int = 7
EVAL_EVENT_START_DATE: date = date(2026, 4, 1)
EVAL_EVENT_END_DATE: date = date(2026, 4, 30)
EVAL_TARGET_FIRST_ALERT_DATE: date = date(2026, 4, 5)

# Default network safeguards (origin: AGENTS.md section 7, PRD P11)
DEFAULT_HTTP_TIMEOUT_SECONDS: float = 30.0
DEFAULT_HTTP_MAX_RETRIES: int = 3


@dataclass(frozen=True, slots=True)
class DownstreamEta:
    """Approximate, uncalibrated downstream travel-time estimate (origin: PRD P6 F9)."""

    station_en: str
    station_ar: str
    min_hours: float
    max_hours: float


# Approximate, uncalibrated travel-time ranges from the confluence (origin: PRD P6 F9)
DOWNSTREAM_ETA_TABLE: tuple[DownstreamEta, ...] = (
    DownstreamEta("Suwaira", "الصويرة", 17.5, 29.2),
    DownstreamEta("Aziziyah", "العزيزية", 26.1, 43.5),
    DownstreamEta("Zubaydiyah", "الزبيدية", 33.7, 56.2),
    DownstreamEta("Numaniyah", "النعمانية", 46.9, 78.1),
    DownstreamEta("Kut", "الكوت", 60.7, 101.1),
)


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables and optional .env file."""

    model_config = SettingsConfigDict(
        env_prefix="TPW_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = Field(default="sqlite:///data/tpw.db")
    data_dir: Path = Field(default=Path("data"))
    reports_dir: Path = Field(default=Path("reports"))
    log_level: str = Field(default="INFO")
    http_timeout_seconds: float = Field(default=DEFAULT_HTTP_TIMEOUT_SECONDS, gt=0)
    http_max_retries: int = Field(default=DEFAULT_HTTP_MAX_RETRIES, ge=0)
    telegram_bot_token: str = Field(default="")
    telegram_operator_chat_id: str = Field(default="")


def get_settings() -> Settings:
    """Create a Settings instance from the current environment."""
    return Settings()


def configure_logging(level: str = "INFO") -> None:
    """Configure root logging with UTC-friendly ISO timestamps."""
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(
        level=numeric_level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logging.getLogger("rasterio.session").setLevel(logging.WARNING)
