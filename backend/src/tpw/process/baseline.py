"""Frozen baseline B0 detector ported from feasibility/test_frozen_backtest_2018_2026.py (T1.4).

Uses strictly frozen parameters from tpw.config (PRD P4).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import rasterio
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
    CONFLUENCE_BBOX,
    CONFLUENCE_OUT_SHAPE,
)
from tpw.db.models import Feature, ModelRun, Scene, utc_now

BASELINE_MODEL_RUN_ID = "b0-frozen"
BASELINE_FEATURE_VERSION = "b0"
BASELINE_BANDS: tuple[str, ...] = ("green", "red", "nir")


@dataclass(frozen=True, slots=True)
class BaselineB0Result:
    """Output of the frozen baseline B0 rule on a single scene."""

    status: str
    alert: bool
    valid: bool
    reject_reason: str | None
    up_px: int
    dn_px: int
    up_br: float | None = None
    dn_br: float | None = None
    dn_over_up: float | None = None
    darkening_pct: float | None = None
    rz_dark: float | None = None
    err: str | None = None

    def to_feature_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "alert": self.alert,
            "up_px": self.up_px,
            "dn_px": self.dn_px,
            "up_br": self.up_br,
            "dn_br": self.dn_br,
            "dn_over_up": self.dn_over_up,
            "darkening_pct": self.darkening_pct,
            "rz_dark": self.rz_dark,
            "err": self.err,
        }


@dataclass(frozen=True, slots=True)
class BaselineComparison:
    """Row-by-row comparison between reproduced B0 results and the frozen reference CSV."""

    total_scenes: int
    reproduced_valid: int
    reproduced_alerts: int
    reference_valid: int
    reference_alerts: int
    status_matches: int
    differences: tuple[dict[str, Any], ...]


def compute_baseline_b0(
    green: np.ndarray,
    red: np.ndarray,
    nir: np.ndarray,
) -> BaselineB0Result:
    """Run the frozen B0 baseline calculation on 300x300 green, red, nir float32 arrays."""
    g = np.asarray(green, dtype=np.float32)
    r = np.asarray(red, dtype=np.float32)
    n = np.asarray(nir, dtype=np.float32)

    if (
        g.shape != CONFLUENCE_OUT_SHAPE
        or r.shape != CONFLUENCE_OUT_SHAPE
        or n.shape != CONFLUENCE_OUT_SHAPE
    ):
        raise ValueError(
            f"Expected bands with shape {CONFLUENCE_OUT_SHAPE}, got {g.shape}, {r.shape}, {n.shape}"
        )

    ur0, ur1, uc0, uc1 = BASELINE_UP_SLICE
    dr0, dr1, dc0, dc1 = BASELINE_DN_SLICE

    ndwi = (g - n) / (g + n + np.float32(1e-6))
    up_w = ndwi[ur0:ur1, uc0:uc1] > BASELINE_NDWI_THRESHOLD
    dn_w = ndwi[dr0:dr1, dc0:dc1] > BASELINE_NDWI_THRESHOLD
    up_px = int(up_w.sum())
    dn_px = int(dn_w.sum())

    if up_px < BASELINE_MIN_WATER_PX or dn_px < BASELINE_MIN_WATER_PX:
        return BaselineB0Result(
            status="SKIP_LOW_WATER",
            alert=False,
            valid=False,
            reject_reason="SKIP_LOW_WATER",
            up_px=up_px,
            dn_px=dn_px,
        )

    up_br = (
        float(np.median(g[ur0:ur1, uc0:uc1][up_w])) + float(np.median(r[ur0:ur1, uc0:uc1][up_w]))
    ) / 2.0
    dn_br = (
        float(np.median(g[dr0:dr1, dc0:dc1][dn_w])) + float(np.median(r[dr0:dr1, dc0:dc1][dn_w]))
    ) / 2.0
    ratio = dn_br / (up_br + 1e-6)
    rz = (BASELINE_MEDIAN_RATIO - ratio) / BASELINE_MAD_RATIO

    if up_br > BASELINE_GLINT_MAX_BRIGHTNESS or dn_br > BASELINE_GLINT_MAX_BRIGHTNESS:
        status = "SKIP_GLINT"
        alert = False
        valid = False
        reject_reason: str | None = "SKIP_GLINT"
    elif rz >= BASELINE_RZ_ALERT_THRESHOLD:
        status = "ALERT"
        alert = True
        valid = True
        reject_reason = None
    else:
        status = "NORMAL"
        alert = False
        valid = True
        reject_reason = None

    return BaselineB0Result(
        status=status,
        alert=alert,
        valid=valid,
        reject_reason=reject_reason,
        up_px=up_px,
        dn_px=dn_px,
        up_br=round(up_br, 1),
        dn_br=round(dn_br, 1),
        dn_over_up=round(ratio, 3),
        darkening_pct=round((1.0 - ratio) * 100.0, 1),
        rz_dark=round(rz, 3),
    )


def process_cached_scene_baseline(scene_dir: Path) -> BaselineB0Result:
    """Load cached green/red/nir GeoTIFF windows from scene_dir and run B0."""
    arrays: dict[str, np.ndarray] = {}
    for band in BASELINE_BANDS:
        band_path = scene_dir / f"{band}.tif"
        with rasterio.open(band_path) as src:
            arrays[band] = src.read(1).astype(np.float32)
    return compute_baseline_b0(arrays["green"], arrays["red"], arrays["nir"])


def baseline_model_params() -> dict[str, Any]:
    """Return frozen B0 parameter snapshot for ModelRun persistence."""
    return {
        "bbox": list(CONFLUENCE_BBOX),
        "out_shape": list(CONFLUENCE_OUT_SHAPE),
        "ndwi_threshold": BASELINE_NDWI_THRESHOLD,
        "min_water_px": BASELINE_MIN_WATER_PX,
        "up_slice": list(BASELINE_UP_SLICE),
        "dn_slice": list(BASELINE_DN_SLICE),
        "glint_max_brightness": BASELINE_GLINT_MAX_BRIGHTNESS,
        "median_ratio": BASELINE_MEDIAN_RATIO,
        "mad_ratio": BASELINE_MAD_RATIO,
        "rz_alert_threshold": BASELINE_RZ_ALERT_THRESHOLD,
    }


def persist_baseline_results(
    session: Session,
    results: Mapping[str, BaselineB0Result],
    *,
    feature_version: str = BASELINE_FEATURE_VERSION,
) -> int:
    """Persist B0 screening status and features idempotently into SQLite."""
    run = session.get(ModelRun, BASELINE_MODEL_RUN_ID)
    if run is None:
        session.add(
            ModelRun(
                id=BASELINE_MODEL_RUN_ID,
                params=baseline_model_params(),
                train_range="2024-05-30..2026-05-25 (frozen feasibility constants)",
                created_at=utc_now(),
            )
        )
        session.flush()

    updated_count = 0
    for scene_id, res in results.items():
        scene = session.get(Scene, scene_id)
        if scene is None:
            continue
        scene.valid = res.valid
        scene.reject_reason = res.reject_reason

        existing_feat = session.get(Feature, (scene_id, feature_version))
        if existing_feat is None:
            session.add(
                Feature(
                    scene_id=scene_id,
                    version=feature_version,
                    values=res.to_feature_dict(),
                    computed_at=utc_now(),
                )
            )
        else:
            existing_feat.values = res.to_feature_dict()
            existing_feat.computed_at = utc_now()
        updated_count += 1

    session.commit()
    return updated_count


def compare_with_reference_csv(
    reproduced: pd.DataFrame,
    reference_csv_path: Path,
) -> BaselineComparison:
    """Compare reproduced B0 DataFrame against frozen_backtest_2018_2026.csv."""
    ref = pd.read_csv(reference_csv_path)
    merged = ref.merge(reproduced, on="id", suffixes=("_ref", "_rep"), how="outer")

    reproduced_valid = int(reproduced["status"].isin(["ALERT", "NORMAL"]).sum())
    reproduced_alerts = int((reproduced["status"] == "ALERT").sum())
    reference_valid = int(ref["status"].isin(["ALERT", "NORMAL"]).sum())
    reference_alerts = int((ref["status"] == "ALERT").sum())

    status_matches = 0
    differences: list[dict[str, Any]] = []

    for row in merged.itertuples(index=False):
        ref_status = getattr(row, "status_ref", None)
        rep_status = getattr(row, "status_rep", None)
        if ref_status == rep_status:
            status_matches += 1
        else:
            differences.append(
                {
                    "id": row.id,
                    "date": getattr(row, "date_ref", None) or getattr(row, "date_rep", None),
                    "ref_status": ref_status,
                    "rep_status": rep_status,
                    "ref_rz_dark": getattr(row, "rz_dark_ref", None),
                    "rep_rz_dark": getattr(row, "rz_dark_rep", None),
                }
            )

    return BaselineComparison(
        total_scenes=len(merged),
        reproduced_valid=reproduced_valid,
        reproduced_alerts=reproduced_alerts,
        reference_valid=reference_valid,
        reference_alerts=reference_alerts,
        status_matches=status_matches,
        differences=tuple(differences),
    )
