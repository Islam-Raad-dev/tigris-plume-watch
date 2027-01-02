"""Offline unit tests for T2.2 static water polygon and SCL screening (PRD P6 F2)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.transform import from_bounds as transform_from_bounds

from tpw.config import (
    BASELINE_DN_SLICE,
    BASELINE_UP_SLICE,
    CONFLUENCE_BBOX,
    CONFLUENCE_OUT_SHAPE,
    DOWNSTREAM_WATER_POLYGON_WGS84,
    UPSTREAM_WATER_POLYGON_WGS84,
)
from tpw.db import (
    Feature,
    Scene,
    create_db_engine,
    make_session_factory,
    upgrade_database,
)
from tpw.process.screening import (
    SCREENING_FEATURE_VERSION,
    build_confluence_water_polygons,
    extract_screened_water_masks,
    persist_screening_results,
    process_cached_scene_screening,
    rasterize_water_polygon,
    screen_scene,
)


def _confluence_utm_transform() -> tuple[str, rasterio.Affine]:
    crs = "EPSG:32638"
    transformer = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
    x0, y0 = transformer.transform(CONFLUENCE_BBOX[0], CONFLUENCE_BBOX[1])
    x1, y1 = transformer.transform(CONFLUENCE_BBOX[2], CONFLUENCE_BBOX[3])
    height, width = CONFLUENCE_OUT_SHAPE
    return crs, transform_from_bounds(x0, y0, x1, y1, width, height)


def _make_synthetic_river_scene(
    *,
    up_br: float = 1000.0,
    dn_br: float = 980.0,
    water_nir: float = 400.0,
    off_channel_up_br: float | None = None,
    scl_fill: int = 6,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Build synthetic 300x300 bands + SCL + explicit UP/DN river polygon masks."""
    h, w = CONFLUENCE_OUT_SHAPE
    green = np.full((h, w), 1200.0, dtype=np.float32)
    red = np.full((h, w), 1200.0, dtype=np.float32)
    nir = np.full((h, w), 2500.0, dtype=np.float32)
    scl = np.full((h, w), 5, dtype=np.uint8)  # bare soil outside water

    up_poly = np.zeros((h, w), dtype=bool)
    dn_poly = np.zeros((h, w), dtype=bool)
    up_poly[112:124, 10:90] = True  # 960 px inside UP_SLICE
    dn_poly[225:265, 60:72] = True  # 480 px inside DN_SLICE

    # River water occupies the middle half of each corridor polygon
    up_river = np.zeros((h, w), dtype=bool)
    dn_river = np.zeros((h, w), dtype=bool)
    up_river[115:121, 10:90] = True  # 480 water px
    dn_river[225:265, 63:69] = True  # 240 water px

    green[up_river] = up_br
    red[up_river] = up_br
    nir[up_river] = water_nir
    scl[up_river] = scl_fill

    green[dn_river] = dn_br
    red[dn_river] = dn_br
    nir[dn_river] = water_nir
    scl[dn_river] = scl_fill

    # Optional off-channel pond inside UP_SLICE but outside up_poly
    if off_channel_up_br is not None:
        green[150:175, 10:80] = off_channel_up_br
        red[150:175, 10:80] = off_channel_up_br
        nir[150:175, 10:80] = 200.0
        scl[150:175, 10:80] = 6

    return green, red, nir, scl, up_poly, dn_poly


def test_rasterize_confluence_water_polygons_stay_inside_reach_slices() -> None:
    crs, transform = _confluence_utm_transform()
    up_mask = rasterize_water_polygon(
        UPSTREAM_WATER_POLYGON_WGS84, crs=crs, transform=transform, out_shape=CONFLUENCE_OUT_SHAPE
    )
    dn_mask = rasterize_water_polygon(
        DOWNSTREAM_WATER_POLYGON_WGS84, crs=crs, transform=transform, out_shape=CONFLUENCE_OUT_SHAPE
    )
    assert up_mask.shape == CONFLUENCE_OUT_SHAPE
    assert dn_mask.shape == CONFLUENCE_OUT_SHAPE
    assert up_mask.dtype == np.bool_
    assert dn_mask.dtype == np.bool_
    assert int(up_mask.sum()) > 1000
    assert int(dn_mask.sum()) > 1000

    ur0, ur1, uc0, uc1 = BASELINE_UP_SLICE
    dr0, dr1, dc0, dc1 = BASELINE_DN_SLICE
    # Must stay strictly inside the baseline UP/DN slices (zero leakage outside)
    assert int(up_mask[ur0:ur1, uc0:uc1].sum()) == int(up_mask.sum())
    assert int(dn_mask[dr0:dr1, dc0:dc1].sum()) == int(dn_mask.sum())
    assert not np.any(up_mask & dn_mask)


