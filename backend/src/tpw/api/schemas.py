"""Pydantic v2 response schemas for the read-only `/api/v1` contract (PRD P7, ADR-015/016/017)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ApiErrorResponse(BaseModel):
    """Standardized structured JSON error payload with Arabic message (GAP-12)."""

    error_code: str = Field(description="Machine-readable error identifier.")
    detail: str = Field(description="Technical English error description.")
    message_ar: str = Field(description="Plain Arabic error explanation for display.")


class HealthResponse(BaseModel):
    """Database health and pipeline freshness summary (`GET /api/v1/health`, GAP-14)."""

    status: Literal["ok", "degraded"]
    service: str
    version: str
    checked_at: datetime
    database_ok: bool
    scene_count: int
    valid_scene_count: int
    rain_day_count: int
    latest_scene_acquired_at: datetime | None
    latest_valid_scene_acquired_at: datetime | None
    latest_rain_date: date | None
    latest_assessment_date: date | None
    last_run_at: datetime | None
    active_model_run_id: str
    preview_cache_count: int


class RainLocationResponse(BaseModel):
    """Single-point upstream Hamrin rainfall location metadata (PRD P5 D2)."""

    name_en: str
    name_ar: str
    lat: float
    lon: float


class RainFlagStatusResponse(BaseModel):
    """Strictly causal F6 rainfall flag and data-availability metadata (ADR-013, ADR-014)."""

    as_of_date: date
    is_active: bool
    data_available: bool
    data_unavailable_reason: str | None
    threshold_mm: float
    rolling_window_days: int
    lookback_days: int
    rain_sum_17d_mm: float | None
    peak_17d_in_prior_14d_mm: float | None
    latest_rain_date: date | None
    rain_age_days: int | None
    valid_days_in_span: int
    span_days: int
    valid_days_in_rolling_window: int
    missing_days_in_window: int


class RainDayItem(BaseModel):
    """One daily rainfall observation with strictly causal 17-day rolling sum.

    `rolling_17d_mm` is `null` whenever the trailing 17-day window fails the availability
    rule (`< 80%` valid finite days or newest valid reading `> 2` days old) unless the
    recorded sum already reaches the trigger threshold (`>= 100 mm`).
    """

    date: date
    mm: float | None
    source: str
    rolling_17d_mm: float | None


class RainHistoryResponse(BaseModel):
    """Daily Hamrin rainfall series plus causal rolling summary (`GET /api/v1/rain`, GAP-08)."""

    location: RainLocationResponse
    from_date: date | None
    to_date: date | None
    threshold_mm: float
    rolling_window_days: int
    lookback_days: int
    summary: RainFlagStatusResponse
    days: list[RainDayItem]


class EtaStationResponse(BaseModel):
    """Approximate, uncalibrated travel-time estimate for one downstream station (PRD F9)."""

    station_en: str
    station_ar: str
    min_hours: float
    max_hours: float
    is_approximate: bool
    is_calibrated: bool
    estimated_arrival_start_baghdad: str | None = None
    estimated_arrival_end_baghdad: str | None = None


class EtaResponse(BaseModel):
    """Travel-time table response (`GET /api/v1/eta` and `CHECK_NOW` status/replay, GAP-11)."""

    is_approximate: bool
    is_calibrated: bool
    reference_utc: datetime | None
    as_of_date: date | None
    display_timezone: str
    expired_count: int
    all_expired: bool
    expired_notice_ar: str | None = None
    disclaimer_en: str
    disclaimer_ar: str
    stations: list[EtaStationResponse]


class ArabicAdvisoryResponse(BaseModel):
    """Approved unchanged deterministic Arabic advisory (PRD F8, ADR-014)."""

    state: Literal["NORMAL", "WATCH", "CHECK_NOW", "STALE"]
    title_ar: str
    reason_ar: str
    last_valid_image_ar: str
    field_check_ar: str
    eta_summary_ar: str | None
    disclaimer_ar: str
    message_ar: str


class StatusResponse(BaseModel):
    """Current operational monitoring state (`GET /api/v1/status`, ADR-015/016)."""

    mode: Literal["live"] = "live"
    as_of_date: date
    last_updated_at: datetime | None
    model_run_id: str
    state: Literal["NORMAL", "WATCH", "CHECK_NOW", "STALE"]
    is_safe_claim: Literal[False] = False
    non_safety_note_ar: str | None
    is_stale: bool
    rain_flag_active: bool
    rain_data_available: bool
    rain_gated_mode: bool
    latest_valid_scene_id: str | None
    latest_valid_acquired_at: datetime | None
    image_age_days: int | None
    latest_attempted_scene_id: str | None
    latest_attempted_reject_reason: str | None
    latest_attempted_reject_reason_ar: str | None
    plume_width_fraction: float | None
    plume_width_threshold: float
    is_anomalous: bool
    is_wide: bool
    rain_sum_17d_mm: float | None
    rain_peak_17d_in_prior_14d_mm: float | None
    rain_threshold_mm: float
    rain_status: RainFlagStatusResponse
    reasons: list[str]
    advisory_heading_ar: str
    advisory: ArabicAdvisoryResponse
    eta: EtaResponse | None


class PreviewMetadataResponse(BaseModel):
    """Georeferenced native 10 m true-color preview metadata (ADR-015 #3, ADR-016, ADR-017)."""

    scene_id: str
    acquired_at: datetime
    image_url: str
    preview_available: bool
    cached: bool
    size_bytes: int | None
    bounds_wgs84: list[float] = Field(description="[min_lon, min_lat, max_lon, max_lat] WGS84.")
    leaflet_bounds: list[list[float]] = Field(
        description="[[south_lat, west_lon], [north_lat, east_lon]] for Leaflet imageOverlay."
    )
    crs: Literal["EPSG:4326"] = "EPSG:4326"
    width_px: int
    height_px: int
    resolution_m: int
    band_composition: Literal["true_color_rgb"] = "true_color_rgb"
    min_zoom: int
    max_zoom: int


class ObservationSummaryResponse(BaseModel):
    """Per-scene summary row for Evidence date list and rejected-images table (GAP-09, GAP-10)."""

    scene_id: str
    acquired_at: datetime
    acquired_date: date
    platform: str
    orbit: str | None
    cloud: float | None
    valid: bool
    reject_reason: str | None
    reject_reason_ar: str | None
    dn_over_up: float | None
    darkening_pct: float | None
    ndti_shift: float | None
    plume_width_fraction: float | None
    plume_width_threshold: float
    is_wide: bool | None
    b1_rain_alert: bool | None
    preview_url: str
    preview_available: bool


class ObservationsListResponse(BaseModel):
    """Paginated newest-first list of satellite observations (`GET /api/v1/observations`)."""

    total: int
    limit: int
    items: list[ObservationSummaryResponse]


class ObservationDetailResponse(ObservationSummaryResponse):
    """Full single-scene details including F3 features and preview metadata (GAP-10)."""

    feature_version: str | None
    features: dict[str, Any] | None
    model_run_id: str
    preview: PreviewMetadataResponse


class ReplaySameDaySceneResponse(BaseModel):
    """Same-day satellite overpass metadata for Replay cells (ADR-015 #6)."""

    scene_id: str
    acquired_at: datetime
    valid: bool
    reject_reason: str | None
    reject_reason_ar: str | None
    plume_width_fraction: float | None
    is_anomalous: bool


class ReplayDayResponse(BaseModel):
    """Strictly causal single-day assessment inside April 2026 replay (PRD F10, GAP-03)."""

    date: date
    state: Literal["NORMAL", "WATCH", "CHECK_NOW", "STALE"]
    is_safe_claim: Literal[False] = False
    non_safety_note_ar: str | None
    is_stale: bool
    is_new_valid_image: bool
    is_carried_state: bool
    day_observation_kind: Literal[
        "new_valid_scene",
        "carried_no_overpass",
        "carried_with_rejected_scene",
        "stale_no_overpass",
        "stale_with_rejected_scene",
    ]
    same_day_scene: ReplaySameDaySceneResponse | None
    latest_valid_scene_id: str | None
    latest_valid_acquired_at: datetime | None
    image_age_days: int | None
    plume_width_fraction: float | None
    plume_width_threshold: float
    is_anomalous: bool
    is_wide: bool
    rain_flag_active: bool
    rain_data_available: bool
    rain_sum_17d_mm: float | None
    rain_peak_17d_in_prior_14d_mm: float | None
    rain_status: RainFlagStatusResponse
    reasons: list[str]
    advisory_heading_ar: str
    advisory: ArabicAdvisoryResponse
    eta: EtaResponse | None


class AprilReplayResponse(BaseModel):
    """Day-by-day strictly causal April 2026 replay (`GET /api/v1/replay/april-2026`)."""

    event_id: Literal["april-2026"] = "april-2026"
    start_date: date
    end_date: date
    strictly_causal: Literal[True] = True
    model_run_id: str
    rain_gated_mode: bool
    total_days: int
    days: list[ReplayDayResponse]


class GeoJsonPolygonGeometry(BaseModel):
    """RFC 7946 GeoJSON Polygon geometry in WGS84 [lon, lat] coordinate order."""

    type: Literal["Polygon"] = "Polygon"
    coordinates: list[list[list[float]]]


class GeoJsonFeature(BaseModel):
    """Single GeoJSON Feature."""

    model_config = ConfigDict(populate_by_name=True)

    type: Literal["Feature"] = "Feature"
    id: str
    properties: dict[str, Any]
    geometry: GeoJsonPolygonGeometry


class RiverGeometryResponse(BaseModel):
    """Static pre-2026 river corridor & AOI GeoJSON (`GET /api/v1/geometry/river`, ADR-015 #3)."""

    type: Literal["FeatureCollection"] = "FeatureCollection"
    crs: Literal["EPSG:4326"] = "EPSG:4326"
    bbox: list[float]
    plume_outline_included: Literal[False] = False
    note_ar: str
    features: list[GeoJsonFeature]
