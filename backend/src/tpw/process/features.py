"""Canonical per-scene feature extraction and persistence (T2.5, PRD P6 F3).

Every feature in `f3_v1` is strictly single-scene or strictly causal (rainfall <= scene_date)
and reproducible directly from `scene_id` plus cached bands and DB records.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import rasterio
from sqlalchemy import select
from sqlalchemy.orm import Session

from tpw.config import (
    BASELINE_GLINT_MAX_BRIGHTNESS,
    BASELINE_MIN_WATER_PX,
    GLINT_DEFAULT_METHOD,
    GLINT_MAX_DELTA_SWIR,
    PLUME_DARK_RATIO_THRESHOLD,
    PLUME_N_TRANSECTS,
    RAIN_ROLLING_WINDOW_DAYS,
    RAIN_TRIGGER_LOOKBACK_DAYS,
    RAIN_TRIGGER_THRESHOLD_MM,
    SCREENING_MAX_CORRIDOR_INVALID_FRAC,
    SCREENING_MAX_REACH_SHADOW_FRAC,
)
from tpw.db.models import Feature, RainDay, Scene, utc_now
from tpw.process.glint import apply_hedley_deglint, compute_deglinted_contrast
from tpw.process.plume_width import build_downstream_transects, compute_plume_width
from tpw.process.screening import build_confluence_water_polygons, extract_screened_water_masks

FEATURE_VERSION_F3 = "f3_v1"
F3_REQUIRED_BANDS: tuple[str, ...] = ("green", "red", "nir", "swir16", "scl")


@dataclass(frozen=True, slots=True)
class SceneFeatureVector:
    """Complete per-scene F3 feature record reproducible from `scene_id`."""

    scene_id: str
    acquired_date: str
    valid: bool
    reject_reason: str | None
    up_px: int
    dn_px: int
    aoi_scl_invalid_frac: float | None
    dn_reach_shadow_frac: float | None
    up_br: float | None
    dn_br: float | None
    dn_over_up: float | None
    darkening_pct: float | None
    rz_dark: float | None
    b0_prep_alert: bool
    up_swir_med: float | None
    dn_swir_med: float | None
    delta_swir: float | None
    up_ndti: float | None
    dn_ndti: float | None
    ndti_shift: float | None
    plume_width_fraction: float | None
    plume_width_mean: float | None
    plume_width_p75: float | None
    contiguous_width_fraction: float | None
    west_half_dark_fraction: float | None
    east_half_dark_fraction: float | None
    east_bank_width_fraction: float | None
    median_transect_water_px: float | None
    month: int
    day_of_year: int
    month_sin: float
    month_cos: float
    platform: str
    orbit: str | None
    is_orbit_r135: int
    cloud_pct: float | None
    rain_sum_7d: float | None
    rain_sum_17d: float | None
    rain_sum_30d: float | None
    rain_peak_17d_in_prior_14d: float | None
    b1_rain_alert: bool

    def to_feature_dict(self) -> dict[str, Any]:
        return {
            "acquired_date": self.acquired_date,
            "valid": self.valid,
            "reject_reason": self.reject_reason,
            "up_px": self.up_px,
            "dn_px": self.dn_px,
            "aoi_scl_invalid_frac": self.aoi_scl_invalid_frac,
            "dn_reach_shadow_frac": self.dn_reach_shadow_frac,
            "up_br": self.up_br,
            "dn_br": self.dn_br,
            "dn_over_up": self.dn_over_up,
            "darkening_pct": self.darkening_pct,
            "rz_dark": self.rz_dark,
            "b0_prep_alert": self.b0_prep_alert,
            "up_swir_med": self.up_swir_med,
            "dn_swir_med": self.dn_swir_med,
            "delta_swir": self.delta_swir,
            "up_ndti": self.up_ndti,
            "dn_ndti": self.dn_ndti,
            "ndti_shift": self.ndti_shift,
            "plume_width_fraction": self.plume_width_fraction,
            "plume_width_mean": self.plume_width_mean,
            "plume_width_p75": self.plume_width_p75,
            "contiguous_width_fraction": self.contiguous_width_fraction,
            "west_half_dark_fraction": self.west_half_dark_fraction,
            "east_half_dark_fraction": self.east_half_dark_fraction,
            "east_bank_width_fraction": self.east_bank_width_fraction,
            "median_transect_water_px": self.median_transect_water_px,
            "month": self.month,
            "day_of_year": self.day_of_year,
            "month_sin": self.month_sin,
            "month_cos": self.month_cos,
            "platform": self.platform,
            "orbit": self.orbit,
            "is_orbit_r135": self.is_orbit_r135,
            "cloud_pct": self.cloud_pct,
            "rain_sum_7d": self.rain_sum_7d,
            "rain_sum_17d": self.rain_sum_17d,
            "rain_sum_30d": self.rain_sum_30d,
            "rain_peak_17d_in_prior_14d": self.rain_peak_17d_in_prior_14d,
            "b1_rain_alert": self.b1_rain_alert,
        }


def compute_ndti_shift(
    green: np.ndarray,
    red: np.ndarray,
    up_water_mask: np.ndarray,
    dn_water_mask: np.ndarray,
    *,
    min_water_px: int = BASELINE_MIN_WATER_PX,
) -> tuple[float | None, float | None, float | None]:
    """Compute Normalized Difference Turbidity Index (NDTI) upstream, downstream, and shift.

    NDTI = (red - green) / (red + green + 1e-6) (Lacaux et al., 2007).
    """
    g = np.asarray(green, dtype=np.float32)
    r = np.asarray(red, dtype=np.float32)
    up_m = np.asarray(up_water_mask, dtype=bool)
    dn_m = np.asarray(dn_water_mask, dtype=bool)
    if int(up_m.sum()) < min_water_px or int(dn_m.sum()) < min_water_px:
        return None, None, None

    ndti = (r - g) / (r + g + np.float32(1e-6))
    up_ndti = float(np.median(ndti[up_m]))
    dn_ndti = float(np.median(ndti[dn_m]))
    return round(up_ndti, 4), round(dn_ndti, 4), round(dn_ndti - up_ndti, 4)


def compute_causal_rain_features(
    rain_df: pd.DataFrame,
    *,
    rolling_days: int = RAIN_ROLLING_WINDOW_DAYS,
    lookback_days: int = RAIN_TRIGGER_LOOKBACK_DAYS,
    threshold_mm: float = RAIN_TRIGGER_THRESHOLD_MM,
) -> dict[date, dict[str, Any]]:
    """Compute strictly causal daily Hamrin rain features (using ONLY dates <= d)."""
    if rain_df.empty:
        return {}

    df = rain_df.copy()
    df["date"] = pd.to_datetime(df["date"]).dt.date
    df = df.sort_values("date").drop_duplicates(subset=["date"], keep="last")

    min_d: date = df["date"].iloc[0]
    max_d: date = df["date"].iloc[-1]
    all_days = [min_d + timedelta(days=i) for i in range((max_d - min_d).days + 1)]
    full = pd.DataFrame({"date": all_days}).merge(df[["date", "mm"]], on="date", how="left")
    mm_filled = full["mm"].fillna(0.0).astype(float)

    full["rain_sum_7d"] = mm_filled.rolling(7, min_periods=1).sum().round(3)
    full["rain_sum_17d"] = mm_filled.rolling(rolling_days, min_periods=1).sum().round(3)
    full["rain_sum_30d"] = mm_filled.rolling(30, min_periods=1).sum().round(3)
    full["rain_peak_17d_in_prior_14d"] = (
        full["rain_sum_17d"].rolling(lookback_days, min_periods=1).max().round(3)
    )
    full["b1_rain_alert"] = full["rain_peak_17d_in_prior_14d"] >= threshold_mm

    out: dict[date, dict[str, Any]] = {}
    for row in full.itertuples(index=False):
        out[row.date] = {
            "rain_sum_7d": float(row.rain_sum_7d),
            "rain_sum_17d": float(row.rain_sum_17d),
            "rain_sum_30d": float(row.rain_sum_30d),
            "rain_peak_17d_in_prior_14d": float(row.rain_peak_17d_in_prior_14d),
            "b1_rain_alert": bool(row.b1_rain_alert),
        }
    return out


def _empty_feature_vector(
    *,
    scene_id: str,
    acquired_date: date,
    platform: str,
    orbit: str | None,
    cloud_pct: float | None,
    reject_reason: str,
    rain_info: Mapping[str, Any] | None,
    up_px: int = 0,
    dn_px: int = 0,
    aoi_scl_invalid_frac: float | None = None,
    dn_reach_shadow_frac: float | None = None,
    up_br: float | None = None,
    dn_br: float | None = None,
    up_swir_med: float | None = None,
    dn_swir_med: float | None = None,
    delta_swir: float | None = None,
) -> SceneFeatureVector:
    month = acquired_date.month
    doy = acquired_date.timetuple().tm_yday
    angle = 2.0 * math.pi * month / 12.0
    rinfo = rain_info or {}
    return SceneFeatureVector(
        scene_id=scene_id,
        acquired_date=acquired_date.isoformat(),
        valid=False,
        reject_reason=reject_reason,
        up_px=up_px,
        dn_px=dn_px,
        aoi_scl_invalid_frac=aoi_scl_invalid_frac,
        dn_reach_shadow_frac=dn_reach_shadow_frac,
        up_br=up_br,
        dn_br=dn_br,
        dn_over_up=None,
        darkening_pct=None,
        rz_dark=None,
        b0_prep_alert=False,
        up_swir_med=up_swir_med,
        dn_swir_med=dn_swir_med,
        delta_swir=delta_swir,
        up_ndti=None,
        dn_ndti=None,
        ndti_shift=None,
        plume_width_fraction=None,
        plume_width_mean=None,
        plume_width_p75=None,
        contiguous_width_fraction=None,
        west_half_dark_fraction=None,
        east_half_dark_fraction=None,
        east_bank_width_fraction=None,
        median_transect_water_px=None,
        month=month,
        day_of_year=doy,
        month_sin=round(math.sin(angle), 4),
        month_cos=round(math.cos(angle), 4),
        platform=platform,
        orbit=orbit,
        is_orbit_r135=1 if orbit == "R135" else 0,
        cloud_pct=None if cloud_pct is None else round(float(cloud_pct), 3),
        rain_sum_7d=rinfo.get("rain_sum_7d"),
        rain_sum_17d=rinfo.get("rain_sum_17d"),
        rain_sum_30d=rinfo.get("rain_sum_30d"),
        rain_peak_17d_in_prior_14d=rinfo.get("rain_peak_17d_in_prior_14d"),
        b1_rain_alert=bool(rinfo.get("b1_rain_alert", False)),
    )


def extract_scene_features_from_arrays(
    *,
    scene_id: str,
    acquired_date: date,
    platform: str,
    orbit: str | None,
    cloud_pct: float | None,
    green: np.ndarray,
    red: np.ndarray,
    nir: np.ndarray,
    swir16: np.ndarray,
    scl: np.ndarray,
    up_polygon_mask: np.ndarray,
    dn_polygon_mask: np.ndarray,
    rain_info: Mapping[str, Any] | None = None,
    transects: list[tuple[tuple[int, int], tuple[int, int]]] | None = None,
) -> SceneFeatureVector:
    """Compute canonical F3 features for a single scene from raster arrays and causal rain."""
    masks = extract_screened_water_masks(green, nir, scl, up_polygon_mask, dn_polygon_mask)
    up_px = int(masks.up_water.sum())
    dn_px = int(masks.dn_water.sum())

    if (
        masks.up_scl_invalid_frac > SCREENING_MAX_CORRIDOR_INVALID_FRAC
        or masks.dn_scl_invalid_frac > SCREENING_MAX_CORRIDOR_INVALID_FRAC
    ):
        return _empty_feature_vector(
            scene_id=scene_id,
            acquired_date=acquired_date,
            platform=platform,
            orbit=orbit,
            cloud_pct=cloud_pct,
            reject_reason="SKIP_CLOUD_SCL",
            rain_info=rain_info,
            up_px=up_px,
            dn_px=dn_px,
            aoi_scl_invalid_frac=masks.aoi_scl_invalid_frac,
            dn_reach_shadow_frac=masks.dn_reach_shadow_frac,
        )

    if (
        masks.up_reach_shadow_frac > SCREENING_MAX_REACH_SHADOW_FRAC
        or masks.dn_reach_shadow_frac > SCREENING_MAX_REACH_SHADOW_FRAC
    ):
        return _empty_feature_vector(
            scene_id=scene_id,
            acquired_date=acquired_date,
            platform=platform,
            orbit=orbit,
            cloud_pct=cloud_pct,
            reject_reason="SKIP_CLOUD_SHADOW_SCL",
            rain_info=rain_info,
            up_px=up_px,
            dn_px=dn_px,
            aoi_scl_invalid_frac=masks.aoi_scl_invalid_frac,
            dn_reach_shadow_frac=masks.dn_reach_shadow_frac,
        )

    glint_res = compute_deglinted_contrast(
        green=green,
        red=red,
        nir=nir,
        swir16=swir16,
        up_water_mask=masks.up_water,
        dn_water_mask=masks.dn_water,
        method=GLINT_DEFAULT_METHOD,
        glint_max_brightness=BASELINE_GLINT_MAX_BRIGHTNESS,
        max_delta_swir=GLINT_MAX_DELTA_SWIR,
    )
    if not glint_res.valid:
        return _empty_feature_vector(
            scene_id=scene_id,
            acquired_date=acquired_date,
            platform=platform,
            orbit=orbit,
            cloud_pct=cloud_pct,
            reject_reason=glint_res.reject_reason or "SKIP_GLINT",
            rain_info=rain_info,
            up_px=up_px,
            dn_px=dn_px,
            aoi_scl_invalid_frac=masks.aoi_scl_invalid_frac,
            dn_reach_shadow_frac=masks.dn_reach_shadow_frac,
            up_br=glint_res.up_br,
            dn_br=glint_res.dn_br,
            up_swir_med=glint_res.up_swir_med,
            dn_swir_med=glint_res.dn_swir_med,
            delta_swir=glint_res.delta_swir,
        )

    all_water = masks.up_water | masks.dn_water
    g_dg, _, _ = apply_hedley_deglint(green, swir16, all_water)
    r_dg, _, _ = apply_hedley_deglint(red, swir16, all_water)

    up_ndti, dn_ndti, ndti_shift = compute_ndti_shift(g_dg, r_dg, masks.up_water, masks.dn_water)
    pw_res = compute_plume_width(
        green=g_dg,
        red=r_dg,
        up_water_mask=masks.up_water,
        dn_water_mask=masks.dn_water,
        transects=transects if transects is not None else build_downstream_transects(
            n_transects=PLUME_N_TRANSECTS
        ),
        dark_ratio_threshold=PLUME_DARK_RATIO_THRESHOLD,
    )
    if not pw_res.valid:
        return _empty_feature_vector(
            scene_id=scene_id,
            acquired_date=acquired_date,
            platform=platform,
            orbit=orbit,
            cloud_pct=cloud_pct,
            reject_reason=pw_res.reject_reason or "SKIP_INSUFFICIENT_TRANSECTS",
            rain_info=rain_info,
            up_px=up_px,
            dn_px=dn_px,
            aoi_scl_invalid_frac=masks.aoi_scl_invalid_frac,
            dn_reach_shadow_frac=masks.dn_reach_shadow_frac,
            up_br=glint_res.up_br,
            dn_br=glint_res.dn_br,
            up_swir_med=glint_res.up_swir_med,
            dn_swir_med=glint_res.dn_swir_med,
            delta_swir=glint_res.delta_swir,
        )

    month = acquired_date.month
    doy = acquired_date.timetuple().tm_yday
    angle = 2.0 * math.pi * month / 12.0
    rinfo = rain_info or {}

    return SceneFeatureVector(
        scene_id=scene_id,
        acquired_date=acquired_date.isoformat(),
        valid=True,
        reject_reason=None,
        up_px=up_px,
        dn_px=dn_px,
        aoi_scl_invalid_frac=masks.aoi_scl_invalid_frac,
        dn_reach_shadow_frac=masks.dn_reach_shadow_frac,
        up_br=glint_res.up_br,
        dn_br=glint_res.dn_br,
        dn_over_up=glint_res.dn_over_up,
        darkening_pct=glint_res.darkening_pct,
        rz_dark=glint_res.rz_dark,
        b0_prep_alert=glint_res.b0_rule_alert,
        up_swir_med=glint_res.up_swir_med,
        dn_swir_med=glint_res.dn_swir_med,
        delta_swir=glint_res.delta_swir,
        up_ndti=up_ndti,
        dn_ndti=dn_ndti,
        ndti_shift=ndti_shift,
        plume_width_fraction=pw_res.plume_width_fraction,
        plume_width_mean=pw_res.plume_width_mean,
        plume_width_p75=pw_res.plume_width_p75,
        contiguous_width_fraction=pw_res.contiguous_width_fraction,
        west_half_dark_fraction=pw_res.west_half_dark_fraction,
        east_half_dark_fraction=pw_res.east_half_dark_fraction,
        east_bank_width_fraction=pw_res.east_bank_width_fraction,
        median_transect_water_px=pw_res.median_transect_water_px,
        month=month,
        day_of_year=doy,
        month_sin=round(math.sin(angle), 4),
        month_cos=round(math.cos(angle), 4),
        platform=platform,
        orbit=orbit,
        is_orbit_r135=1 if orbit == "R135" else 0,
        cloud_pct=None if cloud_pct is None else round(float(cloud_pct), 3),
        rain_sum_7d=rinfo.get("rain_sum_7d"),
        rain_sum_17d=rinfo.get("rain_sum_17d"),
        rain_sum_30d=rinfo.get("rain_sum_30d"),
        rain_peak_17d_in_prior_14d=rinfo.get("rain_peak_17d_in_prior_14d"),
        b1_rain_alert=bool(rinfo.get("b1_rain_alert", False)),
    )


def extract_features_for_scene(
    scene: Scene,
    *,
    rain_by_date: Mapping[date, Mapping[str, Any]],
    up_poly: np.ndarray | None = None,
    dn_poly: np.ndarray | None = None,
    transects: list[tuple[tuple[int, int], tuple[int, int]]] | None = None,
) -> tuple[SceneFeatureVector, np.ndarray | None, np.ndarray | None]:
    """Reproduce F3 features directly from a `Scene` record and its cached band GeoTIFFs."""
    sc_date = scene.acquired_at.date()
    rain_info = rain_by_date.get(sc_date)
    cp = Path(scene.cache_path) if scene.cache_path else None
    if cp is None or not all((cp / f"{b}.tif").is_file() for b in F3_REQUIRED_BANDS):
        return (
            _empty_feature_vector(
                scene_id=scene.id,
                acquired_date=sc_date,
                platform=scene.platform,
                orbit=scene.orbit,
                cloud_pct=scene.cloud,
                reject_reason="ERR",
                rain_info=rain_info,
            ),
            up_poly,
            dn_poly,
        )

    with (
        rasterio.open(cp / "green.tif") as sg,
        rasterio.open(cp / "red.tif") as sr,
        rasterio.open(cp / "nir.tif") as sn,
        rasterio.open(cp / "swir16.tif") as sw,
        rasterio.open(cp / "scl.tif") as ss,
    ):
        if up_poly is None or dn_poly is None:
            up_poly, dn_poly = build_confluence_water_polygons(
                crs=sg.crs, transform=sg.transform, out_shape=(sg.height, sg.width)
            )
        green = sg.read(1).astype(np.float32)
        red = sr.read(1).astype(np.float32)
        nir = sn.read(1).astype(np.float32)
        swir16 = sw.read(1).astype(np.float32)
        scl = ss.read(1).astype(np.int16)

    vec = extract_scene_features_from_arrays(
        scene_id=scene.id,
        acquired_date=sc_date,
        platform=scene.platform,
        orbit=scene.orbit,
        cloud_pct=scene.cloud,
        green=green,
        red=red,
        nir=nir,
        swir16=swir16,
        scl=scl,
        up_polygon_mask=up_poly,
        dn_polygon_mask=dn_poly,
        rain_info=rain_info,
        transects=transects,
    )
    return vec, up_poly, dn_poly


def extract_features_for_scene_id(session: Session, scene_id: str) -> SceneFeatureVector:
    """Reproduce F3 features directly from a scene ID using DB records and cached bands."""
    scene = session.get(Scene, scene_id)
    if scene is None:
        raise KeyError(f"Scene not found: {scene_id!r}")
    sc_date = scene.acquired_at.date()
    # Strictly causal DB read: load only rainfall up to and including sc_date
    rain_rows = session.scalars(
        select(RainDay).where(RainDay.date <= sc_date).order_by(RainDay.date)
    ).all()
    rain_df = pd.DataFrame([{"date": r.date, "mm": r.mm} for r in rain_rows])
    rain_by_date = compute_causal_rain_features(rain_df)
    vec, _, _ = extract_features_for_scene(scene, rain_by_date=rain_by_date)
    return vec


def persist_f3_features(
    session: Session,
    vectors: Mapping[str, SceneFeatureVector],
    *,
    feature_version: str = FEATURE_VERSION_F3,
) -> int:
    """Persist F3 feature vectors idempotently without modifying earlier feature versions."""
    updated = 0
    for scene_id, vec in vectors.items():
        if session.get(Scene, scene_id) is None:
            continue
        existing = session.get(Feature, (scene_id, feature_version))
        if existing is None:
            session.add(
                Feature(
                    scene_id=scene_id,
                    version=feature_version,
                    values=vec.to_feature_dict(),
                    computed_at=utc_now(),
                )
            )
        else:
            existing.values = vec.to_feature_dict()
            existing.computed_at = utc_now()
        updated += 1
    session.commit()
    return updated


def build_and_persist_all_f3_features(
    session: Session,
    *,
    feature_version: str = FEATURE_VERSION_F3,
) -> dict[str, SceneFeatureVector]:
    """Compute and persist canonical F3 features for all scenes in the DB."""
    scenes = session.scalars(select(Scene).order_by(Scene.acquired_at)).all()
    rain_rows = session.scalars(select(RainDay).order_by(RainDay.date)).all()
    rain_df = pd.DataFrame([{"date": r.date, "mm": r.mm} for r in rain_rows])
    rain_by_date = compute_causal_rain_features(rain_df)
    transects = build_downstream_transects(n_transects=PLUME_N_TRANSECTS)

    results: dict[str, SceneFeatureVector] = {}
    up_poly: np.ndarray | None = None
    dn_poly: np.ndarray | None = None
    for scene in scenes:
        vec, up_poly, dn_poly = extract_features_for_scene(
            scene,
            rain_by_date=rain_by_date,
            up_poly=up_poly,
            dn_poly=dn_poly,
            transects=transects,
        )
        results[scene.id] = vec

    persist_f3_features(session, results, feature_version=feature_version)
    return results
