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

# Static WGS84 Tigris channel corridor polygons inside UP_SLICE and DN_SLICE (T2.2, PRD P6 F2)
# Origin: Permanent Tigris channel geometry traced from 2018-2025 clear-sky (<5% cloud) water
# occurrence (pre-2026 only, zero 2026 leakage) with ~4 px levee margin to exclude off-channel
# urban shadows, fish ponds, canals, and flooded fields while covering low-to-flood river stages.
UPSTREAM_WATER_POLYGON_WGS84: tuple[tuple[float, float], ...] = (
    (44.474754, 33.231218),
    (44.481289, 33.231462),
    (44.492184, 33.231507),
    (44.495458, 33.230657),
    (44.498735, 33.229159),
    (44.498761, 33.224627),
    (44.495484, 33.226125),
    (44.492211, 33.226975),
    (44.481311, 33.227793),
    (44.474772, 33.228197),
    (44.474754, 33.231218),
)
DOWNSTREAM_WATER_POLYGON_WGS84: tuple[tuple[float, float], ...] = (
    (44.493619, 33.209500),
    (44.491896, 33.206040),
    (44.489084, 33.202576),
    (44.486055, 33.199110),
    (44.484109, 33.196512),
    (44.481075, 33.193910),
    (44.478047, 33.190444),
    (44.487630, 33.190484),
    (44.488916, 33.193942),
    (44.489990, 33.196537),
    (44.491500, 33.199133),
    (44.494094, 33.202596),
    (44.496688, 33.206060),
    (44.499065, 33.209522),
    (44.493619, 33.209500),
)

# Sentinel-2 L2A SCL invalid classes for optical river screening (T2.2, PRD P6 F2)
# Origin: ESA Sentinel-2 L2A SCL ATBD — 0=NoData, 1=Saturated/Defective, 3=CloudShadow,
# 8=CloudMediumProb, 9=CloudHighProb, 10=ThinCirrus, 11=Snow/Ice.
# Class 2 (Dark Area/Shadow) is kept because Sen2Cor frequently flags dark Diyala plumes
# as class 2. Class 6 (Water) is combined with NDWI>0.02 inside static river polygons so
# hazy/hyper-turbid flood water (where NIR>Green makes NDWI<0) still resolves the channel.
SCREENING_SCL_INVALID_CLASSES: frozenset[int] = frozenset({0, 1, 3, 8, 9, 10, 11})
SCREENING_SCL_CLOUD_SHADOW_CLASS: int = 3
SCREENING_SCL_WATER_CLASS: int = 6
# Maximum allowed invalid-SCL fraction within either river corridor polygon -> SKIP_CLOUD_SCL
SCREENING_MAX_CORRIDOR_INVALID_FRAC: float = 0.25
# Maximum allowed SCL=3 cloud-shadow fraction across the surrounding UP_SLICE / DN_SLICE
# land reach boxes -> SKIP_CLOUD_SHADOW_SCL (catches Sen2Cor shadow misses over dark water).
SCREENING_MAX_REACH_SHADOW_FRAC: float = 0.10

# Sunglint correction parameters (T2.3, ADR-008)
# Origin: Hedley et al. (2005) SWIR16 regression over screened river water pixels plus
# an asymmetric SWIR16 specular-glint safety guard (|up_swir - dn_swir| > 400.0 ->
# SKIP_GLINT_ASYMMETRIC). Selected strictly on 2018-2025 data (achieves 0/19 labeled
# invalid alerts and 17 non-event episodes across 2018-2025 without rejecting any
# 2018-2025 wide scene; 2026 was held out and reported once afterward).
GLINT_DEFAULT_METHOD: str = "hedley_swir"
GLINT_MAX_DELTA_SWIR: float = 400.0
GLINT_HEDLEY_MAX_SLOPE: float = 2.0
GLINT_FLOOR_PERCENTILE: float = 5.0

# Cross-river plume width transect constants (T2.4, PRD P6 F4)
# Origin: Straight, island-free single-channel downstream Tigris reach inside
# DOWNSTREAM_WATER_POLYGON_WGS84 (between small sandbar rows 215-224 and split island
# rows 272-297), traced strictly from 2018-2025 clear-sky occurrence (zero 2026 leakage).
# Dark ratio threshold 0.75 (>=25% darkening below upstream reference) orders 2018-2025
# provisional class medians (normal 0.000, narrow 0.443, wide 0.710), though individual
# scenes still overlap across classes (detailed in reports/plume_width_t24.md).
PLUME_TRANSECT_START_RC: tuple[float, float] = (228.0, 87.0)
PLUME_TRANSECT_END_RC: tuple[float, float] = (266.0, 58.0)
PLUME_TRANSECT_HALF_WIDTH_PX: float = 12.0
PLUME_N_TRANSECTS: int = 10
PLUME_DARK_RATIO_THRESHOLD: float = 0.75
PLUME_MIN_TRANSECT_WATER_PX: int = 4
PLUME_MIN_VALID_TRANSECTS: int = 3

