"""Contract, anti-leakage, preview-isolation, and OpenAPI tests for `/api/v1` (T3.2)."""

from __future__ import annotations

import io
import json
import math
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from tpw.api import services as api_services
from tpw.api.app import create_app
from tpw.api.preview import PreviewCacheService, PreviewFetchError
from tpw.config import (
    ACTIVE_MODEL_RUN_ID,
    ADOPTED_ADVISORY_HEADING_AR,
    CHECK_NOW_MIN_PLUME_WIDTH,
    CONFLUENCE_BBOX,
    CORS_EXPOSED_HEADERS,
    DOWNSTREAM_WATER_POLYGON_WGS84,
    NORMAL_NON_SAFETY_NOTE_AR,
    PREVIEW_OUT_SHAPE,
    RAIN_TRIGGER_THRESHOLD_MM,
    UPSTREAM_WATER_POLYGON_WGS84,
)
from tpw.db import (
    Feature,
    Label,
    ModelRun,
    RainDay,
    Scene,
    create_db_engine,
    make_session_factory,
    upgrade_database,
)
from tpw.db.precompute import precompute_all
from tpw.process.features import FEATURE_VERSION_F3
from tpw.rules.eta import ETA_EXPIRED_AR


def _make_f3_values(
    *,
    acquired_date: date,
    valid: bool = True,
    reject_reason: str | None = None,
    dn_over_up: float = 0.98,
    ndti_shift: float = 0.01,
    plume_width_fraction: float | None = 0.08,
    orbit: str = "R135",
    platform: str = "sentinel-2b",
    rain_sum_17d: float = 10.0,
    rain_sum_30d: float = 15.0,
    b1_rain_alert: bool = False,
) -> dict[str, Any]:
    month = acquired_date.month
    doy = acquired_date.timetuple().tm_yday
    rad = 2.0 * math.pi * (month - 1) / 12.0
    darkening_pct = (1.0 - dn_over_up) * 100.0 if valid else None
    return {
        "acquired_date": acquired_date.isoformat(),
        "valid": valid,
        "reject_reason": reject_reason,
        "up_px": 700 if valid else 0,
        "dn_px": 750 if valid else 0,
        "aoi_scl_invalid_frac": 0.01 if valid else 0.70,
        "dn_reach_shadow_frac": 0.01 if valid else 0.05,
        "up_br": 1400.0 if valid else None,
        "dn_br": 1400.0 * dn_over_up if valid else None,
        "dn_over_up": dn_over_up if valid else None,
        "darkening_pct": darkening_pct,
        "rz_dark": round((0.985 - dn_over_up) / 0.105, 4) if valid else None,
        "b0_prep_alert": bool(valid and dn_over_up < 0.80),
        "up_swir_med": 300.0 if valid else None,
        "dn_swir_med": 305.0 if valid else None,
        "delta_swir": 5.0 if valid else None,
        "up_ndti": 0.05 if valid else None,
        "dn_ndti": (0.05 + ndti_shift) if valid else None,
        "ndti_shift": ndti_shift if valid else None,
        "plume_width_fraction": plume_width_fraction if valid else None,
        "plume_width_mean": plume_width_fraction if valid else None,
        "plume_width_p75": plume_width_fraction if valid else None,
        "contiguous_width_fraction": plume_width_fraction if valid else None,
        "west_half_dark_fraction": plume_width_fraction if valid else None,
        "east_half_dark_fraction": plume_width_fraction if valid else None,
        "east_bank_width_fraction": plume_width_fraction if valid else None,
        "median_transect_water_px": 18.0 if valid else None,
        "month": month,
        "day_of_year": doy,
        "month_sin": round(math.sin(rad), 6),
        "month_cos": round(math.cos(rad), 6),
        "platform": platform,
        "orbit": orbit,
        "is_orbit_r135": 1 if orbit == "R135" else 0,
        "cloud_pct": 1.0 if valid else 85.0,
        "rain_sum_7d": 5.0,
        "rain_sum_17d": rain_sum_17d,
        "rain_sum_30d": rain_sum_30d,
        "rain_peak_17d_in_prior_14d": rain_sum_17d,
        "b1_rain_alert": b1_rain_alert,
    }


