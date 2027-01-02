"""Offline unit tests for T2.4 downstream Tigris plume-width transects (PRD P6 F4)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pytest

from tpw.db import (
    Feature,
    Scene,
    create_db_engine,
    make_session_factory,
    upgrade_database,
)
from tpw.process.plume_width import (
    PLUME_WIDTH_FEATURE_VERSION,
    PlumeWidthResult,
    build_downstream_transects,
    compute_plume_width,
    persist_plume_width_results,
    sample_transect_pixels,
)


def _make_straight_river_raster(
    *,
    up_br: float = 1000.0,
    dn_clean_br: float = 980.0,
    plume_br: float = 550.0,
    plume_cols_from_east: int = 0,
    river_width_px: int = 12,
) -> tuple[
    np.ndarray,
    np.ndarray,
    np.ndarray,
    np.ndarray,
    list[tuple[tuple[int, int], tuple[int, int]]],
]:
    """Create a synthetic 80x60 raster with a vertical downstream river (cols 20..20+W).

    East (Diyala-side) bank is the right side (higher column index).
    """
    shape = (80, 60)
    green = np.full(shape, 1200.0, dtype=np.float32)
    red = np.full(shape, 1200.0, dtype=np.float32)

    up_mask = np.zeros(shape, dtype=bool)
    dn_mask = np.zeros(shape, dtype=bool)

    up_mask[5:20, 20 : 20 + river_width_px] = True
    dn_mask[30:70, 20 : 20 + river_width_px] = True

    green[up_mask] = up_br
    red[up_mask] = up_br

    green[dn_mask] = dn_clean_br
    red[dn_mask] = dn_clean_br

    if plume_cols_from_east > 0:
        c_end = 20 + river_width_px
        c_start = max(20, c_end - plume_cols_from_east)
        green[30:70, c_start:c_end] = plume_br
        red[30:70, c_start:c_end] = plume_br

    transects = [((r, 16), (r, 20 + river_width_px + 4)) for r in range(34, 68, 4)]
    return green, red, up_mask, dn_mask, transects


def test_sample_transect_pixels_returns_ordered_unique_coordinates() -> None:
    pts = sample_transect_pixels((10, 5), (10, 15), shape=(30, 30))
    assert pts[0] == (10, 5)
    assert pts[-1] == (10, 15)
    assert len(pts) == 11
    assert len(set(pts)) == len(pts)

    diag = sample_transect_pixels((0, 0), (10, 10), shape=(30, 30))
    assert diag[0] == (0, 0)
    assert diag[-1] == (10, 10)
    assert all(0 <= r < 30 and 0 <= c < 30 for r, c in diag)


def test_compute_plume_width_normal_river_returns_zero() -> None:
    g, r, up_m, dn_m, transects = _make_straight_river_raster(
        up_br=1000.0, dn_clean_br=980.0, plume_cols_from_east=0, river_width_px=12
    )
    res = compute_plume_width(g, r, up_m, dn_m, transects=transects)
    assert isinstance(res, PlumeWidthResult)
    assert res.valid is True
    assert res.plume_width_fraction == 0.0
    assert res.contiguous_width_fraction == 0.0
    assert res.valid_transects == len(transects)


def test_compute_plume_width_narrow_bank_ribbon_vs_wide_plume() -> None:
    # Narrow case: dark ribbon occupies 3 of 12 water columns (25%) along east bank
    g_nar, r_nar, up_m, dn_m, transects = _make_straight_river_raster(
        up_br=1200.0, dn_clean_br=1180.0, plume_br=600.0, plume_cols_from_east=3, river_width_px=12
    )
    res_narrow = compute_plume_width(g_nar, r_nar, up_m, dn_m, transects=transects)

    # Wide case: dark plume occupies 10 of 12 water columns (83.3%) across river
    g_wide, r_wide, up_m2, dn_m2, transects2 = _make_straight_river_raster(
        up_br=1200.0, dn_clean_br=1180.0, plume_br=600.0, plume_cols_from_east=10, river_width_px=12
    )
    res_wide = compute_plume_width(g_wide, r_wide, up_m2, dn_m2, transects=transects2)

    assert res_narrow.valid is True
    assert res_narrow.plume_width_fraction == pytest.approx(0.25, abs=0.02)
    assert res_narrow.contiguous_width_fraction == pytest.approx(0.25, abs=0.02)
    assert res_narrow.west_half_dark_fraction == 0.0
    assert res_narrow.east_half_dark_fraction == pytest.approx(0.50, abs=0.02)

    assert res_wide.valid is True
    assert res_wide.plume_width_fraction == pytest.approx(10 / 12, abs=0.02)
    assert res_wide.contiguous_width_fraction == pytest.approx(10 / 12, abs=0.02)
    assert res_wide.west_half_dark_fraction is not None and res_wide.west_half_dark_fraction >= 0.65
    assert res_wide.east_half_dark_fraction == pytest.approx(1.0, abs=0.02)
    assert res_wide.plume_width_fraction > res_narrow.plume_width_fraction + 0.50


def test_compute_plume_width_skips_cloud_masked_transects_and_handles_insufficient_valid() -> None:
    g, r, up_m, dn_m, transects = _make_straight_river_raster(
        up_br=1000.0, dn_clean_br=980.0, plume_br=500.0, plume_cols_from_east=9, river_width_px=12
    )
    # Mask out first 4 transects (simulating SCL clouds covering half the reach)
    dn_m[30:48, :] = False
    res_partial = compute_plume_width(g, r, up_m, dn_m, transects=transects, min_valid_transects=3)
    assert res_partial.valid is True
    assert res_partial.valid_transects < len(transects)
    assert res_partial.plume_width_fraction == pytest.approx(0.75, abs=0.02)

    # Mask out almost all downstream water -> fails min_valid_transects
    dn_m[:, :] = False
    res_empty = compute_plume_width(g, r, up_m, dn_m, transects=transects, min_valid_transects=3)
    assert res_empty.valid is False
    assert res_empty.plume_width_fraction is None
    assert res_empty.valid_transects == 0


def test_build_downstream_transects_lie_within_grid_and_ordered_downstream() -> None:
    transects = build_downstream_transects(n_transects=10)
    assert len(transects) == 10
    for (r0, c0), (r1, c1) in transects:
        assert 210 <= r0 < 298 and 210 <= r1 < 298
        assert 10 <= c0 < 120 and 10 <= c1 < 120
        # Start is NW (smaller col) and end is SE (larger col)
        assert c1 > c0


def test_persist_plume_width_results_is_idempotent(tmp_path: Path) -> None:
    g, r, up_m, dn_m, transects = _make_straight_river_raster(
        up_br=1200.0, dn_clean_br=1180.0, plume_br=600.0, plume_cols_from_east=10, river_width_px=12
    )
    res = compute_plume_width(g, r, up_m, dn_m, transects=transects)

    db_url = f"sqlite:///{tmp_path / 'pw.db'}"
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
                )
            )
            session.commit()

            c1 = persist_plume_width_results(session, {"S2C_38SMB_20260405_0_L2A": res})
            c2 = persist_plume_width_results(session, {"S2C_38SMB_20260405_0_L2A": res})
            assert c1 == 1 and c2 == 1
            feat = session.get(Feature, ("S2C_38SMB_20260405_0_L2A", PLUME_WIDTH_FEATURE_VERSION))
            assert feat is not None
            assert feat.values["plume_width_fraction"] == pytest.approx(10 / 12, abs=0.02)
            assert feat.values["east_half_dark_fraction"] == pytest.approx(1.0, abs=0.02)
    finally:
        engine.dispose()