def test_extract_screened_water_masks_excludes_off_channel_ponds_and_clouds() -> None:
    g, r, n, scl, up_poly, dn_poly = _make_synthetic_river_scene(
        up_br=1000.0, dn_br=980.0, off_channel_up_br=4000.0
    )
    # Mark half of upstream water as SCL cloud high probability (9)
    scl[115:121, 10:50] = 9

    masks = extract_screened_water_masks(g, n, scl, up_poly, dn_poly)
    # Off-channel pond at rows 150..175 must be completely excluded
    assert not np.any(masks.up_water[150:175, 10:80])
    # Cloud-masked half of upstream river must be excluded
    assert not np.any(masks.up_water[115:121, 10:50])
    # Clear half of upstream river remains valid
    assert int(masks.up_water.sum()) == 240
    assert int(masks.dn_water.sum()) == 240
    assert 0.20 < masks.up_scl_invalid_frac < 0.30


def test_screen_scene_valid_clear_river_ignores_off_channel_bright_pond() -> None:
    g, r, n, scl, up_poly, dn_poly = _make_synthetic_river_scene(
        up_br=1000.0, dn_br=980.0, off_channel_up_br=5000.0
    )
    res = screen_scene(g, r, n, scl, up_poly, dn_poly)
    assert res.valid is True
    assert res.status == "VALID"
    assert res.reject_reason is None
    assert res.up_br == 1000.0
    assert res.dn_br == 980.0
    assert res.dn_over_up == 0.98
    assert res.b0_rule_alert is False


def test_screen_scene_rejects_cloud_corridor_with_explicit_reason() -> None:
    g, r, n, scl, up_poly, dn_poly = _make_synthetic_river_scene(up_br=1000.0, dn_br=600.0)
    # Cover 40% of DN polygon with SCL thin cirrus (10) -> exceeds 0.25 default cap
    scl[225:245, 60:72] = 10
    res = screen_scene(g, r, n, scl, up_poly, dn_poly, max_corridor_invalid_frac=0.25)
    assert res.valid is False
    assert res.status == "SKIP_CLOUD_SCL"
    assert res.reject_reason == "SKIP_CLOUD_SCL"
    assert res.b0_rule_alert is False
    assert res.dn_scl_invalid_frac >= 0.40


def test_screen_scene_rejects_low_water_when_valid_pixels_below_minimum() -> None:
    g, r, n, scl, up_poly, dn_poly = _make_synthetic_river_scene()
    # Make almost all DN river pixels non-water (NIR > green AND SCL=5 bare soil)
    n[225:263, 63:69] = 2500.0
    scl[225:263, 63:69] = 5
    res = screen_scene(g, r, n, scl, up_poly, dn_poly, min_water_px=20)
    assert res.valid is False
    assert res.status == "SKIP_LOW_WATER"
    assert res.reject_reason == "SKIP_LOW_WATER"
    assert res.dn_px < 20


def test_extract_screened_water_masks_recovers_hazy_turbid_river_via_scl6() -> None:
    # Simulate hazy/hyper-turbid flood water where NIR > Green (NDWI < 0) inside river polygon,
    # while Sen2Cor still classifies the river channel as SCL=6 (water).
    g, r, n, scl, up_poly, dn_poly = _make_synthetic_river_scene(
        up_br=2100.0, dn_br=1150.0, water_nir=1600.0, scl_fill=6
    )
    # Force NDWI < 0 on DN river (green=1150 < nir=1600), keep SCL=6 inside DN river
    masks = extract_screened_water_masks(g, n, scl, up_poly, dn_poly)
    assert int(masks.dn_water.sum()) == 240
    res = screen_scene(g, r, n, scl, up_poly, dn_poly)
    assert res.valid is True
    assert res.status == "VALID"
    assert res.b0_rule_alert is True