def _seed_synthetic_db(db_url: str) -> None:
    """Create a rich, fast, fully deterministic synthetic SQLite fixture for API tests."""
    upgrade_database(db_url)
    engine = create_db_engine(db_url)
    session_factory = make_session_factory(engine)

    with session_factory() as session:
        session.add(
            ModelRun(
                id=ACTIVE_MODEL_RUN_ID,
                params={"algorithm": "IsolationForest", "name": "M1"},
                train_range="2024-01-01..2026-04-30 (test fixture)",
            )
        )

        # 36 normal historical training scenes across 2024-2025 so M1 fits stably
        rng = np.random.default_rng(42)
        base_start = date(2024, 1, 5)
        for idx in range(36):
            d = base_start + timedelta(days=idx * 18)
            sid = f"S2B_38SMB_{d.strftime('%Y%m%d')}_0_L2A"
            ratio = float(np.clip(0.98 + rng.normal(0.0, 0.025), 0.90, 1.05))
            ndti = float(np.clip(0.01 + rng.normal(0.0, 0.01), -0.02, 0.04))
            orbit = "R135" if idx % 2 == 0 else "R092"
            session.add(
                Scene(
                    id=sid,
                    acquired_at=datetime(d.year, d.month, d.day, 8, 0, tzinfo=UTC),
                    platform="sentinel-2b",
                    cloud=2.0,
                    valid=True,
                    reject_reason=None,
                    orbit=orbit,
                    assets_json={
                        "red": f"https://example.test/{sid}/B04.tif",
                        "green": f"https://example.test/{sid}/B03.tif",
                        "blue": f"https://example.test/{sid}/B02.tif",
                    },
                )
            )
            session.flush()
            session.add(
                Feature(
                    scene_id=sid,
                    version=FEATURE_VERSION_F3,
                    values=_make_f3_values(
                        acquired_date=d,
                        valid=True,
                        dn_over_up=ratio,
                        ndti_shift=ndti,
                        plume_width_fraction=0.05,
                        orbit=orbit,
                    ),
                )
            )

        # One legacy requester-pays .jp2 ERR scene (simulating 2018 historical ERR rows)
        jp2_id = "S2B_38SMB_20180320_1_L2A"
        session.add(
            Scene(
                id=jp2_id,
                acquired_at=datetime(2018, 3, 20, 7, 56, tzinfo=UTC),
                platform="sentinel-2b",
                cloud=0.5,
                valid=False,
                reject_reason="ERR: requester pays .jp2",
                orbit="R135",
                assets_json={
                    "red": "s3://sentinel-s2-l2a/tiles/B04.jp2",
                    "green": "s3://sentinel-s2-l2a/tiles/B03.jp2",
                    "blue": "s3://sentinel-s2-l2a/tiles/B02.jp2",
                },
            )
        )
        session.flush()
        session.add(
            Feature(
                scene_id=jp2_id,
                version=FEATURE_VERSION_F3,
                values=_make_f3_values(
                    acquired_date=date(2018, 3, 20),
                    valid=False,
                    reject_reason="ERR: requester pays .jp2",
                ),
            )
        )

        # Pre-April valid normal scene (2026-03-28)
        pre_apr_id = "S2A_38SMB_20260328_0_L2A"
        session.add(
            Scene(
                id=pre_apr_id,
                acquired_at=datetime(2026, 3, 28, 7, 50, tzinfo=UTC),
                platform="sentinel-2a",
                cloud=1.5,
                valid=True,
                reject_reason=None,
                orbit="R135",
                assets_json={
                    "red": f"https://example.test/{pre_apr_id}/B04.tif",
                    "green": f"https://example.test/{pre_apr_id}/B03.tif",
                    "blue": f"https://example.test/{pre_apr_id}/B02.tif",
                },
            )
        )
        session.flush()
        session.add(
            Feature(
                scene_id=pre_apr_id,
                version=FEATURE_VERSION_F3,
                values=_make_f3_values(
                    acquired_date=date(2026, 3, 28),
                    valid=True,
                    dn_over_up=0.97,
                    ndti_shift=0.01,
                    plume_width_fraction=0.04,
                ),
            )
        )

        # April 2026 key scenes:
        # 2026-04-05: strong wide dark plume -> CHECK_NOW
        # 2026-04-07: strong wide dark plume -> CHECK_NOW
        # 2026-04-12: scene.valid=True (legacy B0), BUT f3_v1 valid=False (SKIP_CLOUD_SCL)
        # 2026-04-17: normal clear scene -> NORMAL (once rain subsides)
        # 2026-04-29: no overpass for 12 days -> STALE (and 2026-04-30 rejected glint while stale)
        apr_specs: list[tuple[str, date, bool, bool, str | None, float, float, float | None]] = [
            ("S2C_38SMB_20260405_0_L2A", date(2026, 4, 5), True, True, None, 0.56, 0.22, 0.93),
            ("S2B_38SMB_20260407_1_L2A", date(2026, 4, 7), True, True, None, 0.60, 0.18, 0.79),
            (
                "S2C_38SMB_20260412_0_L2A",
                date(2026, 4, 12),
                True,  # legacy B0 scene.valid=True to verify API trusts f3_v1!
                False,
                "SKIP_CLOUD_SCL",
                0.95,
                0.01,
                None,
            ),
            ("S2B_38SMB_20260417_0_L2A", date(2026, 4, 17), True, True, None, 0.96, 0.01, 0.20),
            (
                "S2B_38SMB_20260430_0_L2A",
                date(2026, 4, 30),
                True,  # legacy B0 scene.valid=True
                False,
                "SKIP_GLINT_ASYMMETRIC",
                0.90,
                0.01,
                None,
            ),
        ]
        for sid, d, legacy_valid, f3_valid, rej, ratio, ndti, pw in apr_specs:
            session.add(
                Scene(
                    id=sid,
                    acquired_at=datetime(d.year, d.month, d.day, 8, 0, tzinfo=UTC),
                    platform="sentinel-2c",
                    cloud=2.0 if f3_valid else 70.0,
                    valid=legacy_valid,
                    reject_reason=None,
                    orbit="R135",
                    assets_json={
                        "red": f"https://example.test/{sid}/B04.tif",
                        "green": f"https://example.test/{sid}/B03.tif",
                        "blue": f"https://example.test/{sid}/B02.tif",
                    },
                )
            )
            session.flush()
            session.add(
                Feature(
                    scene_id=sid,
                    version=FEATURE_VERSION_F3,
                    values=_make_f3_values(
                        acquired_date=d,
                        valid=f3_valid,
                        reject_reason=rej,
                        dn_over_up=ratio,
                        ndti_shift=ndti,
                        plume_width_fraction=pw,
                    ),
                )
            )

        # Daily rainfall from 2026-03-01..2026-04-30:
        # Heavy storm on 2026-03-22 (130 mm) -> active B1 flag from Mar 22 through Apr 20.
        # 17d sum stays >= 100 through Apr 7, then 14d lookback holds through Apr 20; Apr 21+ off.
        cur = date(2026, 3, 1)
        while cur <= date(2026, 4, 30):
            mm = 130.0 if cur == date(2026, 3, 22) else 0.5
            session.add(RainDay(date=cur, mm=mm, source="era5_archive"))
            cur += timedelta(days=1)

        session.commit()
    engine.dispose()


