"""Offline unit tests for canonical F3 feature extraction and causality (T2.5)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import rasterio
from rasterio.transform import from_bounds
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from tpw.config import CONFLUENCE_BBOX, CONFLUENCE_OUT_SHAPE
from tpw.db.models import Base, Feature, RainDay, Scene
from tpw.process.features import (
    FEATURE_VERSION_F3,
    compute_causal_rain_features,
    compute_ndti_shift,
    extract_features_for_scene_id,
    extract_scene_features_from_arrays,
    persist_f3_features,
)
from tpw.process.plume_width import build_downstream_transects
from tpw.process.screening import build_confluence_water_polygons


def _write_synthetic_scene(
    scene_dir: Path,
    *,
    up_g: float = 1000.0,
    up_r: float = 1100.0,
    dn_g: float = 550.0,
    dn_r: float = 500.0,
    swir_val: float = 150.0,
    scl_val: int = 6,
) -> None:
    scene_dir.mkdir(parents=True, exist_ok=True)
    h, w = CONFLUENCE_OUT_SHAPE
    transform = from_bounds(*CONFLUENCE_BBOX, w, h)
    up_poly, dn_poly = build_confluence_water_polygons(
        crs="EPSG:4326", transform=transform, out_shape=(h, w)
    )

    green = np.full((h, w), 1200.0, dtype=np.float32)
    red = np.full((h, w), 1200.0, dtype=np.float32)
    nir = np.full((h, w), 2500.0, dtype=np.float32)
    swir16 = np.full((h, w), 1800.0, dtype=np.float32)
    scl = np.full((h, w), 4, dtype=np.int16)

    green[up_poly] = up_g
    red[up_poly] = up_r
    nir[up_poly] = 200.0
    swir16[up_poly] = swir_val
    scl[up_poly] = scl_val

    green[dn_poly] = dn_g
    red[dn_poly] = dn_r
    nir[dn_poly] = 200.0
    swir16[dn_poly] = swir_val
    scl[dn_poly] = scl_val

    profile = {
        "driver": "GTiff",
        "height": h,
        "width": w,
        "count": 1,
        "crs": "EPSG:4326",
        "transform": transform,
    }
    for name, arr, dtype in (
        ("green", green, "float32"),
        ("red", red, "float32"),
        ("nir", nir, "float32"),
        ("swir16", swir16, "float32"),
        ("scl", scl, "int16"),
    ):
        with rasterio.open(scene_dir / f"{name}.tif", "w", dtype=dtype, **profile) as dst:
            dst.write(arr, 1)


def test_compute_ndti_shift_direction() -> None:
    shape = (40, 40)
    up_m = np.zeros(shape, dtype=bool)
    dn_m = np.zeros(shape, dtype=bool)
    up_m[0:10, 0:10] = True
    dn_m[20:30, 20:30] = True

    green = np.full(shape, 1000.0, dtype=np.float32)
    red = np.full(shape, 1000.0, dtype=np.float32)
    red[up_m] = 1200.0  # upstream turbid -> positive NDTI
    red[dn_m] = 800.0  # downstream dark/less red -> negative NDTI

    up_ndti, dn_ndti, shift = compute_ndti_shift(green, red, up_m, dn_m)
    assert up_ndti is not None and up_ndti > 0
    assert dn_ndti is not None and dn_ndti < 0
    assert shift == pytest.approx(round(dn_ndti - up_ndti, 4), abs=1e-4)


def test_causal_rain_features_no_future_leakage() -> None:
    days = [date(2025, 1, 1) + pd.Timedelta(days=i).to_pytimedelta() for i in range(40)]
    base_df = pd.DataFrame({"date": days, "mm": [2.0] * 40})
    future_shock_df = base_df.copy()
    # Mutate ONLY dates strictly after 2025-01-25 with massive rain
    future_shock_df.loc[future_shock_df["date"] > date(2025, 1, 25), "mm"] = 500.0

    f_base = compute_causal_rain_features(base_df)
    f_shock = compute_causal_rain_features(future_shock_df)

    # Every day <= 2025-01-25 must be bit-for-bit identical
    for d in days:
        if d <= date(2025, 1, 25):
            assert f_base[d] == f_shock[d], f"Future rain leaked into {d}"
    # Day after shock must differ
    assert f_shock[date(2025, 1, 26)]["rain_sum_7d"] > f_base[date(2025, 1, 26)]["rain_sum_7d"]


def test_extract_features_reproducible_from_scene_id(tmp_path: Path) -> None:
    scene_dir = tmp_path / "S2A_SYNTH_20250405"
    _write_synthetic_scene(scene_dir, up_g=1000.0, up_r=1100.0, dn_g=550.0, dn_r=500.0)

    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        scene = Scene(
            id="S2A_SYNTH_20250405",
            acquired_at=datetime(2025, 4, 5, 7, 50, tzinfo=UTC),
            platform="sentinel-2a",
            orbit="R135",
            cloud=1.5,
            cache_path=str(scene_dir),
        )
        session.add(scene)
        for day_offset in range(20):
            session.add(
                RainDay(
                    date=date(2025, 3, 20) + pd.Timedelta(days=day_offset).to_pytimedelta(),
                    mm=5.0,
                    source="open_meteo_archive",
                )
            )
        session.commit()

        vec1 = extract_features_for_scene_id(session, "S2A_SYNTH_20250405")
        vec2 = extract_features_for_scene_id(session, "S2A_SYNTH_20250405")
        assert vec1 == vec2
        assert vec1.valid is True
        assert vec1.reject_reason is None
        assert vec1.dn_over_up == pytest.approx(0.5, abs=0.01)
        assert vec1.plume_width_fraction == pytest.approx(1.0, abs=0.01)
        assert vec1.ndti_shift is not None and vec1.ndti_shift < 0
        assert vec1.month == 4
        assert vec1.is_orbit_r135 == 1
        assert vec1.rain_sum_17d == pytest.approx(85.0, abs=0.1)

        # Persisting twice must be idempotent
        n1 = persist_f3_features(session, {scene.id: vec1})
        n2 = persist_f3_features(session, {scene.id: vec1})
        assert n1 == 1 and n2 == 1
        stored = session.get(Feature, (scene.id, FEATURE_VERSION_F3))
        assert stored is not None
        assert stored.values["dn_over_up"] == vec1.dn_over_up
        assert stored.values["plume_width_fraction"] == vec1.plume_width_fraction


def test_extract_features_cloudy_scene_rejected() -> None:
    h, w = CONFLUENCE_OUT_SHAPE
    transform = from_bounds(*CONFLUENCE_BBOX, w, h)
    up_poly, dn_poly = build_confluence_water_polygons(
        crs="EPSG:4326", transform=transform, out_shape=(h, w)
    )
    arr = np.full((h, w), 1000.0, dtype=np.float32)
    scl = np.full((h, w), 9, dtype=np.int16)  # Cloud high probability everywhere

    vec = extract_scene_features_from_arrays(
        scene_id="S2B_CLOUDY",
        acquired_date=date(2024, 6, 10),
        platform="sentinel-2b",
        orbit="R092",
        cloud_pct=95.0,
        green=arr,
        red=arr,
        nir=arr,
        swir16=arr,
        scl=scl,
        up_polygon_mask=up_poly,
        dn_polygon_mask=dn_poly,
        transects=build_downstream_transects(),
    )
    assert vec.valid is False
    assert vec.reject_reason == "SKIP_CLOUD_SCL"
    assert vec.b0_prep_alert is False
    assert vec.dn_over_up is None
