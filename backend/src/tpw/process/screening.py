"""Static Tigris river-channel water polygons and Sentinel-2 SCL screening (T2.2, PRD P6 F2)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.features import rasterize
from sqlalchemy.orm import Session

from tpw.config import (
    BASELINE_DN_SLICE,
    BASELINE_GLINT_MAX_BRIGHTNESS,
    BASELINE_MAD_RATIO,
    BASELINE_MEDIAN_RATIO,
    BASELINE_MIN_WATER_PX,
    BASELINE_NDWI_THRESHOLD,
    BASELINE_RZ_ALERT_THRESHOLD,
    BASELINE_UP_SLICE,
    CONFLUENCE_OUT_SHAPE,
    DOWNSTREAM_WATER_POLYGON_WGS84,
    SCREENING_MAX_CORRIDOR_INVALID_FRAC,
    SCREENING_MAX_REACH_SHADOW_FRAC,
    SCREENING_SCL_CLOUD_SHADOW_CLASS,
    SCREENING_SCL_INVALID_CLASSES,
    SCREENING_SCL_WATER_CLASS,
    UPSTREAM_WATER_POLYGON_WGS84,
)
from tpw.db.models import Feature, Scene, utc_now

SCREENING_FEATURE_VERSION = "screen_t22"
SCREENING_BANDS: tuple[str, ...] = ("green", "red", "nir", "scl")


@dataclass(frozen=True, slots=True)
class ScreenedWaterMasks:
    """Pixel-level water and SCL-validity masks inside the UP and DN river corridors."""

    up_water: np.ndarray
    dn_water: np.ndarray
    scl_valid: np.ndarray
    up_scl_invalid_frac: float
    dn_scl_invalid_frac: float
    up_reach_shadow_frac: float
    dn_reach_shadow_frac: float
    aoi_scl_invalid_frac: float


@dataclass(frozen=True, slots=True)
class ScreeningResult:
    """Quality-screening output for one Sentinel-2 scene using water polygons + SCL."""

    valid: bool
    status: str
    reject_reason: str | None
    up_px: int
    dn_px: int
    up_poly_px: int
    dn_poly_px: int
    up_scl_invalid_frac: float
    dn_scl_invalid_frac: float
    up_reach_shadow_frac: float
    dn_reach_shadow_frac: float
    aoi_scl_invalid_frac: float
    up_br: float | None = None
    dn_br: float | None = None
    dn_over_up: float | None = None
    darkening_pct: float | None = None
    rz_dark: float | None = None
    b0_rule_alert: bool = False
    err: str | None = None

    def to_feature_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "status": self.status,
            "reject_reason": self.reject_reason,
            "up_px": self.up_px,
            "dn_px": self.dn_px,
            "up_poly_px": self.up_poly_px,
            "dn_poly_px": self.dn_poly_px,
            "up_scl_invalid_frac": self.up_scl_invalid_frac,
            "dn_scl_invalid_frac": self.dn_scl_invalid_frac,
            "up_reach_shadow_frac": self.up_reach_shadow_frac,
            "dn_reach_shadow_frac": self.dn_reach_shadow_frac,
            "aoi_scl_invalid_frac": self.aoi_scl_invalid_frac,
            "up_br": self.up_br,
            "dn_br": self.dn_br,
            "dn_over_up": self.dn_over_up,
            "darkening_pct": self.darkening_pct,
            "rz_dark": self.rz_dark,
            "b0_rule_alert": self.b0_rule_alert,
            "err": self.err,
        }


def rasterize_water_polygon(
    polygon_wgs84: Sequence[tuple[float, float]],
    *,
    crs: Any,
    transform: rasterio.Affine,
    out_shape: tuple[int, int] = CONFLUENCE_OUT_SHAPE,
) -> np.ndarray:
    """Transform a WGS84 (lon, lat) polygon ring into crs and rasterize to a bool mask."""
    transformer = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
    ring_proj = [transformer.transform(lon, lat) for lon, lat in polygon_wgs84]
    geom = {"type": "Polygon", "coordinates": [ring_proj]}
    mask = rasterize(
        [(geom, 1)],
        out_shape=out_shape,
        transform=transform,
        fill=0,
        dtype=np.uint8,
    )
    return mask.astype(bool)


def build_confluence_water_polygons(
    *,
    crs: Any,
    transform: rasterio.Affine,
    out_shape: tuple[int, int] = CONFLUENCE_OUT_SHAPE,
) -> tuple[np.ndarray, np.ndarray]:
    """Rasterize the static upstream and downstream Tigris channel polygons."""
    up_mask = rasterize_water_polygon(
        UPSTREAM_WATER_POLYGON_WGS84, crs=crs, transform=transform, out_shape=out_shape
    )
    dn_mask = rasterize_water_polygon(
        DOWNSTREAM_WATER_POLYGON_WGS84, crs=crs, transform=transform, out_shape=out_shape
    )
    return up_mask, dn_mask


def extract_screened_water_masks(
    green: np.ndarray,
    nir: np.ndarray,
    scl: np.ndarray,
    up_polygon_mask: np.ndarray,
    dn_polygon_mask: np.ndarray,
    *,
    ndwi_threshold: float = BASELINE_NDWI_THRESHOLD,
    invalid_scl_classes: frozenset[int] = SCREENING_SCL_INVALID_CLASSES,
    use_scl_water_fallback: bool = True,
    up_reach_slice: tuple[int, int, int, int] = BASELINE_UP_SLICE,
    dn_reach_slice: tuple[int, int, int, int] = BASELINE_DN_SLICE,
) -> ScreenedWaterMasks:
    """Compute static river polygon + SCL-screened water masks.

    When use_scl_water_fallback is True, pixels inside the static river polygon are counted
    as water if (NDWI > ndwi_threshold) OR (SCL == 6 water), provided SCL is valid. This
    recovers hazy or hyper-turbid flood water where NIR > Green pushes NDWI negative.
    """
    g = np.asarray(green, dtype=np.float32)
    n = np.asarray(nir, dtype=np.float32)
    s = np.asarray(scl, dtype=np.int16)
    up_poly = np.asarray(up_polygon_mask, dtype=bool)
    dn_poly = np.asarray(dn_polygon_mask, dtype=bool)

    if not (g.shape == n.shape == s.shape == up_poly.shape == dn_poly.shape):
        raise ValueError(
            "Input arrays must share the same shape, got "
            f"green={g.shape}, nir={n.shape}, scl={s.shape}, "
            f"up_poly={up_poly.shape}, dn_poly={dn_poly.shape}"
        )

    scl_invalid = np.isin(s, list(invalid_scl_classes))
    scl_valid = ~scl_invalid

    ndwi = (g - n) / (g + n + np.float32(1e-6))
    water_spectral = ndwi > ndwi_threshold
    if use_scl_water_fallback:
        water_spectral = water_spectral | (s == SCREENING_SCL_WATER_CLASS)
    is_water = water_spectral & scl_valid

    up_water = up_poly & is_water
    dn_water = dn_poly & is_water

    up_poly_px = int(up_poly.sum())
    dn_poly_px = int(dn_poly.sum())
    up_inv_frac = float((up_poly & scl_invalid).sum() / up_poly_px) if up_poly_px > 0 else 1.0
    dn_inv_frac = float((dn_poly & scl_invalid).sum() / dn_poly_px) if dn_poly_px > 0 else 1.0

    ur0, ur1, uc0, uc1 = up_reach_slice
    dr0, dr1, dc0, dc1 = dn_reach_slice
    up_shadow_slice = s[ur0:ur1, uc0:uc1]
    dn_shadow_slice = s[dr0:dr1, dc0:dc1]
    up_reach_shadow = (
        float((up_shadow_slice == SCREENING_SCL_CLOUD_SHADOW_CLASS).mean())
        if up_shadow_slice.size > 0
        else 0.0
    )
    dn_reach_shadow = (
        float((dn_shadow_slice == SCREENING_SCL_CLOUD_SHADOW_CLASS).mean())
        if dn_shadow_slice.size > 0
        else 0.0
    )
    aoi_inv_frac = float(scl_invalid.mean())

    return ScreenedWaterMasks(
        up_water=up_water,
        dn_water=dn_water,
        scl_valid=scl_valid,
        up_scl_invalid_frac=round(up_inv_frac, 4),
        dn_scl_invalid_frac=round(dn_inv_frac, 4),
        up_reach_shadow_frac=round(up_reach_shadow, 4),
        dn_reach_shadow_frac=round(dn_reach_shadow, 4),
        aoi_scl_invalid_frac=round(aoi_inv_frac, 4),
    )


def screen_scene(
    green: np.ndarray,
    red: np.ndarray,
    nir: np.ndarray,
    scl: np.ndarray,
    up_polygon_mask: np.ndarray,
    dn_polygon_mask: np.ndarray,
    *,
    ndwi_threshold: float = BASELINE_NDWI_THRESHOLD,
    min_water_px: int = BASELINE_MIN_WATER_PX,
    glint_max_brightness: float = BASELINE_GLINT_MAX_BRIGHTNESS,
    invalid_scl_classes: frozenset[int] = SCREENING_SCL_INVALID_CLASSES,
    max_corridor_invalid_frac: float = SCREENING_MAX_CORRIDOR_INVALID_FRAC,
    max_reach_shadow_frac: float = SCREENING_MAX_REACH_SHADOW_FRAC,
    use_scl_water_fallback: bool = True,
) -> ScreeningResult:
    """Screen a single scene using static river polygons, SCL cloud/shadow mask, and glint cap."""
    g = np.asarray(green, dtype=np.float32)
    r = np.asarray(red, dtype=np.float32)
    if g.shape != r.shape:
        raise ValueError(f"green and red shapes differ: {g.shape} vs {r.shape}")

    masks = extract_screened_water_masks(
        g,
        nir,
        scl,
        up_polygon_mask,
        dn_polygon_mask,
        ndwi_threshold=ndwi_threshold,
        invalid_scl_classes=invalid_scl_classes,
        use_scl_water_fallback=use_scl_water_fallback,
    )

    up_poly_px = int(np.asarray(up_polygon_mask, dtype=bool).sum())
    dn_poly_px = int(np.asarray(dn_polygon_mask, dtype=bool).sum())
    up_px = int(masks.up_water.sum())
    dn_px = int(masks.dn_water.sum())

    if (
        masks.up_scl_invalid_frac > max_corridor_invalid_frac
        or masks.dn_scl_invalid_frac > max_corridor_invalid_frac
    ):
        return ScreeningResult(
            valid=False,
            status="SKIP_CLOUD_SCL",
            reject_reason="SKIP_CLOUD_SCL",
            up_px=up_px,
            dn_px=dn_px,
            up_poly_px=up_poly_px,
            dn_poly_px=dn_poly_px,
            up_scl_invalid_frac=masks.up_scl_invalid_frac,
            dn_scl_invalid_frac=masks.dn_scl_invalid_frac,
            up_reach_shadow_frac=masks.up_reach_shadow_frac,
            dn_reach_shadow_frac=masks.dn_reach_shadow_frac,
            aoi_scl_invalid_frac=masks.aoi_scl_invalid_frac,
        )

    if (
        masks.up_reach_shadow_frac > max_reach_shadow_frac
        or masks.dn_reach_shadow_frac > max_reach_shadow_frac
    ):
        return ScreeningResult(
            valid=False,
            status="SKIP_CLOUD_SHADOW_SCL",
            reject_reason="SKIP_CLOUD_SHADOW_SCL",
            up_px=up_px,
            dn_px=dn_px,
            up_poly_px=up_poly_px,
            dn_poly_px=dn_poly_px,
            up_scl_invalid_frac=masks.up_scl_invalid_frac,
            dn_scl_invalid_frac=masks.dn_scl_invalid_frac,
            up_reach_shadow_frac=masks.up_reach_shadow_frac,
            dn_reach_shadow_frac=masks.dn_reach_shadow_frac,
            aoi_scl_invalid_frac=masks.aoi_scl_invalid_frac,
        )

    if up_px < min_water_px or dn_px < min_water_px:
        return ScreeningResult(
            valid=False,
            status="SKIP_LOW_WATER",
            reject_reason="SKIP_LOW_WATER",
            up_px=up_px,
            dn_px=dn_px,
            up_poly_px=up_poly_px,
            dn_poly_px=dn_poly_px,
            up_scl_invalid_frac=masks.up_scl_invalid_frac,
            dn_scl_invalid_frac=masks.dn_scl_invalid_frac,
            up_reach_shadow_frac=masks.up_reach_shadow_frac,
            dn_reach_shadow_frac=masks.dn_reach_shadow_frac,
            aoi_scl_invalid_frac=masks.aoi_scl_invalid_frac,
        )

    up_br = (float(np.median(g[masks.up_water])) + float(np.median(r[masks.up_water]))) / 2.0
    dn_br = (float(np.median(g[masks.dn_water])) + float(np.median(r[masks.dn_water]))) / 2.0
    ratio = dn_br / (up_br + 1e-6)
    rz = (BASELINE_MEDIAN_RATIO - ratio) / BASELINE_MAD_RATIO

    if up_br > glint_max_brightness or dn_br > glint_max_brightness:
        return ScreeningResult(
            valid=False,
            status="SKIP_GLINT",
            reject_reason="SKIP_GLINT",
            up_px=up_px,
            dn_px=dn_px,
            up_poly_px=up_poly_px,
            dn_poly_px=dn_poly_px,
            up_scl_invalid_frac=masks.up_scl_invalid_frac,
            dn_scl_invalid_frac=masks.dn_scl_invalid_frac,
            up_reach_shadow_frac=masks.up_reach_shadow_frac,
            dn_reach_shadow_frac=masks.dn_reach_shadow_frac,
            aoi_scl_invalid_frac=masks.aoi_scl_invalid_frac,
            up_br=round(up_br, 1),
            dn_br=round(dn_br, 1),
            dn_over_up=round(ratio, 3),
            darkening_pct=round((1.0 - ratio) * 100.0, 1),
            rz_dark=round(rz, 3),
            b0_rule_alert=False,
        )

    return ScreeningResult(
        valid=True,
        status="VALID",
        reject_reason=None,
        up_px=up_px,
        dn_px=dn_px,
        up_poly_px=up_poly_px,
        dn_poly_px=dn_poly_px,
        up_scl_invalid_frac=masks.up_scl_invalid_frac,
        dn_scl_invalid_frac=masks.dn_scl_invalid_frac,
        up_reach_shadow_frac=masks.up_reach_shadow_frac,
        dn_reach_shadow_frac=masks.dn_reach_shadow_frac,
        aoi_scl_invalid_frac=masks.aoi_scl_invalid_frac,
        up_br=round(up_br, 1),
        dn_br=round(dn_br, 1),
        dn_over_up=round(ratio, 3),
        darkening_pct=round((1.0 - ratio) * 100.0, 1),
        rz_dark=round(rz, 3),
        b0_rule_alert=bool(rz >= BASELINE_RZ_ALERT_THRESHOLD),
    )


def process_cached_scene_screening(
    scene_dir: Path,
    *,
    up_polygon_mask: np.ndarray | None = None,
    dn_polygon_mask: np.ndarray | None = None,
    invalid_scl_classes: frozenset[int] = SCREENING_SCL_INVALID_CLASSES,
    max_corridor_invalid_frac: float = SCREENING_MAX_CORRIDOR_INVALID_FRAC,
    max_reach_shadow_frac: float = SCREENING_MAX_REACH_SHADOW_FRAC,
    use_scl_water_fallback: bool = True,
) -> ScreeningResult:
    """Load cached green/red/nir/scl GeoTIFFs from scene_dir and run T2.2 screening."""
    arrays: dict[str, np.ndarray] = {}
    crs = None
    transform = None
    shape: tuple[int, int] | None = None

    for band in SCREENING_BANDS:
        band_path = scene_dir / f"{band}.tif"
        with rasterio.open(band_path) as src:
            if crs is None:
                crs = src.crs
                transform = src.transform
                shape = (src.height, src.width)
            dtype = np.int16 if band == "scl" else np.float32
            arrays[band] = src.read(1).astype(dtype)

    if up_polygon_mask is None or dn_polygon_mask is None:
        assert crs is not None and transform is not None and shape is not None
        up_polygon_mask, dn_polygon_mask = build_confluence_water_polygons(
            crs=crs, transform=transform, out_shape=shape
        )

    return screen_scene(
        arrays["green"],
        arrays["red"],
        arrays["nir"],
        arrays["scl"],
        up_polygon_mask,
        dn_polygon_mask,
        invalid_scl_classes=invalid_scl_classes,
        max_corridor_invalid_frac=max_corridor_invalid_frac,
        max_reach_shadow_frac=max_reach_shadow_frac,
        use_scl_water_fallback=use_scl_water_fallback,
    )


def persist_screening_results(
    session: Session,
    results: Mapping[str, ScreeningResult],
    *,
    feature_version: str = SCREENING_FEATURE_VERSION,
) -> int:
    """Persist T2.2 screening outputs idempotently under Feature(version='screen_t22').

    Does not overwrite frozen B0 features or Scene.valid so B0 evaluation stays reproducible.
    """
    updated = 0
    for scene_id, res in results.items():
        if session.get(Scene, scene_id) is None:
            continue
        existing = session.get(Feature, (scene_id, feature_version))
        if existing is None:
            session.add(
                Feature(
                    scene_id=scene_id,
                    version=feature_version,
                    values=res.to_feature_dict(),
                    computed_at=utc_now(),
                )
            )
        else:
            existing.values = res.to_feature_dict()
            existing.computed_at = utc_now()
        updated += 1
    session.commit()
    return updated