# Upstream Hamrin rainfall point (origin: PRD P5 D2)
HAMRIN_LAT: float = 34.12
HAMRIN_LON: float = 44.97

# Provisional rainfall risk flag parameters (origin: PRD P6 F6)
RAIN_ROLLING_WINDOW_DAYS: int = 17
RAIN_TRIGGER_LOOKBACK_DAYS: int = 14
RAIN_TRIGGER_THRESHOLD_MM: float = 100.0

# Rain data availability safeguards (T3.1, ADR-013)
# Origin: A 17-day/14-day rain flag cannot claim rainfall is below threshold if rain data is
# mostly missing or outdated. Requires >= 80% non-null daily records in BOTH the full 30-day
# evaluation span (>= 24/30 days) and the trailing 17-day storm window (>= 14/17 days, at most
# 3 missing days), plus latest non-null record within <= 2 days of as_of_date (tolerates a
# brief 1-2 day Open-Meteo archive/forecast delay while catching >= 3-day outages).
# An already-triggered rain flag stays active regardless of subsequent missing/outdated days.
RAIN_MIN_VALID_FRACTION: float = 0.80
RAIN_MAX_STALE_DAYS: int = 2

# Freshness threshold for STALE state (origin: PRD P6 F7)
STALE_AFTER_DAYS: int = 7

# Minimum cross-river plume width fraction for CHECK_NOW state (T3.1, PRD P6 F7)
# Origin: Selected strictly on 2018-2025 M1 LOYO data (zero 2026 tuning) matching the
# physical half-channel boundary (>= 50% of downstream river width darker than upstream
# reference, PRD P5). On 2018-2025 (K=30 M1 alerts), >= 0.50 hits the 7-episode floor
# (down from 10) while keeping 10/10 non-outlier 2018-2025 wide scenes with a 0.146 margin
# below 2019-02-21 (0.6458), dropping only low-contrast 2019-04-04 (0.0417).
# Documented risk: requiring plume width can downgrade moderate-contrast wide plumes.
CHECK_NOW_MIN_PLUME_WIDTH: float = 0.50

# Gate G2 toggle: whether the provisional B1 rain flag gates image CHECK_NOW alerts (T3.1)
# Origin: PRD P6 F6/F7 & ADR-013 (owner approved Option A: False = ungated image alerts,
# rain = WATCH).
RAIN_GATES_IMAGE_ALERTS_DEFAULT: bool = False

# Evaluation protocol constants (origin: PRD P4, P10, ADR-009)
EVAL_EPISODE_GAP_DAYS: int = 7
EVAL_EVENT_START_DATE: date = date(2026, 4, 1)
EVAL_EVENT_END_DATE: date = date(2026, 4, 30)
EVAL_TARGET_FIRST_ALERT_DATE: date = date(2026, 4, 5)

# Gate G1 ML adoption thresholds over B0-prep (origin: PRD P10, ADR-009, locked before T2.5)
G1_B0_MAX_NON_EVENT_EPISODES: int = 21  # >= 50% reduction from frozen B0's 43 episodes
G1_ML_MAX_NON_EVENT_EPISODES: int = 14
G1_ML_MIN_WIDE_DETECTED: int = 16
G1_ML_MAX_INVALID_ALERTS: int = 0
G1_ML_MIN_VALID_SCENES: int = 861

# Unsupervised anomaly model hyperparameters (T2.5, PRD P6 F5)
# Origin: Selected strictly on 2018-2025 LOYO (zero 2026 data) for IsolationForest stability
# across seeds 42..46 while using strictly training-fold median/MAD darkening direction guard
# (no frozen B0 2024-2026 constants). Locked before inspecting any 2026 model output.
MODEL_N_ESTIMATORS: int = 300
MODEL_RANDOM_STATE: int = 42
MODEL_CONTAMINATION_Q: float = 0.03
MODEL_MIN_DARKENING_RZ: float = 1.5

# Default network safeguards (origin: AGENTS.md section 7, PRD P11)
DEFAULT_HTTP_TIMEOUT_SECONDS: float = 30.0
DEFAULT_HTTP_MAX_RETRIES: int = 3

