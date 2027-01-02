"""Offline unit tests for T2.3 sunglint correction methods (Hedley SWIR/NIR & SWIR subtraction)."""

from __future__ import annotations

import numpy as np
import pytest

from tpw.process.glint import (
    GlintCorrectionResult,
    apply_hedley_deglint,
    apply_swir_direct_deglint,
    compute_deglinted_contrast,
)


def _make_glint_fixture(
    *,
    up_true_vis: float,
    dn_true_vis: float,
    up_glint: float,
    dn_glint: float,
    swir_floor: float = 80.0,
    glint_vis_per_swir: float = 1.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Build synthetic 60x60 water scene with controlled true reflectance and specular sunglint."""
    shape = (60, 60)
    up_mask = np.zeros(shape, dtype=bool)
    dn_mask = np.zeros(shape, dtype=bool)
    up_mask[10:20, 5:45] = True  # 400 px
    dn_mask[35:45, 5:45] = True  # 400 px

    rng = np.random.default_rng(42)
    green = np.full(shape, 1200.0, dtype=np.float32)
    red = np.full(shape, 1200.0, dtype=np.float32)
    nir = np.full(shape, 2500.0, dtype=np.float32)
    swir16 = np.full(shape, 2000.0, dtype=np.float32)

    # Spatially varying specular glint gradient across water pixels so OLS slope is identifiable
    up_g_var = up_glint * (0.7 + 0.6 * rng.random(int(up_mask.sum()))).astype(np.float32)
    dn_g_var = dn_glint * (0.7 + 0.6 * rng.random(int(dn_mask.sum()))).astype(np.float32)

    swir16[up_mask] = swir_floor + up_g_var
    swir16[dn_mask] = swir_floor + dn_g_var

    green[up_mask] = up_true_vis + glint_vis_per_swir * up_g_var
    red[up_mask] = up_true_vis + glint_vis_per_swir * up_g_var
    nir[up_mask] = 200.0 + glint_vis_per_swir * up_g_var

    green[dn_mask] = dn_true_vis + glint_vis_per_swir * dn_g_var
    red[dn_mask] = dn_true_vis + glint_vis_per_swir * dn_g_var
    nir[dn_mask] = 200.0 + glint_vis_per_swir * dn_g_var

    return green, red, nir, swir16, up_mask, dn_mask


def test_swir_direct_deglint_removes_asymmetric_upstream_glint_false_alarm() -> None:
    # True river is normal (up=500, dn=490 -> ratio=0.98), but UP has +1000 specular glint
    # and DN has only +100 glint -> raw ratio = 590/1500 = 0.393 (huge false alarm!).
    g, r, n, swir, up_m, dn_m = _make_glint_fixture(
        up_true_vis=500.0, dn_true_vis=490.0, up_glint=1000.0, dn_glint=100.0, swir_floor=80.0
    )
    raw = compute_deglinted_contrast(g, r, n, swir, up_m, dn_m, method="none")
    fixed = compute_deglinted_contrast(g, r, n, swir, up_m, dn_m, method="swir_floor")

    assert isinstance(fixed, GlintCorrectionResult)
    assert raw.dn_over_up is not None and raw.dn_over_up < 0.50
    assert raw.b0_rule_alert is True
    # After SWIR deglinting, ratio recovers close to true ~0.98 and false alert disappears
    assert fixed.dn_over_up is not None and 0.90 <= fixed.dn_over_up <= 1.05
    assert fixed.b0_rule_alert is False


def test_hedley_swir_deglint_preserves_turbid_flood_dark_plume_alert() -> None:
    # True event like April 2026: bright muddy UP (2000) with low SWIR (100),
    # dark plume DN (1200) with low SWIR (100) -> true dn/up = 0.60, MUST stay ALERT!
    g, r, n, swir, up_m, dn_m = _make_glint_fixture(
        up_true_vis=2000.0, dn_true_vis=1200.0, up_glint=20.0, dn_glint=20.0, swir_floor=100.0
    )
    res_hedley = compute_deglinted_contrast(g, r, n, swir, up_m, dn_m, method="hedley_swir")
    res_direct = compute_deglinted_contrast(g, r, n, swir, up_m, dn_m, method="swir_floor")

    assert res_hedley.dn_over_up is not None and 0.55 <= res_hedley.dn_over_up <= 0.65
    assert res_hedley.b0_rule_alert is True
    assert res_direct.dn_over_up is not None and 0.55 <= res_direct.dn_over_up <= 0.65
    assert res_direct.b0_rule_alert is True


def test_hedley_swir_estimates_slope_and_removes_glint_with_non_unit_gain() -> None:
    # Glint reflects 1.4x stronger in visible than SWIR16 -> Hedley OLS recovers slope ~1.4
    g, r, n, swir, up_m, dn_m = _make_glint_fixture(
        up_true_vis=500.0,
        dn_true_vis=495.0,
        up_glint=800.0,
        dn_glint=50.0,
        swir_floor=90.0,
        glint_vis_per_swir=1.4,
    )
    g_corr, slope_g, ref_swir = apply_hedley_deglint(g, swir, up_m | dn_m)
    assert 1.25 <= slope_g <= 1.55
    assert ref_swir >= 90.0
    assert float(np.median(g_corr[up_m])) == pytest.approx(500.0, abs=60.0)

    res = compute_deglinted_contrast(g, r, n, swir, up_m, dn_m, method="hedley_swir")
    assert res.dn_over_up is not None and 0.90 <= res.dn_over_up <= 1.08
    assert res.b0_rule_alert is False


def test_hedley_clamps_negative_slope_and_handles_constant_reference() -> None:
    shape = (20, 20)
    mask = np.ones(shape, dtype=bool)
    vis = np.full(shape, 800.0, dtype=np.float32)
    ref_const = np.full(shape, 100.0, dtype=np.float32)

    corr, slope, ref_min = apply_hedley_deglint(vis, ref_const, mask)
    assert slope == 0.0
    assert ref_min == 100.0
    assert np.allclose(corr, vis)

    # Anti-correlated visible & SWIR (e.g. dark plume slightly higher SWIR): slope must clamp to 0
    ref_inc = np.linspace(50.0, 200.0, 400, dtype=np.float32).reshape(shape)
    vis_dec = 1000.0 - 2.0 * ref_inc
    corr2, slope2, _ = apply_hedley_deglint(vis_dec, ref_inc, mask)
    assert slope2 == 0.0
    assert np.allclose(corr2, vis_dec)


def test_swir_direct_deglint_never_returns_negative_reflectance() -> None:
    vis = np.array([[200.0, 500.0]], dtype=np.float32)
    swir = np.array([[400.0, 100.0]], dtype=np.float32)
    mask = np.array([[True, True]], dtype=bool)
    out = apply_swir_direct_deglint(vis, swir, mask, subtract_floor=False)
    assert float(out[0, 0]) == 0.0
    assert float(out[0, 1]) == 400.0


def test_invalid_glint_method_raises_value_error() -> None:
    g, r, n, swir, up_m, dn_m = _make_glint_fixture(
        up_true_vis=500.0, dn_true_vis=500.0, up_glint=0.0, dn_glint=0.0
    )
    with pytest.raises(ValueError, match="Unsupported glint method"):
        compute_deglinted_contrast(g, r, n, swir, up_m, dn_m, method="bogus")


def test_asymmetric_swir_gate_rejects_extreme_glint_but_keeps_uniform_haze_plume() -> None:
    # Extreme directional sunglint on UP only (delta_swir ~ +800) -> rejected cleanly
    g_gl, r_gl, n_gl, sw_gl, up_m, dn_m = _make_glint_fixture(
        up_true_vis=500.0, dn_true_vis=490.0, up_glint=850.0, dn_glint=50.0, swir_floor=100.0
    )
    res_gl = compute_deglinted_contrast(
        g_gl, r_gl, n_gl, sw_gl, up_m, dn_m, method="hedley_swir", max_delta_swir=300.0
    )
    assert res_gl.valid is False
    assert res_gl.reject_reason == "SKIP_GLINT_ASYMMETRIC"
    assert res_gl.b0_rule_alert is False

    # Uniform atmospheric haze over BOTH UP and DN (high SWIR ~1340 on both, delta_swir ~ 0)
    # with real turbid-vs-plume contrast (like 2026-04-05) -> kept VALID and ALERT!
    g_hz, r_hz, n_hz, sw_hz, up_m2, dn_m2 = _make_glint_fixture(
        up_true_vis=2100.0, dn_true_vis=1150.0, up_glint=10.0, dn_glint=10.0, swir_floor=1340.0
    )
    res_hz = compute_deglinted_contrast(
        g_hz, r_hz, n_hz, sw_hz, up_m2, dn_m2, method="hedley_swir", max_delta_swir=300.0
    )
    assert res_hz.valid is True
    assert res_hz.reject_reason is None
    assert res_hz.b0_rule_alert is True
    assert res_hz.delta_swir is not None and abs(res_hz.delta_swir) < 50.0
