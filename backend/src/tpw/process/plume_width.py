"""Cross-river plume width transects across the downstream Tigris (T2.4, PRD P6 F4).

Measures the fraction of screened downstream river water width that is optically darker
than the upstream Tigris reference brightness across perpendicular transects.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from sqlalchemy.orm import Session

from tpw.config import (
    BASELINE_MIN_WATER_PX,
    CONFLUENCE_OUT_SHAPE,
    PLUME_DARK_RATIO_THRESHOLD,
    PLUME_MIN_TRANSECT_WATER_PX,
    PLUME_MIN_VALID_TRANSECTS,
    PLUME_N_TRANSECTS,
    PLUME_TRANSECT_END_RC,
    PLUME_TRANSECT_HALF_WIDTH_PX,
    PLUME_TRANSECT_START_RC,
)
from tpw.db.models import Feature, Scene, utc_now

PLUME_WIDTH_FEATURE_VERSION = "plume_width_t24"


@dataclass(frozen=True, slots=True)
class TransectMeasurement:
    """Single cross-river transect measurement (NW/west bank to SE/east Diyala bank)."""

    index: int
    start_rc: tuple[int, int]
    end_rc: tuple[int, int]
    water_px: int
    dark_px: int
    dark_fraction: float | None
    contiguous_dark_fraction: float | None
    west_half_dark_fraction: float | None
    east_half_dark_fraction: float | None
    east_bank_dark_fraction: float | None
    valid: bool


@dataclass(frozen=True, slots=True)
class PlumeWidthResult:
    """Aggregated cross-river plume width metrics across downstream Tigris transects."""

    valid: bool
    reject_reason: str | None
    up_ref_br: float | None
    dark_threshold_br: float | None
    valid_transects: int
    total_transects: int
    median_transect_water_px: float | None
    plume_width_fraction: float | None
    plume_width_mean: float | None
    plume_width_p75: float | None
    contiguous_width_fraction: float | None
    west_half_dark_fraction: float | None
    east_half_dark_fraction: float | None
    east_bank_width_fraction: float | None
    transects: tuple[TransectMeasurement, ...]

    def to_feature_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "reject_reason": self.reject_reason,
            "up_ref_br": self.up_ref_br,
            "dark_threshold_br": self.dark_threshold_br,
            "valid_transects": self.valid_transects,
            "total_transects": self.total_transects,
            "median_transect_water_px": self.median_transect_water_px,
            "plume_width_fraction": self.plume_width_fraction,
            "plume_width_mean": self.plume_width_mean,
            "plume_width_p75": self.plume_width_p75,
            "contiguous_width_fraction": self.contiguous_width_fraction,
            "west_half_dark_fraction": self.west_half_dark_fraction,
            "east_half_dark_fraction": self.east_half_dark_fraction,
            "east_bank_width_fraction": self.east_bank_width_fraction,
        }


def build_downstream_transects(
    *,
    n_transects: int = PLUME_N_TRANSECTS,
    start_rc: tuple[float, float] = PLUME_TRANSECT_START_RC,
    end_rc: tuple[float, float] = PLUME_TRANSECT_END_RC,
    half_width_px: float = PLUME_TRANSECT_HALF_WIDTH_PX,
) -> list[tuple[tuple[int, int], tuple[int, int]]]:
    """Generate evenly spaced bank-to-bank transects perpendicular to downstream Tigris flow.

    Each transect runs from the NW (west/right) bank toward the SE (east/Diyala) bank.
    """
    if n_transects < 1:
        raise ValueError("n_transects must be >= 1")

    r0, c0 = start_rc
    r1, c1 = end_rc
    dr = r1 - r0
    dc = c1 - c0
    length = float(np.hypot(dr, dc))
    if length <= 0:
        raise ValueError("start_rc and end_rc must be distinct")

    # Flow goes NE -> SW (dr > 0, dc < 0). Left-hand perpendicular pointing NW -> SE has dc > 0.
    perp_r = -dc / length
    perp_c = dr / length
    if perp_c < 0:
        perp_r, perp_c = -perp_r, -perp_c

    fracs = [0.5] if n_transects == 1 else np.linspace(0.0, 1.0, n_transects).tolist()
    transects: list[tuple[tuple[int, int], tuple[int, int]]] = []
    for t in fracs:
        cr = r0 + t * dr
        cc = c0 + t * dc
        p_nw = (int(round(cr - half_width_px * perp_r)), int(round(cc - half_width_px * perp_c)))
        p_se = (int(round(cr + half_width_px * perp_r)), int(round(cc + half_width_px * perp_c)))
        transects.append((p_nw, p_se))
    return transects


def sample_transect_pixels(
    start_rc: tuple[int, int],
    end_rc: tuple[int, int],
    *,
    shape: tuple[int, int] = CONFLUENCE_OUT_SHAPE,
) -> list[tuple[int, int]]:
    """Sample ordered unique integer (row, col) pixels along a transect segment."""
    r0, c0 = start_rc
    r1, c1 = end_rc
    steps = max(abs(r1 - r0), abs(c1 - c0))
    n_samples = max(steps * 2 + 1, 2)
    rs = np.rint(np.linspace(r0, r1, n_samples)).astype(int)
    cs = np.rint(np.linspace(c0, c1, n_samples)).astype(int)

    h, w = shape
    seen: set[tuple[int, int]] = set()
    ordered: list[tuple[int, int]] = []
    for r_i, c_i in zip(rs.tolist(), cs.tolist(), strict=True):
        if 0 <= r_i < h and 0 <= c_i < w:
            pt = (r_i, c_i)
            if pt not in seen:
                seen.add(pt)
                ordered.append(pt)
    return ordered


def _longest_true_run(flags: np.ndarray) -> int:
    best = 0
    current = 0
    for val in flags.tolist():
        if val:
            current += 1
            if current > best:
                best = current
        else:
            current = 0
    return best


def _east_bank_run(flags: np.ndarray) -> int:
    """Count contiguous dark pixels anchored at the SE/east bank (allowing 1 mixed edge pixel)."""
    arr = flags.tolist()
    if not arr:
        return 0
    idx = len(arr) - 1
    if not arr[idx] and len(arr) >= 2 and arr[idx - 1]:
        idx -= 1
    run = 0
    while idx >= 0 and arr[idx]:
        run += 1
        idx -= 1
    return run


def compute_plume_width(
    green: np.ndarray,
    red: np.ndarray,
    up_water_mask: np.ndarray,
    dn_water_mask: np.ndarray,
    *,
    transects: Sequence[tuple[tuple[int, int], tuple[int, int]]] | None = None,
    dark_ratio_threshold: float = PLUME_DARK_RATIO_THRESHOLD,
    min_up_px: int = BASELINE_MIN_WATER_PX,
    min_transect_water_px: int = PLUME_MIN_TRANSECT_WATER_PX,
    min_valid_transects: int = PLUME_MIN_VALID_TRANSECTS,
) -> PlumeWidthResult:
    """Measure cross-river plume width fraction across downstream Tigris transects (F4)."""
    g = np.asarray(green, dtype=np.float32)
    r = np.asarray(red, dtype=np.float32)
    up_m = np.asarray(up_water_mask, dtype=bool)
    dn_m = np.asarray(dn_water_mask, dtype=bool)

    if not (g.shape == r.shape == up_m.shape == dn_m.shape):
        raise ValueError(
            f"Shape mismatch: green={g.shape}, red={r.shape}, up={up_m.shape}, dn={dn_m.shape}"
        )

    seg_list = list(transects) if transects is not None else build_downstream_transects()
    if int(up_m.sum()) < min_up_px:
        return PlumeWidthResult(
            valid=False,
            reject_reason="SKIP_LOW_UPSTREAM_WATER",
            up_ref_br=None,
            dark_threshold_br=None,
            valid_transects=0,
            total_transects=len(seg_list),
            median_transect_water_px=None,
            plume_width_fraction=None,
            plume_width_mean=None,
            plume_width_p75=None,
            contiguous_width_fraction=None,
            west_half_dark_fraction=None,
            east_half_dark_fraction=None,
            east_bank_width_fraction=None,
            transects=(),
        )

    brightness = (g + r) / np.float32(2.0)
    up_ref_br = (float(np.median(g[up_m])) + float(np.median(r[up_m]))) / 2.0
    if up_ref_br <= 0.0:
        return PlumeWidthResult(
            valid=False,
            reject_reason="SKIP_NONPOSITIVE_UPSTREAM_BR",
            up_ref_br=round(up_ref_br, 1),
            dark_threshold_br=None,
            valid_transects=0,
            total_transects=len(seg_list),
            median_transect_water_px=None,
            plume_width_fraction=None,
            plume_width_mean=None,
            plume_width_p75=None,
            contiguous_width_fraction=None,
            west_half_dark_fraction=None,
            east_half_dark_fraction=None,
            east_bank_width_fraction=None,
            transects=(),
        )

    dark_threshold_br = dark_ratio_threshold * up_ref_br
    measurements: list[TransectMeasurement] = []
    valid_dark_fracs: list[float] = []
    valid_contig_fracs: list[float] = []
    valid_west_fracs: list[float] = []
    valid_east_half_fracs: list[float] = []
    valid_east_bank_fracs: list[float] = []
    valid_widths: list[int] = []

    for idx, (p0, p1) in enumerate(seg_list):
        pts = sample_transect_pixels(p0, p1, shape=g.shape)
        water_pts = [(rr, cc) for rr, cc in pts if dn_m[rr, cc]]
        n_water = len(water_pts)
        if n_water < min_transect_water_px:
            measurements.append(
                TransectMeasurement(
                    index=idx,
                    start_rc=p0,
                    end_rc=p1,
                    water_px=n_water,
                    dark_px=0,
                    dark_fraction=None,
                    contiguous_dark_fraction=None,
                    west_half_dark_fraction=None,
                    east_half_dark_fraction=None,
                    east_bank_dark_fraction=None,
                    valid=False,
                )
            )
            continue

        vals = np.array([brightness[rr, cc] for rr, cc in water_pts], dtype=np.float32)
        is_dark = vals < dark_threshold_br
        n_dark = int(is_dark.sum())
        mid = n_water // 2
        dark_frac = n_dark / n_water
        contig_frac = _longest_true_run(is_dark) / n_water
        west_frac = float(is_dark[:mid].mean())
        east_half_frac = float(is_dark[mid:].mean())
        east_bank_frac = _east_bank_run(is_dark) / n_water

        valid_dark_fracs.append(dark_frac)
        valid_contig_fracs.append(contig_frac)
        valid_west_fracs.append(west_frac)
        valid_east_half_fracs.append(east_half_frac)
        valid_east_bank_fracs.append(east_bank_frac)
        valid_widths.append(n_water)
        measurements.append(
            TransectMeasurement(
                index=idx,
                start_rc=p0,
                end_rc=p1,
                water_px=n_water,
                dark_px=n_dark,
                dark_fraction=round(dark_frac, 4),
                contiguous_dark_fraction=round(contig_frac, 4),
                west_half_dark_fraction=round(west_frac, 4),
                east_half_dark_fraction=round(east_half_frac, 4),
                east_bank_dark_fraction=round(east_bank_frac, 4),
                valid=True,
            )
        )

    if len(valid_dark_fracs) < min_valid_transects:
        return PlumeWidthResult(
            valid=False,
            reject_reason="SKIP_INSUFFICIENT_TRANSECTS",
            up_ref_br=round(up_ref_br, 1),
            dark_threshold_br=round(dark_threshold_br, 1),
            valid_transects=len(valid_dark_fracs),
            total_transects=len(seg_list),
            median_transect_water_px=(
                round(float(np.median(valid_widths)), 1) if valid_widths else None
            ),
            plume_width_fraction=None,
            plume_width_mean=None,
            plume_width_p75=None,
            contiguous_width_fraction=None,
            west_half_dark_fraction=None,
            east_half_dark_fraction=None,
            east_bank_width_fraction=None,
            transects=tuple(measurements),
        )

    return PlumeWidthResult(
        valid=True,
        reject_reason=None,
        up_ref_br=round(up_ref_br, 1),
        dark_threshold_br=round(dark_threshold_br, 1),
        valid_transects=len(valid_dark_fracs),
        total_transects=len(seg_list),
        median_transect_water_px=round(float(np.median(valid_widths)), 1),
        plume_width_fraction=round(float(np.median(valid_dark_fracs)), 4),
        plume_width_mean=round(float(np.mean(valid_dark_fracs)), 4),
        plume_width_p75=round(float(np.percentile(valid_dark_fracs, 75)), 4),
        contiguous_width_fraction=round(float(np.median(valid_contig_fracs)), 4),
        west_half_dark_fraction=round(float(np.median(valid_west_fracs)), 4),
        east_half_dark_fraction=round(float(np.median(valid_east_half_fracs)), 4),
        east_bank_width_fraction=round(float(np.median(valid_east_bank_fracs)), 4),
        transects=tuple(measurements),
    )


def persist_plume_width_results(
    session: Session,
    results: Mapping[str, PlumeWidthResult],
    *,
    feature_version: str = PLUME_WIDTH_FEATURE_VERSION,
) -> int:
    """Persist T2.4 plume-width features idempotently without modifying earlier versions."""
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