# Daily automation pipeline defaults (origin: PRD P6 F12, ADR-019, ADR-020, T4.1)
# - DAILY_CRON_UTC ("17 15 * * *" = 15:17 UTC / 18:17 Asia/Baghdad): all 1,001 historical
#   Sentinel-2 overpasses over the confluence occurred 07:36-08:16 UTC; +7h gives ESA L2A
#   and Earth Search STAC time to index same-day scenes while avoiding :00 cron congestion.
# - Lookbacks cover Sentinel-2 revisit/indexing lag, Open-Meteo ERA5 ~5-day archive lag,
#   and F6's 30-day (17d + 14d - 1) rain evaluation window while capping multi-week catch-up.
DAILY_JOB_NAME: str = "daily_pipeline"
DAILY_CRON_UTC: str = "17 15 * * *"
DAILY_SCENE_LOOKBACK_DAYS: int = 14
DAILY_MAX_CATCHUP_DAYS: int = 90
DAILY_RAIN_ARCHIVE_LOOKBACK_DAYS: int = 30
DAILY_RAIN_ARCHIVE_LAG_DAYS: int = 5
DAILY_RAIN_RECENT_PAST_DAYS: int = 14

# Active adopted model run ID (origin: ADR-011 Gate G1 owner adoption of M1)
ACTIVE_MODEL_RUN_ID: str = "m1_iforest_v1"

# Website Arabic display constants kept outside frozen src/tpw/rules/advisory.py
# Origin: ADR-015 #2 (explicit farmer advisory heading) and ADR-015 #9 (non-safety note on NORMAL)
ADOPTED_ADVISORY_HEADING_AR: str = "الإرشاد الموجه للمربي"
NORMAL_NON_SAFETY_NOTE_AR: str = "هذا لا يعني أن الماء آمن."

# On-demand native 10 m true-color map preview constants (origin: ADR-015 #3, ADR-016, ADR-017)
# Stored in a separate preview cache dir so data/sentinel2_cache/ and F3 features stay untouched.
# Native 10 m span over CONFLUENCE_BBOX (6,090.8 m x 7,234.8 m) is 609x718 px (height, width).
# Fixed reflectance stretch matches label_pack.py so clouds/glare remain visibly bright.
PREVIEW_RESOLUTION_M: int = 10
PREVIEW_OUT_SHAPE: tuple[int, int] = (718, 609)  # (height_px, width_px)
PREVIEW_BANDS: tuple[str, ...] = ("red", "green", "blue")
PREVIEW_STRETCH_LOW: float = 200.0
PREVIEW_STRETCH_HIGH: float = 3200.0
PREVIEW_STRETCH_GAMMA: float = 0.85
PREVIEW_WARP_PAD_DEG: float = 0.002
PREVIEW_MAP_MIN_ZOOM: int = 11
PREVIEW_MAP_MAX_ZOOM: int = 15

# Preview LRU cache size cap & concurrency guardrails (origin: ADR-018, T3.3)
# 100 MB holds ~109 native 10 m PNGs (~0.913 MB mean) on Render's ephemeral disk;
# Semaphore(1) bounds concurrent GDAL warps inside Render Free's 512 MB RAM ceiling.
PREVIEW_CACHE_MAX_BYTES_DEFAULT: int = 100 * 1024 * 1024
PREVIEW_MAX_CONCURRENT_RENDERS: int = 1

# Read-only CORS allowlist constants for post-Gate-G3 static PWA (origin: ADR-018, T3.3)
CORS_ALLOWED_METHODS: tuple[str, ...] = ("GET",)
CORS_EXPOSED_HEADERS: tuple[str, ...] = (
    "X-TPW-Bounds-WGS84",
    "X-TPW-Width-Px",
    "X-TPW-Height-Px",
    "X-TPW-Resolution-M",
    "X-TPW-Band-Composition",
    "X-TPW-Cache-Status",
)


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
    preview_cache_dir: Path = Field(default=Path("data/preview_cache"))
    preview_cache_max_bytes: int = Field(default=PREVIEW_CACHE_MAX_BYTES_DEFAULT, ge=0)
    cors_origins: str = Field(default="")
    reports_dir: Path = Field(default=Path("reports"))
    log_level: str = Field(default="INFO")
    http_timeout_seconds: float = Field(default=DEFAULT_HTTP_TIMEOUT_SECONDS, gt=0)
    http_max_retries: int = Field(default=DEFAULT_HTTP_MAX_RETRIES, ge=0)

    def parsed_cors_origins(self) -> list[str]:
        """Return explicit normalized CORS origins from `TPW_CORS_ORIGINS` (empty = closed)."""
        origins: list[str] = []
        for raw in self.cors_origins.split(","):
            cleaned = raw.strip().rstrip("/")
            if not cleaned:
                continue
            if cleaned == "*":
                raise ValueError(
                    "Wildcard '*' is not allowed in TPW_CORS_ORIGINS; specify explicit origins."
                )
            if cleaned not in origins:
                origins.append(cleaned)
        return origins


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
