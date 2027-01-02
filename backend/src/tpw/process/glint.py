"""Sunglint correction methods for Sentinel-2 river reflectance (T2.3).

Implements pure-NumPy, clean-room SWIR16/NIR deglinting based on Hedley et al. (2005),
Int. J. Remote Sens. 26(10):2107-2112, and direct SWIR16 subtraction.
No code is copied from external repositories.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

import numpy as np
from sqlalchemy.orm import Session

from tpw.config import (
    BASELINE_GLINT_MAX_BRIGHTNESS,
    BASELINE_MAD_RATIO,
    BASELINE_MEDIAN_RATIO,
    BASELINE_MIN_WATER_PX,
    BASELINE_RZ_ALERT_THRESHOLD,
    GLINT_FLOOR_PERCENTILE,
    GLINT_HEDLEY_MAX_SLOPE,
)
from tpw.db.models import Feature, Scene, utc_now

GLINT_FEATURE_VERSION = "glint_t23"
VALID_GLINT_METHODS: frozenset[str] = frozenset(
    {"none", "swir_direct", "swir_floor", "hedley_swir", "hedley_nir"}
)


@dataclass(frozen=True, slots=True)
class GlintCorrectionResult:
    """Brightness contrast metrics before/after sunglint correction on screened water masks."""

    method: str
    valid: bool
    reject_reason: str | None
    up_br: float | None
    dn_br: float | None
    dn_over_up: float | None
    darkening_pct: float | None
    rz_dark: float | None
    b0_rule_alert: bool
    up_swir_med: float | None
    dn_swir_med: float | None
    delta_swir: float | None
    slope_green: float
    slope_red: float

    def to_feature_dict(self) -> dict[str, Any]:
        return {
            "method": self.method,
            "valid": self.valid,
            "reject_reason": self.reject_reason,
            "up_br": self.up_br,
            "dn_br": self.dn_br,
            "dn_over_up": self.dn_over_up,
            "darkening_pct": self.darkening_pct,
            "rz_dark": self.rz_dark,
            "b0_rule_alert": self.b0_rule_alert,
            "up_swir_med": self.up_swir_med,
            "dn_swir_med": self.dn_swir_med,
            "delta_swir": self.delta_swir,
            "slope_green": self.slope_green,
            "slope_red": self.slope_red,
        }


def apply_swir_direct_deglint(
    vis_band: np.ndarray,
    swir_band: np.ndarray,
    water_mask: np.ndarray,
    *,
    subtract_floor: bool = True,
    floor_percentile: float = GLINT_FLOOR_PERCENTILE,
    gain: float = 1.0,
) -> np.ndarray:
    """Subtract SWIR16 specular reflectance (optionally above a water floor) from a visible band."""
    vis = np.asarray(vis_band, dtype=np.float32)
    swir = np.asarray(swir_band, dtype=np.float32)
    mask = np.asarray(water_mask, dtype=bool)
    if vis.shape != swir.shape or vis.shape != mask.shape:
        raise ValueError(f"Shape mismatch: vis={vis.shape}, swir={swir.shape}, mask={mask.shape}")

    if not np.any(mask):
        return vis.copy()

    floor = float(np.percentile(swir[mask], floor_percentile)) if subtract_floor else 0.0
    excess_swir = np.maximum(0.0, swir - np.float32(floor))
    return np.maximum(0.0, vis - np.float32(gain) * excess_swir).astype(np.float32)


def apply_hedley_deglint(
    vis_band: np.ndarray,
    ref_band: np.ndarray,
    water_mask: np.ndarray,
    *,
    floor_percentile: float = GLINT_FLOOR_PERCENTILE,
    max_slope: float = GLINT_HEDLEY_MAX_SLOPE,
    min_ref_var: float = 1e-3,
) -> tuple[np.ndarray, float, float]:
    """Apply Hedley et al. (2005) linear regression sunglint removal over water pixels.

    Returns (corrected_vis_array, clamped_slope, ref_floor).
    """
    vis = np.asarray(vis_band, dtype=np.float32)
    ref = np.asarray(ref_band, dtype=np.float32)
    mask = np.asarray(water_mask, dtype=bool)
    if vis.shape != ref.shape or vis.shape != mask.shape:
        raise ValueError(f"Shape mismatch: vis={vis.shape}, ref={ref.shape}, mask={mask.shape}")

    n_px = int(mask.sum())
    if n_px < 2:
        return vis.copy(), 0.0, 0.0

    x = ref[mask].astype(np.float64)
    y = vis[mask].astype(np.float64)
    ref_floor = float(np.percentile(x, floor_percentile))

    var_x = float(np.var(x))
    if var_x < min_ref_var:
        return vis.copy(), 0.0, round(ref_floor, 3)

    cov_xy = float(np.mean((x - np.mean(x)) * (y - np.mean(y))))
    raw_slope = cov_xy / var_x
    slope = float(np.clip(raw_slope, 0.0, max_slope))

    excess = np.maximum(0.0, ref - np.float32(ref_floor))
    corrected = np.maximum(0.0, vis - np.float32(slope) * excess).astype(np.float32)
    return corrected, round(slope, 4), round(ref_floor, 3)


def compute_deglinted_contrast(
    green: np.ndarray,
    red: np.ndarray,
    nir: np.ndarray,
    swir16: np.ndarray,
    up_water_mask: np.ndarray,
    dn_water_mask: np.ndarray,
    *,
    method: str = "hedley_swir",
    min_water_px: int = BASELINE_MIN_WATER_PX,
    glint_max_brightness: float | None = BASELINE_GLINT_MAX_BRIGHTNESS,
    max_swir_glint: float | None = None,
    max_delta_swir: float | None = None,
    min_corr_up_br: float = 50.0,
) -> GlintCorrectionResult:
    """Compute UP/DN brightness contrast and B0 darkness rule after a chosen deglinting method."""
    if method not in VALID_GLINT_METHODS:
        raise ValueError(f"Unsupported glint method: {method!r}")

    up_m = np.asarray(up_water_mask, dtype=bool)
    dn_m = np.asarray(dn_water_mask, dtype=bool)
    g = np.asarray(green, dtype=np.float32)
    r = np.asarray(red, dtype=np.float32)
    n = np.asarray(nir, dtype=np.float32)
    sw = np.asarray(swir16, dtype=np.float32)

    if int(up_m.sum()) < min_water_px or int(dn_m.sum()) < min_water_px:
        return GlintCorrectionResult(
            method=method,
            valid=False,
            reject_reason="SKIP_LOW_WATER",
            up_br=None,
            dn_br=None,
            dn_over_up=None,
            darkening_pct=None,
            rz_dark=None,
            b0_rule_alert=False,
            up_swir_med=None,
            dn_swir_med=None,
            delta_swir=None,
            slope_green=0.0,
            slope_red=0.0,
        )

    up_swir_med = float(np.median(sw[up_m]))
    dn_swir_med = float(np.median(sw[dn_m]))
    delta_swir = up_swir_med - dn_swir_med

    if max_swir_glint is not None and (
        up_swir_med > max_swir_glint or dn_swir_med > max_swir_glint
    ):
        return GlintCorrectionResult(
            method=method,
            valid=False,
            reject_reason="SKIP_GLINT_SWIR",
            up_br=None,
            dn_br=None,
            dn_over_up=None,
            darkening_pct=None,
            rz_dark=None,
            b0_rule_alert=False,
            up_swir_med=round(up_swir_med, 1),
            dn_swir_med=round(dn_swir_med, 1),
            delta_swir=round(delta_swir, 1),
            slope_green=0.0,
            slope_red=0.0,
        )

    if max_delta_swir is not None and abs(delta_swir) > max_delta_swir:
        return GlintCorrectionResult(
            method=method,
            valid=False,
            reject_reason="SKIP_GLINT_ASYMMETRIC",
            up_br=None,
            dn_br=None,
            dn_over_up=None,
            darkening_pct=None,
            rz_dark=None,
            b0_rule_alert=False,
            up_swir_med=round(up_swir_med, 1),
            dn_swir_med=round(dn_swir_med, 1),
            delta_swir=round(delta_swir, 1),
            slope_green=0.0,
            slope_red=0.0,
        )

    all_water = up_m | dn_m
    slope_g = 0.0
    slope_r = 0.0

    if method == "none":
        g_corr, r_corr = g, r
    elif method == "swir_direct":
        g_corr = apply_swir_direct_deglint(g, sw, all_water, subtract_floor=False)
        r_corr = apply_swir_direct_deglint(r, sw, all_water, subtract_floor=False)
        slope_g = slope_r = 1.0
    elif method == "swir_floor":
        g_corr = apply_swir_direct_deglint(g, sw, all_water, subtract_floor=True)
        r_corr = apply_swir_direct_deglint(r, sw, all_water, subtract_floor=True)
        slope_g = slope_r = 1.0
    elif method == "hedley_swir":
        g_corr, slope_g, _ = apply_hedley_deglint(g, sw, all_water)
        r_corr, slope_r, _ = apply_hedley_deglint(r, sw, all_water)
    else:  # hedley_nir
        g_corr, slope_g, _ = apply_hedley_deglint(g, n, all_water)
        r_corr, slope_r, _ = apply_hedley_deglint(r, n, all_water)

    up_br = (float(np.median(g_corr[up_m])) + float(np.median(r_corr[up_m]))) / 2.0
    dn_br = (float(np.median(g_corr[dn_m])) + float(np.median(r_corr[dn_m]))) / 2.0

    if glint_max_brightness is not None and (
        up_br > glint_max_brightness or dn_br > glint_max_brightness
    ):
        return GlintCorrectionResult(
            method=method,
            valid=False,
            reject_reason="SKIP_GLINT",
            up_br=round(up_br, 1),
            dn_br=round(dn_br, 1),
            dn_over_up=None,
            darkening_pct=None,
            rz_dark=None,
            b0_rule_alert=False,
            up_swir_med=round(up_swir_med, 1),
            dn_swir_med=round(dn_swir_med, 1),
            delta_swir=round(delta_swir, 1),
            slope_green=slope_g,
            slope_red=slope_r,
        )

    if up_br < min_corr_up_br:
        return GlintCorrectionResult(
            method=method,
            valid=False,
            reject_reason="SKIP_DEGLINT_UNDERFLOW",
            up_br=round(up_br, 1),
            dn_br=round(dn_br, 1),
            dn_over_up=None,
            darkening_pct=None,
            rz_dark=None,
            b0_rule_alert=False,
            up_swir_med=round(up_swir_med, 1),
            dn_swir_med=round(dn_swir_med, 1),
            delta_swir=round(delta_swir, 1),
            slope_green=slope_g,
            slope_red=slope_r,
        )

    ratio = dn_br / (up_br + 1e-6)
    rz = (BASELINE_MEDIAN_RATIO - ratio) / BASELINE_MAD_RATIO
    return GlintCorrectionResult(
        method=method,
        valid=True,
        reject_reason=None,
        up_br=round(up_br, 1),
        dn_br=round(dn_br, 1),
        dn_over_up=round(ratio, 3),
        darkening_pct=round((1.0 - ratio) * 100.0, 1),
        rz_dark=round(rz, 3),
        b0_rule_alert=bool(rz >= BASELINE_RZ_ALERT_THRESHOLD),
        up_swir_med=round(up_swir_med, 1),
        dn_swir_med=round(dn_swir_med, 1),
        delta_swir=round(delta_swir, 1),
        slope_green=slope_g,
        slope_red=slope_r,
    )


def persist_glint_results(
    session: Session,
    results: Mapping[str, GlintCorrectionResult],
    *,
    feature_version: str = GLINT_FEATURE_VERSION,
) -> int:
    """Persist T2.3 glint-corrected contrast features idempotently without altering B0."""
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
