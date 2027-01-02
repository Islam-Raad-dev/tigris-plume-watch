"""Offline unit tests for frozen baseline B0 processing and reproduction (T1.4)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from rasterio.transform import from_bounds as transform_from_bounds

from tpw.config import BASELINE_DN_SLICE, BASELINE_UP_SLICE, CONFLUENCE_OUT_SHAPE
from tpw.db import (
    Feature,
    ModelRun,
    Scene,
    create_db_engine,
    make_session_factory,
    upgrade_database,
)
from tpw.process.baseline import (
    compare_with_reference_csv,
    compute_baseline_b0,
    persist_baseline_results,
    process_cached_scene_baseline,
)


def _make_synthetic_bands(
    *,
    up_green: float = 1000.0,
    up_red: float = 1000.0,
    dn_green: float = 980.0,
    dn_red: float = 980.0,
    water_nir: float = 500.0,
    up_water_px: int = 100,
    dn_water_px: int = 100,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Build 300x300 synthetic green/red/nir arrays with controlled upstream/downstream water."""
    h, w = CONFLUENCE_OUT_SHAPE
    green = np.full((h, w), 1200.0, dtype=np.float32)
    red = np.full((h, w), 1200.0, dtype=np.float32)
    # Land has higher NIR than green -> NDWI < 0
    nir = np.full((h, w), 2500.0, dtype=np.float32)

    ur0, ur1, uc0, uc1 = BASELINE_UP_SLICE
    dr0, dr1, dc0, dc1 = BASELINE_DN_SLICE

    up_cols = uc1 - uc0
    for idx in range(up_water_px):
        rr = ur0 + idx // up_cols
        cc = uc0 + idx % up_cols
        green[rr, cc] = up_green
        red[rr, cc] = up_red
        nir[rr, cc] = water_nir

    dn_cols = dc1 - dc0
    for idx in range(dn_water_px):
        rr = dr0 + idx // dn_cols
        cc = dc0 + idx % dn_cols
        green[rr, cc] = dn_green
        red[rr, cc] = dn_red
        nir[rr, cc] = water_nir

    return green, red, nir


def test_compute_baseline_b0_normal_scene() -> None:
    g, r, n = _make_synthetic_bands(up_green=1000, up_red=1000, dn_green=980, dn_red=980)
    res = compute_baseline_b0(g, r, n)
    assert res.status == "NORMAL"
    assert res.alert is False
    assert res.valid is True
    assert res.reject_reason is None
    assert res.up_px == 100
    assert res.dn_px == 100
    assert res.dn_over_up == 0.98


def test_compute_baseline_b0_alert_scene_matches_apr5_behavior() -> None:
    # Up brightness ~ 2192.2 (just below 2200 glint limit), dn ~ 1348 -> dn/up ~ 0.615 -> ALERT
    g, r, n = _make_synthetic_bands(
        up_green=2192.2, up_red=2192.2, dn_green=1348.2, dn_red=1348.2, water_nir=500.0
    )
    res = compute_baseline_b0(g, r, n)
    assert res.status == "ALERT"
    assert res.alert is True
    assert res.valid is True
    assert res.up_br == 2192.2
    assert res.dn_over_up == 0.615
    assert res.rz_dark is not None and res.rz_dark >= 1.5


def test_compute_baseline_b0_skips_glint_above_2200() -> None:
    g, r, n = _make_synthetic_bands(
        up_green=2201.0, up_red=2201.0, dn_green=1200.0, dn_red=1200.0, water_nir=500.0
    )
    res = compute_baseline_b0(g, r, n)
    assert res.status == "SKIP_GLINT"
    assert res.alert is False
    assert res.valid is False
    assert res.reject_reason == "SKIP_GLINT"


def test_compute_baseline_b0_skips_low_water_below_20_px() -> None:
    g, r, n = _make_synthetic_bands(up_water_px=15, dn_water_px=100)
    res = compute_baseline_b0(g, r, n)
    assert res.status == "SKIP_LOW_WATER"
    assert res.alert is False
    assert res.valid is False
    assert res.reject_reason == "SKIP_LOW_WATER"
    assert res.dn_over_up is None


def test_process_cached_scene_and_persist_idempotently(tmp_path: Path) -> None:
    scene_dir = tmp_path / "S2A_38SMB_20260405_0_L2A"
    scene_dir.mkdir()
    g, r, n = _make_synthetic_bands(
        up_green=2000, up_red=2000, dn_green=1300, dn_red=1300, water_nir=400
    )
    transform = transform_from_bounds(0, 0, 3000, 3000, 300, 300)
    for name, arr in [("green", g), ("red", r), ("nir", n)]:
        with rasterio.open(
            scene_dir / f"{name}.tif",
            "w",
            driver="GTiff",
            height=300,
            width=300,
            count=1,
            dtype="float32",
            crs="EPSG:32638",
            transform=transform,
        ) as dst:
            dst.write(arr, 1)

    res = process_cached_scene_baseline(scene_dir)
    assert res.status == "ALERT"
    assert res.alert is True

    db_url = f"sqlite:///{tmp_path / 'b0.db'}"
    upgrade_database(db_url)
    engine = create_db_engine(db_url)
    session_factory = make_session_factory(engine)
    try:
        with session_factory() as session:
            session.add(
                Scene(
                    id="S2A_38SMB_20260405_0_L2A",
                    acquired_at=datetime(2026, 4, 5, 7, 50, tzinfo=UTC),
                    platform="sentinel-2a",
                    cloud=1.2,
                    cache_path=str(scene_dir),
                )
            )
            session.commit()

            persist_baseline_results(session, {"S2A_38SMB_20260405_0_L2A": res})
            # Re-running persist must be idempotent
            persist_baseline_results(session, {"S2A_38SMB_20260405_0_L2A": res})

            scene = session.get(Scene, "S2A_38SMB_20260405_0_L2A")
            feat = session.get(Feature, ("S2A_38SMB_20260405_0_L2A", "b0"))
            run = session.get(ModelRun, "b0-frozen")
            assert scene is not None and scene.valid is True and scene.reject_reason is None
            assert feat is not None and feat.values["alert"] is True
            assert run is not None
    finally:
        engine.dispose()


def test_compare_with_reference_csv_counts_matches_and_diffs(tmp_path: Path) -> None:
    ref_csv = tmp_path / "ref.csv"
    pd.DataFrame(
        [
            {"id": "S1", "date": "2026-04-05", "status": "ALERT", "alert": True, "rz_dark": 3.52},
            {"id": "S2", "date": "2026-04-07", "status": "NORMAL", "alert": False, "rz_dark": 0.40},
        ]
    ).to_csv(ref_csv, index=False)

    reproduced = pd.DataFrame(
        [
            {"id": "S1", "date": "2026-04-05", "status": "ALERT", "alert": True, "rz_dark": 3.52},
            {"id": "S2", "date": "2026-04-07", "status": "ALERT", "alert": True, "rz_dark": 1.60},
        ]
    )

    cmp = compare_with_reference_csv(reproduced, ref_csv)
    assert cmp.total_scenes == 2
    assert cmp.reproduced_valid == 2
    assert cmp.reproduced_alerts == 2
    assert cmp.reference_valid == 2
    assert cmp.reference_alerts == 1
    assert cmp.status_matches == 1
    assert len(cmp.differences) == 1
    assert cmp.differences[0]["id"] == "S2"