def test_screen_scene_rejects_adjacent_reach_cloud_shadow_with_explicit_reason() -> None:
    # River water itself stays SCL=6 (as Sen2Cor often does under cloud shadows),
    # while >10% of the surrounding DN_SLICE land (strictly outside dn_poly) is SCL=3.
    g, r, n, scl, up_poly, dn_poly = _make_synthetic_river_scene(up_br=1000.0, dn_br=250.0)
    scl[210:290, 10:40] = 3  # 2,400 px (~24.8% of DN_SLICE), 0 overlap with dn_poly (cols 60..72)
    res = screen_scene(g, r, n, scl, up_poly, dn_poly)
    assert res.valid is False
    assert res.status == "SKIP_CLOUD_SHADOW_SCL"
    assert res.reject_reason == "SKIP_CLOUD_SHADOW_SCL"
    assert res.dn_scl_invalid_frac == 0.0
    assert res.dn_reach_shadow_frac > 0.10
    assert res.b0_rule_alert is False


def test_screen_scene_rejects_glint_above_brightness_cap() -> None:
    g, r, n, scl, up_poly, dn_poly = _make_synthetic_river_scene(up_br=2350.0, dn_br=1200.0)
    res = screen_scene(g, r, n, scl, up_poly, dn_poly)
    assert res.valid is False
    assert res.status == "SKIP_GLINT"
    assert res.reject_reason == "SKIP_GLINT"
    assert res.b0_rule_alert is False


def test_process_cached_scene_screening_and_persist_without_touching_b0(tmp_path: Path) -> None:
    crs, transform = _confluence_utm_transform()
    up_poly, dn_poly = build_confluence_water_polygons(crs=crs, transform=transform)

    h, w = CONFLUENCE_OUT_SHAPE
    green = np.full((h, w), 1200.0, dtype=np.float32)
    red = np.full((h, w), 1200.0, dtype=np.float32)
    nir = np.full((h, w), 2500.0, dtype=np.float32)
    scl = np.full((h, w), 5, dtype=np.uint8)

    # Fill real confluence polygons with dark plume contrast matching Apr 5
    green[up_poly] = 1800.0
    red[up_poly] = 1800.0
    nir[up_poly] = 500.0
    scl[up_poly] = 6

    green[dn_poly] = 1100.0
    red[dn_poly] = 1100.0
    nir[dn_poly] = 500.0
    scl[dn_poly] = 6

    scene_dir = tmp_path / "S2C_38SMB_20260405_0_L2A"
    scene_dir.mkdir()
    for band, arr, dtype in [
        ("green", green, "float32"),
        ("red", red, "float32"),
        ("nir", nir, "float32"),
        ("scl", scl, "uint8"),
    ]:
        with rasterio.open(
            scene_dir / f"{band}.tif",
            "w",
            driver="GTiff",
            height=h,
            width=w,
            count=1,
            dtype=dtype,
            crs=crs,
            transform=transform,
        ) as dst:
            dst.write(arr, 1)

    res = process_cached_scene_screening(scene_dir)
    assert res.valid is True
    assert res.status == "VALID"
    assert res.b0_rule_alert is True
    assert res.dn_over_up is not None and res.dn_over_up < 0.7

    db_url = f"sqlite:///{tmp_path / 'screen.db'}"
    upgrade_database(db_url)
    engine = create_db_engine(db_url)
    session_factory = make_session_factory(engine)
    try:
        with session_factory() as session:
            session.add(
                Scene(
                    id="S2C_38SMB_20260405_0_L2A",
                    acquired_at=datetime(2026, 4, 5, 7, 50, tzinfo=UTC),
                    platform="sentinel-2c",
                    cloud=8.5,
                    valid=True,
                    reject_reason=None,
                    cache_path=str(scene_dir),
                )
            )
            session.flush()
            session.add(
                Feature(
                    scene_id="S2C_38SMB_20260405_0_L2A",
                    version="b0",
                    values={"status": "ALERT", "alert": True},
                )
            )
            session.commit()

            count1 = persist_screening_results(session, {"S2C_38SMB_20260405_0_L2A": res})
            count2 = persist_screening_results(session, {"S2C_38SMB_20260405_0_L2A": res})
            assert count1 == 1 and count2 == 1

            b0_feat = session.get(Feature, ("S2C_38SMB_20260405_0_L2A", "b0"))
            sc_feat = session.get(Feature, ("S2C_38SMB_20260405_0_L2A", SCREENING_FEATURE_VERSION))
            assert b0_feat is not None and b0_feat.values["status"] == "ALERT"
            assert sc_feat is not None and sc_feat.values["status"] == "VALID"
            assert sc_feat.values["b0_rule_alert"] is True
    finally:
        engine.dispose()