def _fake_native_rgb_fetcher(
    assets: dict[str, str],
    *,
    bbox: tuple[float, float, float, float],
    out_shape: tuple[int, int],
    timeout_seconds: float,
    max_retries: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    del assets, bbox, timeout_seconds, max_retries
    h, w = out_shape
    red = np.full((h, w), 1400.0, dtype=np.float32)
    green = np.full((h, w), 1600.0, dtype=np.float32)
    blue = np.full((h, w), 1100.0, dtype=np.float32)
    return red, green, blue


def test_health_endpoint_reports_db_counts_and_freshness(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'tpw.db'}"
    _seed_synthetic_db(db_url)
    app = create_app(
        database_url=db_url,
        preview_cache_dir=tmp_path / "preview_cache",
        today_fn=lambda: date(2026, 4, 17),
        rgb_fetcher=_fake_native_rgb_fetcher,
    )
    client = TestClient(app)

    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["database_ok"] is True
    assert body["scene_count"] == 43  # 36 + 1 jp2 + 1 pre-apr + 5 apr
    assert body["valid_scene_count"] == 40  # excludes jp2, Apr 12, Apr 30 via f3_v1
    assert body["rain_day_count"] == 61
    assert body["active_model_run_id"] == ACTIVE_MODEL_RUN_ID
    assert body["latest_rain_date"] == "2026-04-30"
    acq_ts = body["latest_scene_acquired_at"]
    assert acq_ts.endswith("Z") or acq_ts.endswith("+00:00")
    assert body["preview_cache_count"] == 0


def test_status_empty_db_returns_stale_never_normal(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'empty.db'}"
    upgrade_database(db_url)
    app = create_app(
        database_url=db_url,
        preview_cache_dir=tmp_path / "preview_cache",
        today_fn=lambda: date(2026, 4, 21),
        rgb_fetcher=_fake_native_rgb_fetcher,
    )
    client = TestClient(app)

    resp = client.get("/api/v1/status")
    assert resp.status_code == 200
    body = resp.json()
    assert body["mode"] == "live"
    assert body["state"] == "STALE"
    assert body["is_stale"] is True
    assert body["is_safe_claim"] is False
    assert body["non_safety_note_ar"] is None
    assert body["latest_valid_scene_id"] is None
    assert "NO_VALID_IMAGE_EVER" in body["reasons"]
    assert body["rain_data_available"] is False
    assert body["rain_sum_17d_mm"] is None
    assert body["rain_peak_17d_in_prior_14d_mm"] is None
    assert body["rain_status"]["data_unavailable_reason"] == "NO_RAIN_DATA"
    assert body["eta"] is None
    assert body["advisory_heading_ar"] == ADOPTED_ADVISORY_HEADING_AR
    assert "لا يتنبأ بنفوق الأسماك" in body["advisory"]["disclaimer_ar"]


def test_status_all_operational_states_and_safeguards(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'tpw.db'}"
    _seed_synthetic_db(db_url)
    current_day = {"d": date(2026, 4, 1)}

    app = create_app(
        database_url=db_url,
        preview_cache_dir=tmp_path / "preview_cache",
        today_fn=lambda: current_day["d"],
        rgb_fetcher=_fake_native_rgb_fetcher,
    )
    client = TestClient(app)

    # 1. WATCH (fresh image 2026-03-28, age 4d, active Hamrin rain >= 100 mm)
    r_watch = client.get("/api/v1/status")
    assert r_watch.status_code == 200
    b_watch = r_watch.json()
    assert b_watch["state"] == "WATCH"
    assert b_watch["is_stale"] is False
    assert b_watch["rain_flag_active"] is True
    assert b_watch["rain_data_available"] is True
    assert b_watch["eta"] is None
    assert b_watch["non_safety_note_ar"] is None

    # 2. WATCH + STALE (2026-04-04: latest valid 2026-03-28 is 7d old, rain still active)
    current_day["d"] = date(2026, 4, 4)
    b_ws = client.get("/api/v1/status").json()
    assert b_ws["state"] == "WATCH"
    assert b_ws["is_stale"] is True
    assert b_ws["plume_width_fraction"] is None
    assert "IMAGE_STALE_DURING_WATCH" in b_ws["reasons"]

    # 3. CHECK_NOW same-day (2026-04-05) -> active non-expired ETA windows
    current_day["d"] = date(2026, 4, 5)
    b_cn = client.get("/api/v1/status").json()
    assert b_cn["state"] == "CHECK_NOW"
    assert b_cn["is_anomalous"] is True
    assert b_cn["is_wide"] is True
    assert b_cn["plume_width_fraction"] == pytest.approx(0.93)
    assert b_cn["plume_width_threshold"] == CHECK_NOW_MIN_PLUME_WIDTH
    assert b_cn["non_safety_note_ar"] is None
    assert b_cn["eta"] is not None
    assert b_cn["eta"]["all_expired"] is False
    assert len(b_cn["eta"]["stations"]) == 5
    assert b_cn["advisory_heading_ar"] == ADOPTED_ADVISORY_HEADING_AR

    # 4. CHECK_NOW carried with same-day rejected pass & all ETA windows expired (2026-04-12)
    current_day["d"] = date(2026, 4, 12)
    b_cn_exp = client.get("/api/v1/status").json()
    assert b_cn_exp["state"] == "CHECK_NOW"
    assert b_cn_exp["latest_valid_scene_id"] == "S2B_38SMB_20260407_1_L2A"
    assert b_cn_exp["latest_attempted_scene_id"] == "S2C_38SMB_20260412_0_L2A"
    assert b_cn_exp["latest_attempted_reject_reason"] == "SKIP_CLOUD_SCL"
    assert b_cn_exp["latest_attempted_reject_reason_ar"] == "غيوم تغطي ممر النهر"
    assert b_cn_exp["eta"]["all_expired"] is True
    assert b_cn_exp["eta"]["stations"] == []
    assert b_cn_exp["eta"]["expired_notice_ar"] == ETA_EXPIRED_AR
    assert ETA_EXPIRED_AR in b_cn_exp["advisory"]["eta_summary_ar"]

    # 5. NORMAL (2026-04-21: valid 2026-04-17 age 4d, rain flag inactive)
    current_day["d"] = date(2026, 4, 21)
    b_norm = client.get("/api/v1/status").json()
    assert b_norm["state"] == "NORMAL"
    assert b_norm["is_safe_claim"] is False
    assert b_norm["non_safety_note_ar"] == NORMAL_NON_SAFETY_NOTE_AR
    assert b_norm["eta"] is None
    assert "دون عتبة الترقّب" in b_norm["advisory"]["reason_ar"]

    # 6. STALE (2026-04-26: latest valid 2026-04-17 is 9d old, rain flag inactive)
    current_day["d"] = date(2026, 4, 26)
    b_stale = client.get("/api/v1/status").json()
    assert b_stale["state"] == "STALE"
    assert b_stale["is_stale"] is True
    assert b_stale["plume_width_fraction"] is None
    assert "NO_VALID_IMAGE_7D" in b_stale["reasons"]

    # 7. NORMAL with outdated rain (3d old: 14/17 valid -> RAIN_DATA_OUTDATED)
    engine = create_db_engine(db_url)
    sf = make_session_factory(engine)
    with sf() as s:
        s.query(RainDay).filter(RainDay.date >= date(2026, 4, 19)).delete()
        s.commit()
    engine.dispose()

    current_day["d"] = date(2026, 4, 21)
    b_norain = client.get("/api/v1/status").json()
    assert b_norain["state"] == "NORMAL"
    assert b_norain["rain_data_available"] is False
    assert b_norain["rain_sum_17d_mm"] is None
    assert b_norain["rain_peak_17d_in_prior_14d_mm"] is None
    assert b_norain["rain_status"]["data_unavailable_reason"] == "RAIN_DATA_OUTDATED"
    assert "دون عتبة الترقّب" not in b_norain["advisory"]["reason_ar"]

    # 8. Outdated AND <80% trailing window (4d missing: 13/17 valid) -> OUTDATED_AND_MISSING
    engine = create_db_engine(db_url)
    sf = make_session_factory(engine)
    with sf() as s:
        s.query(RainDay).filter(RainDay.date >= date(2026, 4, 18)).delete()
        s.commit()
    engine.dispose()

    b_norain2 = client.get("/api/v1/status").json()
    assert b_norain2["rain_data_available"] is False
    assert b_norain2["rain_status"]["data_unavailable_reason"] == "RAIN_DATA_OUTDATED_AND_MISSING"

    # 9. Sticky-active WATCH with outdated/missing rain preserves WATCH & recorded peak (ADR-013)
    engine = create_db_engine(db_url)
    sf = make_session_factory(engine)
    with sf() as s:
        s.query(RainDay).filter(RainDay.date >= date(2026, 3, 25)).delete()
        s.commit()
    engine.dispose()

    current_day["d"] = date(2026, 4, 1)
    b_sticky = client.get("/api/v1/status").json()
    assert b_sticky["state"] == "WATCH"
    assert b_sticky["rain_flag_active"] is True
    assert b_sticky["rain_data_available"] is False
    assert b_sticky["rain_peak_17d_in_prior_14d_mm"] >= 130.0
    assert b_sticky["rain_status"]["peak_17d_in_prior_14d_mm"] >= 130.0

    # 10. Structured 422 validation error carries Arabic message_ar
    r_val = client.get("/api/v1/observations?limit=0")
    assert r_val.status_code == 422
    assert r_val.json()["error_code"] == "VALIDATION_ERROR"
    assert r_val.json()["message_ar"]


def test_observations_list_filtering_detail_and_404_errors(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'tpw.db'}"
    _seed_synthetic_db(db_url)
    app = create_app(
        database_url=db_url,
        preview_cache_dir=tmp_path / "preview_cache",
        today_fn=lambda: date(2026, 4, 30),
        rgb_fetcher=_fake_native_rgb_fetcher,
    )
    client = TestClient(app)

    # Filter April 2026 rejected scenes (must use f3_v1 validity, NOT legacy scene.valid)
    r_rej = client.get("/api/v1/observations?from=2026-04-01&to=2026-04-30&valid=false")
    assert r_rej.status_code == 200
    b_rej = r_rej.json()
    assert b_rej["total"] == 2
    assert [it["scene_id"] for it in b_rej["items"]] == [
        "S2B_38SMB_20260430_0_L2A",
        "S2C_38SMB_20260412_0_L2A",
    ]
    assert b_rej["items"][0]["reject_reason"] == "SKIP_GLINT_ASYMMETRIC"
    assert b_rej["items"][0]["reject_reason_ar"] == "انعكاس شمس غير متماثل على سطح المياه"
    assert b_rej["items"][1]["reject_reason"] == "SKIP_CLOUD_SCL"
    assert b_rej["items"][1]["reject_reason_ar"] == "غيوم تغطي ممر النهر"

    # Limit pagination & newest-first order
    r_lim = client.get("/api/v1/observations?from=2026-04-01&to=2026-04-30&limit=2")
    assert r_lim.status_code == 200
    assert r_lim.json()["total"] == 5
    assert len(r_lim.json()["items"]) == 2

    # Empty date window returns 200 with empty list
    r_empty = client.get("/api/v1/observations?from=2020-01-01&to=2020-01-31")
    assert r_empty.status_code == 200
    assert r_empty.json()["items"] == []
    assert r_empty.json()["total"] == 0

    # Invalid date range (from > to) -> structured 422 JSON with message_ar
    r_bad = client.get("/api/v1/observations?from=2026-04-30&to=2026-04-01")
    assert r_bad.status_code == 422
    assert r_bad.json()["error_code"] == "INVALID_DATE_RANGE"
    assert r_bad.json()["message_ar"]

    # Observation detail
    r_det = client.get("/api/v1/observations/S2C_38SMB_20260405_0_L2A")
    assert r_det.status_code == 200
    det = r_det.json()
    assert det["scene_id"] == "S2C_38SMB_20260405_0_L2A"
    assert det["valid"] is True
    assert det["feature_version"] == FEATURE_VERSION_F3
    assert det["features"]["plume_width_fraction"] == pytest.approx(0.93)
    assert det["model_run_id"] == ACTIVE_MODEL_RUN_ID
    assert det["preview"]["resolution_m"] == 10
    assert det["preview"]["band_composition"] == "true_color_rgb"
    assert det["preview"]["bounds_wgs84"] == list(CONFLUENCE_BBOX)
    assert det["preview"]["height_px"] == PREVIEW_OUT_SHAPE[0]
    assert det["preview"]["width_px"] == PREVIEW_OUT_SHAPE[1]
    assert det["preview"]["cached"] is False

    # Unknown observation -> structured 404 JSON with message_ar
    r_404 = client.get("/api/v1/observations/UNKNOWN_SCENE_999")
    assert r_404.status_code == 404
    err = r_404.json()
    assert err["error_code"] == "OBSERVATION_NOT_FOUND"
    assert err["message_ar"]


def test_preview_on_demand_native_10m_caching_isolation_and_errors(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'tpw.db'}"
    _seed_synthetic_db(db_url)
    preview_cache_dir = tmp_path / "preview_cache"

    # Sentinel-2 model cache sentinel file to prove preview rendering NEVER touches it
    model_cache_dir = tmp_path / "sentinel2_cache" / "S2C_38SMB_20260405_0_L2A"
    model_cache_dir.mkdir(parents=True)
    manifest_file = model_cache_dir / "manifest.json"
    manifest_original = json.dumps({"bands": ["green", "red", "nir", "scl", "swir16"]})
    manifest_file.write_text(manifest_original, encoding="utf-8")

    fetch_calls: list[str] = []

    def counting_fetcher(
        assets: dict[str, str],
        *,
        bbox: tuple[float, float, float, float],
        out_shape: tuple[int, int],
        timeout_seconds: float,
        max_retries: int,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        fetch_calls.append(assets["blue"])
        return _fake_native_rgb_fetcher(
            assets,
            bbox=bbox,
            out_shape=out_shape,
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
        )

    app = create_app(
        database_url=db_url,
        preview_cache_dir=preview_cache_dir,
        today_fn=lambda: date(2026, 4, 17),
        rgb_fetcher=counting_fetcher,
    )
    client = TestClient(app)
    sid = "S2C_38SMB_20260405_0_L2A"

    # 1. Inspecting detail or ?format=json MUST NOT download bands (strictly on-demand!)
    assert client.get(f"/api/v1/observations/{sid}").status_code == 200
    meta_before = client.get(f"/api/v1/observations/{sid}/preview?format=json")
    assert meta_before.status_code == 200
    assert meta_before.json()["cached"] is False
    assert meta_before.json()["resolution_m"] == 10
    assert meta_before.json()["band_composition"] == "true_color_rgb"
    assert len(fetch_calls) == 0

    # 2. First image view fetches native 10 m RGB once and caches PNG in preview_cache_dir
    r1 = client.get(f"/api/v1/observations/{sid}/preview")
    assert r1.status_code == 200
    assert r1.headers["content-type"] == "image/png"
    assert r1.headers["x-tpw-cache-status"] == "MISS"
    assert r1.headers["x-tpw-resolution-m"] == "10"
    assert r1.headers["x-tpw-band-composition"] == "true_color_rgb"
    assert r1.headers["x-tpw-bounds-wgs84"] == "44.475,33.19,44.54,33.255"
    assert len(fetch_calls) == 1

    img = Image.open(io.BytesIO(r1.content))
    assert img.mode == "RGB"
    assert img.size == (PREVIEW_OUT_SHAPE[1], PREVIEW_OUT_SHAPE[0])  # (width, height) = (609, 718)

    # 3. Second view is served from separate preview cache with ZERO network/fetcher calls
    r2 = client.get(f"/api/v1/observations/{sid}/preview")
    assert r2.status_code == 200
    assert r2.headers["x-tpw-cache-status"] == "HIT"
    assert r2.content == r1.content
    assert len(fetch_calls) == 1

    # 4. Separate cache isolation check: model cache untouched!
    assert list(model_cache_dir.iterdir()) == [manifest_file]
    assert manifest_file.read_text(encoding="utf-8") == manifest_original

    # 5. Ephemeral disk wipe recovery: clearing preview_cache_dir re-fetches cleanly on next view
    for cached_file in preview_cache_dir.glob("*.png"):
        cached_file.unlink()
    r3 = client.get(f"/api/v1/observations/{sid}/preview")
    assert r3.status_code == 200
    assert r3.headers["x-tpw-cache-status"] == "MISS"
    assert len(fetch_calls) == 2

    # 6. Historical .jp2 scene returns structured 404 PREVIEW_UNAVAILABLE
    r_jp2 = client.get("/api/v1/observations/S2B_38SMB_20180320_1_L2A/preview")
    assert r_jp2.status_code == 404
    assert r_jp2.json()["error_code"] == "PREVIEW_UNAVAILABLE"
    assert r_jp2.json()["message_ar"]

    # 7. Unknown scene returns structured 404 OBSERVATION_NOT_FOUND
    r_missing = client.get("/api/v1/observations/NO_SUCH_SCENE/preview")
    assert r_missing.status_code == 404
    assert r_missing.json()["error_code"] == "OBSERVATION_NOT_FOUND"

    # 8. Upstream network outage returns structured 503 PREVIEW_FETCH_FAILED
    def failing_fetcher(*args: Any, **kwargs: Any) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        raise PreviewFetchError("S3 timeout")

    app_down = create_app(
        database_url=db_url,
        preview_cache_dir=tmp_path / "preview_cache_empty",
        today_fn=lambda: date(2026, 4, 17),
        rgb_fetcher=failing_fetcher,
    )
    r_503 = TestClient(app_down).get(f"/api/v1/observations/{sid}/preview")
    assert r_503.status_code == 503
    assert r_503.json()["error_code"] == "PREVIEW_FETCH_FAILED"
    assert r_503.json()["message_ar"]


def test_river_geometry_returns_valid_geojson_with_no_plume_outline(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'tpw.db'}"
    upgrade_database(db_url)
    app = create_app(database_url=db_url, preview_cache_dir=tmp_path / "preview_cache")
    client = TestClient(app)

    resp = client.get("/api/v1/geometry/river")
    assert resp.status_code == 200
    body = resp.json()
    assert body["type"] == "FeatureCollection"
    assert body["plume_outline_included"] is False
    assert body["bbox"] == list(CONFLUENCE_BBOX)
    feature_ids = [f["id"] for f in body["features"]]
    assert feature_ids == ["aoi_bbox", "upstream_tigris", "downstream_tigris"]
    for feat in body["features"]:
        assert "plume" not in feat["id"].lower()
        assert "outline" not in feat["id"].lower()
        ring = feat["geometry"]["coordinates"][0]
        assert ring[0] == ring[-1]  # closed GeoJSON linear ring

    up_ring = body["features"][1]["geometry"]["coordinates"][0]
    dn_ring = body["features"][2]["geometry"]["coordinates"][0]
    assert [tuple(pt) for pt in up_ring] == list(UPSTREAM_WATER_POLYGON_WGS84)
    assert [tuple(pt) for pt in dn_ring] == list(DOWNSTREAM_WATER_POLYGON_WGS84)


def test_rain_endpoint_strictly_causal_rolling_sum_and_summary(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'tpw.db'}"
    _seed_synthetic_db(db_url)
    app = create_app(
        database_url=db_url,
        preview_cache_dir=tmp_path / "preview_cache",
        today_fn=lambda: date(2026, 4, 30),
    )
    client = TestClient(app)

    r1 = client.get("/api/v1/rain?from=2026-03-20&to=2026-04-05")
    assert r1.status_code == 200
    b1 = r1.json()
    assert b1["threshold_mm"] == RAIN_TRIGGER_THRESHOLD_MM
    assert b1["summary"]["is_active"] is True
    assert b1["summary"]["data_available"] is True
    assert b1["summary"]["peak_17d_in_prior_14d_mm"] >= 130.0
    assert len(b1["days"]) == 17
    by_day = {d["date"]: d for d in b1["days"]}
    assert by_day["2026-03-21"]["rolling_17d_mm"] < 20.0
    assert by_day["2026-03-22"]["rolling_17d_mm"] >= 130.0

    # Anti-leakage check: adding huge rain after 2026-04-05 must not change 2026-03-20..2026-04-05
    engine = create_db_engine(db_url)
    sf = make_session_factory(engine)
    with sf() as s:
        s.add(RainDay(date=date(2026, 5, 1), mm=999.0, source="forecast_recent"))
        s.commit()
    engine.dispose()

    r2 = client.get("/api/v1/rain?from=2026-03-20&to=2026-04-05")
    assert r2.status_code == 200
    assert r2.json() == b1

    # Invalid range -> 422 structured JSON
    r_bad = client.get("/api/v1/rain?from=2026-04-10&to=2026-04-01")
    assert r_bad.status_code == 422
    assert r_bad.json()["error_code"] == "INVALID_DATE_RANGE"


def test_eta_endpoint_hours_only_default_and_expiry_modes(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'tpw.db'}"
    upgrade_database(db_url)
    app = create_app(database_url=db_url, preview_cache_dir=tmp_path / "preview_cache")
    client = TestClient(app)

    # Default hours-only (for Travel Time page per ADR-015 #5)
    r_def = client.get("/api/v1/eta")
    assert r_def.status_code == 200
    b_def = r_def.json()
    assert b_def["is_approximate"] is True
    assert b_def["is_calibrated"] is False
    assert b_def["all_expired"] is False
    assert b_def["expired_count"] == 0
    assert b_def["expired_notice_ar"] is None
    assert len(b_def["stations"]) == 5
    for st in b_def["stations"]:
        assert st["estimated_arrival_start_baghdad"] is None
        assert st["estimated_arrival_end_baghdad"] is None

    # Partial expiry
    r_part = client.get("/api/v1/eta?reference_utc=2026-04-05T08:00:00Z&as_of_date=2026-04-07")
    assert r_part.status_code == 200
    b_part = r_part.json()
    assert b_part["expired_count"] >= 1
    assert b_part["all_expired"] is False
    assert all(st["estimated_arrival_end_baghdad"] is not None for st in b_part["stations"])

    # All expired
    r_exp = client.get("/api/v1/eta?reference_utc=2026-04-05T08:00:00Z&as_of_date=2026-04-12")
    assert r_exp.status_code == 200
    b_exp = r_exp.json()
    assert b_exp["all_expired"] is True
    assert b_exp["expired_count"] == 5
    assert b_exp["stations"] == []
    assert b_exp["expired_notice_ar"] == ETA_EXPIRED_AR


def test_april_2026_replay_strictly_causal_and_adr015_contract(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'tpw.db'}"
    _seed_synthetic_db(db_url)
    app = create_app(database_url=db_url, preview_cache_dir=tmp_path / "preview_cache")
    client = TestClient(app)

    r1 = client.get("/api/v1/replay/april-2026")
    assert r1.status_code == 200
    body = r1.json()
    assert body["event_id"] == "april-2026"
    assert body["strictly_causal"] is True
    assert body["total_days"] == 30
    assert len(body["days"]) == 30
    by_day = {d["date"]: d for d in body["days"]}

    # Apr 1: WATCH carrying 2026-03-28 (age 4d)
    assert by_day["2026-04-01"]["state"] == "WATCH"
    assert by_day["2026-04-01"]["is_carried_state"] is True
    assert by_day["2026-04-01"]["day_observation_kind"] == "carried_no_overpass"

    # Apr 5: new valid wide dark scene -> CHECK_NOW + ETA
    assert by_day["2026-04-05"]["state"] == "CHECK_NOW"
    assert by_day["2026-04-05"]["is_new_valid_image"] is True
    assert by_day["2026-04-05"]["day_observation_kind"] == "new_valid_scene"
    assert by_day["2026-04-05"]["eta"] is not None
    assert by_day["2026-04-05"]["advisory_heading_ar"] == ADOPTED_ADVISORY_HEADING_AR

    # Apr 12: carried CHECK_NOW stays visible alongside same-day rejected pass (ADR-015 #6)
    apr12 = by_day["2026-04-12"]
    assert apr12["state"] == "CHECK_NOW"
    assert apr12["is_carried_state"] is True
    assert apr12["day_observation_kind"] == "carried_with_rejected_scene"
    assert apr12["same_day_scene"] is not None
    assert apr12["same_day_scene"]["scene_id"] == "S2C_38SMB_20260412_0_L2A"
    assert apr12["same_day_scene"]["valid"] is False
    assert apr12["same_day_scene"]["reject_reason"] == "SKIP_CLOUD_SCL"
    assert apr12["same_day_scene"]["reject_reason_ar"] == "غيوم تغطي ممر النهر"

    # Apr 21: NORMAL with non-safety note
    assert by_day["2026-04-21"]["state"] == "NORMAL"
    assert by_day["2026-04-21"]["non_safety_note_ar"] == NORMAL_NON_SAFETY_NOTE_AR

    # Apr 25: STALE distinct from no-data (2026-04-17 is 8d old, rain inactive)
    assert by_day["2026-04-25"]["state"] == "STALE"
    assert by_day["2026-04-25"]["is_stale"] is True
    assert by_day["2026-04-25"]["day_observation_kind"] == "stale_no_overpass"

    # Apr 30: STALE with same-day rejected glint pass
    assert by_day["2026-04-30"]["state"] == "STALE"
    assert by_day["2026-04-30"]["day_observation_kind"] == "stale_with_rejected_scene"
    assert by_day["2026-04-30"]["same_day_scene"]["reject_reason"] == "SKIP_GLINT_ASYMMETRIC"

    # ANTI-LEAKAGE TEST 1: Inject extreme May 2026 scene, May rain, AND labels -> ZERO change!
    engine = create_db_engine(db_url)
    sf = make_session_factory(engine)
    with sf() as s:
        s.add(
            Scene(
                id="S2A_38SMB_20260505_0_L2A",
                acquired_at=datetime(2026, 5, 5, 8, 0, tzinfo=UTC),
                platform="sentinel-2a",
                cloud=0.0,
                valid=True,
                orbit="R135",
            )
        )
        s.flush()
        s.add(
            Feature(
                scene_id="S2A_38SMB_20260505_0_L2A",
                version=FEATURE_VERSION_F3,
                values=_make_f3_values(
                    acquired_date=date(2026, 5, 5),
                    valid=True,
                    dn_over_up=0.20,
                    ndti_shift=0.90,
                    plume_width_fraction=1.0,
                ),
            )
        )
        s.add(RainDay(date=date(2026, 5, 1), mm=500.0, source="forecast_recent"))
        s.add(
            Label(
                scene_id="S2C_38SMB_20260405_0_L2A",
                pass_num=1,
                cls="normal",
                labeled_at=datetime(2026, 5, 1, 0, 0, tzinfo=UTC),
                source="test_adversarial",
            )
        )
        s.commit()
    engine.dispose()

    r_after_may = client.get("/api/v1/replay/april-2026")
    assert r_after_may.status_code == 200
    assert r_after_may.json() == body

    # ANTI-LEAKAGE TEST 2: Mutating 2026-04-17 must NOT alter 2026-04-01..2026-04-16
    engine = create_db_engine(db_url)
    sf = make_session_factory(engine)
    with sf() as s:
        f17 = (
            s.query(Feature)
            .filter(
                Feature.scene_id == "S2B_38SMB_20260417_0_L2A",
                Feature.version == FEATURE_VERSION_F3,
            )
            .one()
        )
        f17.values = _make_f3_values(
            acquired_date=date(2026, 4, 17),
            valid=True,
            dn_over_up=0.35,
            ndti_shift=0.40,
            plume_width_fraction=0.95,
        )
        s.commit()
    engine.dispose()

    r_after_mut17 = client.get("/api/v1/replay/april-2026")
    assert r_after_mut17.status_code == 200
    mut_days = {d["date"]: d for d in r_after_mut17.json()["days"]}
    for day_num in range(1, 17):
        day_key = f"2026-04-{day_num:02d}"
        assert mut_days[day_key] == by_day[day_key]


def test_api_read_only_methods_and_openapi_export_in_sync(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'tpw.db'}"
    upgrade_database(db_url)
    app = create_app(database_url=db_url, preview_cache_dir=tmp_path / "preview_cache")
    client = TestClient(app)

    for method in ("post", "put", "patch", "delete"):
        resp = getattr(client, method)("/api/v1/status")
        assert resp.status_code == 405

    spec = app.openapi()
    expected_paths = {
        "/api/v1/health",
        "/api/v1/status",
        "/api/v1/observations",
        "/api/v1/observations/{scene_id}",
        "/api/v1/observations/{scene_id}/preview",
        "/api/v1/geometry/river",
        "/api/v1/rain",
        "/api/v1/replay/april-2026",
        "/api/v1/eta",
    }
    assert set(spec["paths"].keys()) == expected_paths
    for path_item in spec["paths"].values():
        assert list(path_item.keys()) == ["get"]

    raw_spec_str = json.dumps(spec).lower()
    assert "telegram" not in raw_spec_str
    assert "firebase" not in raw_spec_str

    repo_root = Path(__file__).resolve().parents[2]
    exported_path = repo_root / "docs" / "openapi.json"
    assert exported_path.exists(), (
        "Run backend/scripts/export_openapi.py to export docs/openapi.json"
    )
    exported_spec = json.loads(exported_path.read_text(encoding="utf-8"))
    assert exported_spec == spec


def test_structured_500_error_and_preview_path_traversal_guard(tmp_path: Path) -> None:
    # Uninitialized SQLite (no tables) triggers DB error -> structured 500 JSON with message_ar
    broken_db_url = f"sqlite:///{tmp_path / 'unmigrated.db'}"
    app = create_app(database_url=broken_db_url, preview_cache_dir=tmp_path / "preview_cache")
    client = TestClient(app, raise_server_exceptions=False)

    r_500 = client.get("/api/v1/status")
    assert r_500.status_code == 500
    body = r_500.json()
    assert body["error_code"] == "INTERNAL_SERVER_ERROR"
    assert body["message_ar"]

    svc = PreviewCacheService(tmp_path / "preview_cache")
    with pytest.raises(ValueError):
        svc.cache_path_for("../escape")
    with pytest.raises(ValueError):
        svc.cache_path_for("bad/scene")


def test_preview_write_uses_unique_temp_files_under_concurrency(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cache_dir = tmp_path / "preview_cache"
    barrier = threading.Barrier(2, timeout=5.0)
    seen_tmp_paths: list[str] = []
    lock = threading.Lock()
    real_replace = os.replace

    def synced_fetcher(*args: Any, **kwargs: Any) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        barrier.wait()
        return _fake_native_rgb_fetcher(*args, **kwargs)

    def spy_replace(src: str | os.PathLike[str], dst: str | os.PathLike[str]) -> None:
        with lock:
            seen_tmp_paths.append(str(src))
        real_replace(src, dst)

    monkeypatch.setattr(os, "replace", spy_replace)
    svc = PreviewCacheService(cache_dir, rgb_fetcher=synced_fetcher)
    assets = {
        "red": "https://example.test/B04.tif",
        "green": "https://example.test/B03.tif",
        "blue": "https://example.test/B02.tif",
    }

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(
            svc.get_or_render_preview, scene_id="S2C_38SMB_20260405_0_L2A", assets=assets
        )
        f2 = pool.submit(
            svc.get_or_render_preview, scene_id="S2C_38SMB_20260405_0_L2A", assets=assets
        )
        res1, res2 = f1.result(), f2.result()

    assert res1.png_bytes == res2.png_bytes
    assert len(seen_tmp_paths) == 2
    assert len(set(seen_tmp_paths)) == 2
    assert list(cache_dir.glob("*.tmp")) == []


def test_rain_rolling_17d_follows_availability_rule_for_missing_and_outdated_days(
    tmp_path: Path,
) -> None:
    db_url = f"sqlite:///{tmp_path / 'rain_gaps.db'}"
    upgrade_database(db_url)
    engine = create_db_engine(db_url)
    sf = make_session_factory(engine)

    with sf() as s:
        # Case 1 (June): 13/17 valid days (< 80% = 14/17), 4 missing -> rolling_17d_mm MUST be None
        for offset in range(17):
            d = date(2026, 6, 1) + timedelta(days=offset)
            if offset in {2, 5, 8, 11}:
                continue  # 4 missing days
            s.add(RainDay(date=d, mm=1.0, source="era5_archive"))

        # Case 2 (July): 14/17 valid days (exact 80% boundary, newest age 0d) -> numeric 14.0
        for offset in range(17):
            d = date(2026, 7, 1) + timedelta(days=offset)
            if offset in {1, 4, 7}:
                continue  # 3 missing days -> 14/17 valid
            s.add(RainDay(date=d, mm=1.0, source="era5_archive"))

        # Case 3 (August): 14/17 valid days BUT last 3 days are null (age = 3d > 2d) -> None
        for offset in range(17):
            d = date(2026, 8, 1) + timedelta(days=offset)
            mm_val: float | None = None if offset >= 14 else 1.0
            s.add(RainDay(date=d, mm=mm_val, source="era5_archive"))

        # Case 4 (September): only 2/17 valid days, BUT sum >= 100 mm (sticky trigger) -> 120.0
        s.add(RainDay(date=date(2026, 9, 10), mm=120.0, source="era5_archive"))
        s.add(RainDay(date=date(2026, 9, 17), mm=0.0, source="era5_archive"))
        s.commit()
    engine.dispose()

    app = create_app(
        database_url=db_url,
        preview_cache_dir=tmp_path / "preview_cache",
        today_fn=lambda: date(2026, 9, 17),
    )
    client = TestClient(app)

    # Case 1: 13/17 valid -> None (never treats 4+ missing days as 0)
    r_jun = client.get("/api/v1/rain?from=2026-06-17&to=2026-06-17")
    assert r_jun.status_code == 200
    assert r_jun.json()["days"][0]["rolling_17d_mm"] is None

    # Case 2: 14/17 valid and fresh -> 14.0
    r_jul = client.get("/api/v1/rain?from=2026-07-17&to=2026-07-17")
    assert r_jul.status_code == 200
    assert r_jul.json()["days"][0]["rolling_17d_mm"] == pytest.approx(14.0)

    # Case 3: 14/17 valid but newest valid is 3 days old (> 2d) -> None
    r_aug = client.get("/api/v1/rain?from=2026-08-17&to=2026-08-17")
    assert r_aug.status_code == 200
    assert r_aug.json()["days"][0]["rolling_17d_mm"] is None

    # Case 4: sticky-active >= 100 mm preserves triggered rolling sum even with missing days
    r_sep = client.get("/api/v1/rain?from=2026-09-17&to=2026-09-17")
    assert r_sep.status_code == 200
    assert r_sep.json()["days"][0]["rolling_17d_mm"] == pytest.approx(120.0)


def test_precomputed_status_replay_and_previews_match_live_with_zero_ml_fits(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_url = f"sqlite:///{tmp_path / 'tpw.db'}"
    _seed_synthetic_db(db_url)

    # 1. Capture live reference responses BEFORE precomputation
    live_day = {"d": date(2026, 4, 17)}
    live_app = create_app(
        database_url=db_url,
        preview_cache_dir=tmp_path / "live_preview_cache",
        today_fn=lambda: live_day["d"],
        rgb_fetcher=_fake_native_rgb_fetcher,
    )
    live_client = TestClient(live_app)
    live_status_apr17 = live_client.get("/api/v1/status").json()
    live_day["d"] = date(2026, 4, 21)
    live_status_apr21 = live_client.get("/api/v1/status").json()
    live_day["d"] = date(2026, 4, 26)
    live_status_apr26_stale = live_client.get("/api/v1/status").json()
    live_replay = live_client.get("/api/v1/replay/april-2026").json()

    # 2. Precompute artifacts + curated previews (April 2026 + pre-April carry + latest)
    summary = precompute_all(
        db_url,
        preview_cache_dir=tmp_path / "precompute_work_cache",
        as_of_date=date(2026, 4, 17),
        rgb_fetcher=_fake_native_rgb_fetcher,
    )
    assert summary.previews_written == 6  # 5 April scenes + 2026-03-28 carry scene
    assert summary.previews_skipped == 0
    assert summary.total_preview_bytes > 0

    # Re-running precompute is idempotent and skips already-stored previews
    summary2 = precompute_all(
        db_url,
        preview_cache_dir=tmp_path / "precompute_work_cache",
        as_of_date=date(2026, 4, 17),
        rgb_fetcher=_fake_native_rgb_fetcher,
    )
    assert summary2.previews_written == 0
    assert summary2.previews_skipped == 6

    # 3. Simulate a cold Render restart: brand-new EMPTY preview_cache_dir, failing S3 fetcher,
    #    and forbid any IsolationForest fit during request handling!
    def forbid_ml_fit(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("IsolationForest fit must NOT run on precomputed request!")

    def forbid_s3_fetch(*args: Any, **kwargs: Any) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        raise AssertionError("Remote COG fetch must NOT run for precomputed previews!")

    monkeypatch.setattr(api_services, "fit_plume_detector", forbid_ml_fit)

    # Also test exact day (Apr 17) AND later dates (Apr 21 NORMAL, Apr 26 STALE) with 0 ML fits!
    # First seed a May 2026 precompute on a date >= latest scene (2026-04-30) to test day-advance:
    precompute_day = {"d": date(2026, 4, 17)}
    restarted_preview_dir = tmp_path / "restarted_empty_preview_cache"
    pre_app = create_app(
        database_url=db_url,
        preview_cache_dir=restarted_preview_dir,
        today_fn=lambda: precompute_day["d"],
        rgb_fetcher=forbid_s3_fetch,
    )
    pre_client = TestClient(pre_app)

    # Health uses precomputed summary and reports all 6 precomputed previews ready
    h = pre_client.get("/api/v1/health").json()
    assert h["scene_count"] == 43
    assert h["valid_scene_count"] == 40
    assert h["preview_cache_count"] == 6

    # Status on exact precomputed date (2026-04-17): identical to live, 0 ML fits
    assert pre_client.get("/api/v1/status").json() == live_status_apr17

    # Status 4 days later (2026-04-21 NORMAL) & 9 days later (2026-04-26 STALE):
    # no new scene arrived between Apr 17 and Apr 29, so scene_f3_fp matches -> 0 ML fits!
    precompute_day["d"] = date(2026, 4, 21)
    assert pre_client.get("/api/v1/status").json() == live_status_apr21
    precompute_day["d"] = date(2026, 4, 26)
    stale_resp = pre_client.get("/api/v1/status").json()
    assert stale_resp == live_status_apr26_stale
    assert stale_resp["state"] == "STALE"
    assert stale_resp["is_stale"] is True

    # April 2026 replay: identical to live, 0 ML fits
    assert pre_client.get("/api/v1/replay/april-2026").json() == live_replay

    # Curated previews survive local disk wipe via DB precomputed_preview with 0 S3 fetches
    sid = "S2C_38SMB_20260405_0_L2A"
    meta_json = pre_client.get(f"/api/v1/observations/{sid}/preview?format=json").json()
    assert meta_json["cached"] is True
    assert meta_json["size_bytes"] > 0

    r_hyd = pre_client.get(f"/api/v1/observations/{sid}/preview")
    assert r_hyd.status_code == 200
    assert r_hyd.headers["x-tpw-cache-status"] == "PRECOMPUTED"
    assert (restarted_preview_dir / f"{sid}_10m_rgb.png").is_file()

    # Second hit comes straight from hydrated local LRU disk cache
    r_hit = pre_client.get(f"/api/v1/observations/{sid}/preview")
    assert r_hit.status_code == 200
    assert r_hit.headers["x-tpw-cache-status"] == "HIT"
    assert r_hit.content == r_hyd.content


def test_preview_lru_cache_enforces_size_cap_and_hit_recency(tmp_path: Path) -> None:
    cache_dir = tmp_path / "preview_cache"
    model_cache_sentinel = tmp_path / "sentinel2_cache" / "manifest.json"
    model_cache_sentinel.parent.mkdir(parents=True)
    model_cache_sentinel.write_text('{"keep": true}', encoding="utf-8")

    # Deterministic small PNGs (40x40 -> ~200 B each) so LRU cap math is exact and fast
    def distinct_fetcher(
        assets: dict[str, str],
        *,
        bbox: tuple[float, float, float, float],
        out_shape: tuple[int, int],
        timeout_seconds: float,
        max_retries: int,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        del bbox, timeout_seconds, max_retries
        seed = sum(ord(ch) for ch in assets["red"])
        rng = np.random.default_rng(seed)
        h, w = out_shape
        r = rng.uniform(300.0, 2500.0, size=(h, w)).astype(np.float32)
        g = rng.uniform(300.0, 2500.0, size=(h, w)).astype(np.float32)
        b = rng.uniform(300.0, 2500.0, size=(h, w)).astype(np.float32)
        return r, g, b

    probe = PreviewCacheService(cache_dir, out_shape=(20, 20), rgb_fetcher=distinct_fetcher)
    a_assets = {
        "red": "https://example.test/A/r.tif",
        "green": "https://example.test/A/g.tif",
        "blue": "https://example.test/A/b.tif",
    }
    b_assets = {
        "red": "https://example.test/B/r.tif",
        "green": "https://example.test/B/g.tif",
        "blue": "https://example.test/B/b.tif",
    }
    c_assets = {
        "red": "https://example.test/C/r.tif",
        "green": "https://example.test/C/g.tif",
        "blue": "https://example.test/C/b.tif",
    }

    res_a = probe.get_or_render_preview(scene_id="SCENE_A", assets=a_assets)
    single_size = len(res_a.png_bytes)
    # Cap holds 2 previews, not 3
    svc = PreviewCacheService(
        cache_dir,
        out_shape=(20, 20),
        rgb_fetcher=distinct_fetcher,
        max_cache_bytes=int(single_size * 2.5),
    )
    svc.get_or_render_preview(scene_id="SCENE_B", assets=b_assets)

    # Set explicit mtimes: A older than B, then HIT A to make A newer than B
    path_a = svc.cache_path_for("SCENE_A")
    path_b = svc.cache_path_for("SCENE_B")
    os.utime(path_a, (1_700_000_000, 1_700_000_000))
    os.utime(path_b, (1_700_000_100, 1_700_000_100))

    hit_a = svc.get_or_render_preview(scene_id="SCENE_A", assets=a_assets)
    assert hit_a.cache_status == "HIT"
    assert path_a.stat().st_mtime_ns > path_b.stat().st_mtime_ns

    # Writing C exceeds cap -> must evict least-recently-used B, keeping A and C
    svc.get_or_render_preview(scene_id="SCENE_C", assets=c_assets)
    assert path_a.is_file()
    assert not path_b.is_file()
    assert svc.cache_path_for("SCENE_C").is_file()
    assert svc.total_cache_bytes() <= svc.max_cache_bytes
    assert model_cache_sentinel.read_text(encoding="utf-8") == '{"keep": true}'


def test_preview_semaphore_serializes_concurrent_renders_and_deduplicates(tmp_path: Path) -> None:
    cache_dir = tmp_path / "preview_cache"
    active = 0
    max_active = 0
    fetch_count = 0
    lock = threading.Lock()
    entered = threading.Event()
    release = threading.Event()

    def slow_fetcher(*args: Any, **kwargs: Any) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        nonlocal active, max_active, fetch_count
        with lock:
            active += 1
            fetch_count += 1
            max_active = max(max_active, active)
        entered.set()
        release.wait(timeout=5.0)
        try:
            return _fake_native_rgb_fetcher(*args, **kwargs)
        finally:
            with lock:
                active -= 1

    svc = PreviewCacheService(
        cache_dir,
        out_shape=(16, 16),
        rgb_fetcher=slow_fetcher,
        max_concurrent_renders=1,
    )
    assets = {
        "red": "https://example.test/B04.tif",
        "green": "https://example.test/B03.tif",
        "blue": "https://example.test/B02.tif",
    }

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(svc.get_or_render_preview, scene_id="SCENE_SERIAL", assets=assets)
        assert entered.wait(timeout=3.0)
        f2 = pool.submit(svc.get_or_render_preview, scene_id="SCENE_SERIAL", assets=assets)
        release.set()
        r1, r2 = f1.result(), f2.result()

    assert max_active == 1
    assert fetch_count == 1
    assert {r1.cache_status, r2.cache_status} == {"MISS", "HIT"}
    assert r1.png_bytes == r2.png_bytes


def test_read_only_cors_allowlist_headers_and_closed_default(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'tpw.db'}"
    _seed_synthetic_db(db_url)

    # 1. Default (empty allowlist): CORS is completely closed
    closed_app = create_app(
        database_url=db_url,
        preview_cache_dir=tmp_path / "preview_closed",
        cors_origins=[],
        rgb_fetcher=_fake_native_rgb_fetcher,
    )
    closed_client = TestClient(closed_app)
    r_closed = closed_client.get(
        "/api/v1/health",
        headers={"Origin": "https://tpw.pages.dev"},
    )
    assert r_closed.status_code == 200
    assert "access-control-allow-origin" not in r_closed.headers

    # 2. Explicit allowlist: GET + X-TPW-* exposed; no credentials; POST & unlisted origin blocked
    allowed_origin = "https://tpw.pages.dev"
    open_app = create_app(
        database_url=db_url,
        preview_cache_dir=tmp_path / "preview_open",
        cors_origins=[f"{allowed_origin}/"],
        rgb_fetcher=_fake_native_rgb_fetcher,
    )
    open_client = TestClient(open_app)

    r_ok = open_client.get(
        "/api/v1/observations/S2C_38SMB_20260405_0_L2A/preview",
        headers={"Origin": allowed_origin},
    )
    assert r_ok.status_code == 200
    assert r_ok.headers["access-control-allow-origin"] == allowed_origin
    assert "access-control-allow-credentials" not in r_ok.headers
    exposed = {h.strip() for h in r_ok.headers["access-control-expose-headers"].split(",")}
    assert set(CORS_EXPOSED_HEADERS).issubset(exposed)

    # Unlisted origin receives no allow-origin header
    r_evil = open_client.get(
        "/api/v1/health",
        headers={"Origin": "https://evil.example"},
    )
    assert r_evil.status_code == 200
    assert "access-control-allow-origin" not in r_evil.headers

    # Preflight OPTIONS allows GET and rejects write methods
    pre_get = open_client.options(
        "/api/v1/status",
        headers={
            "Origin": allowed_origin,
            "Access-Control-Request-Method": "GET",
        },
    )
    assert pre_get.status_code == 200
    assert pre_get.headers["access-control-allow-origin"] == allowed_origin
    assert pre_get.headers["access-control-allow-methods"] == "GET"

    pre_post = open_client.options(
        "/api/v1/status",
        headers={
            "Origin": allowed_origin,
            "Access-Control-Request-Method": "POST",
        },
    )
    assert pre_post.status_code == 400
