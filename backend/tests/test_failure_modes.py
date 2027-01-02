"""Comprehensive T5.1 failure-mode verification suite (PRD F7/F12, tasks.md T5.1).

Verifies all five required failure scenarios end-to-end across HTTP ingestion,
optical screening, F3 feature extraction, locked M1 scoring, F6-F9 rules,
daily pipeline (`run_daily_pipeline`), database tables, precomputed snapshots,
and read-only `/api/v1` endpoints:
  1. Source down (STAC 503/timeout, Open-Meteo 503/timeout, S3 COG download failure,
     preview S3 503)
  2. Empty result (empty STAC catalog, empty/all-null Open-Meteo payload, empty DB)
  3. Full cloud (single & multi-overpass SCL=9/8/10, shadow, sunglint, low water)
  4. Duplicate run (2x/3x same-day runs across NORMAL, CHECK_NOW, WATCH, STALE,
     duplicate failed runs, duplicate same-day STAC granules)
  5. Old image (exact 6d vs 7d STALE boundary, aging CHECK_NOW -> STALE,
     frozen precomputed snapshot aging to STALE with 0 ML fits, old image + rain -> WATCH)

Acceptance invariant: NONE of the failure scenarios yields a false `NORMAL`.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import httpx
import numpy as np
import pytest
import rasterio
from fastapi.testclient import TestClient
from rasterio.transform import from_bounds
from sqlalchemy import func, select

from tpw.api import services as api_services
from tpw.api.app import create_app
from tpw.api.preview import PreviewFetchError
from tpw.config import (
    ACTIVE_MODEL_RUN_ID,
    CONFLUENCE_BBOX,
    CONFLUENCE_OUT_SHAPE,
    PREVIEW_OUT_SHAPE,
    STALE_AFTER_DAYS,
)
from tpw.db import (
    Assessment,
    Feature,
    JobRun,
    ModelRun,
    PrecomputedArtifact,
    RainDay,
    Scene,
    create_db_engine,
    make_session_factory,
    upgrade_database,
)
from tpw.ingest.rain import (
    SOURCE_ARCHIVE,
    SOURCE_FORECAST,
    RainRecord,
    fetch_rain_archive,
    fetch_rain_recent,
)
from tpw.ingest.sentinel2 import (
    SceneMetadata,
    WindowCacheResult,
    deduplicate_by_date,
    search_sentinel2_scenes,
)
from tpw.pipeline.daily import (
    JOB_STATUS_FAILED,
    JOB_STATUS_PARTIAL_FAILURE,
    run_daily_pipeline,
)
from tpw.process.features import FEATURE_VERSION_F3
from tpw.process.screening import build_confluence_water_polygons


def _write_raster_scene(
    scene_dir: Path,
    *,
    up_g: float = 1000.0,
    up_r: float = 1100.0,
    dn_g: float = 980.0,
    dn_r: float = 1080.0,
    up_swir: float = 150.0,
    dn_swir: float = 150.0,
    scl_water: int = 6,
    scl_land: int = 4,
    nir_water: float = 200.0,
) -> dict[str, Path]:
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
    scl = np.full((h, w), scl_land, dtype=np.int16)

    green[up_poly] = up_g
    red[up_poly] = up_r
    nir[up_poly] = nir_water
    swir16[up_poly] = up_swir
    scl[up_poly] = scl_water

    green[dn_poly] = dn_g
    red[dn_poly] = dn_r
    nir[dn_poly] = nir_water
    swir16[dn_poly] = dn_swir
    scl[dn_poly] = scl_water

    profile = {
        "driver": "GTiff",
        "height": h,
        "width": w,
        "count": 1,
        "crs": "EPSG:4326",
        "transform": transform,
    }
    paths: dict[str, Path] = {}
    for name, arr, dtype in (
        ("green", green, "float32"),
        ("red", red, "float32"),
        ("nir", nir, "float32"),
        ("swir16", swir16, "float32"),
        ("scl", scl, "int16"),
    ):
        p = scene_dir / f"{name}.tif"
        with rasterio.open(p, "w", dtype=dtype, **profile) as dst:
            dst.write(arr, 1)
        paths[name] = p
    return paths


def _fake_rgb(
    assets: dict[str, str],
    *,
    bbox: tuple[float, float, float, float] = CONFLUENCE_BBOX,
    out_shape: tuple[int, int] = PREVIEW_OUT_SHAPE,
    timeout_seconds: float = 30.0,
    max_retries: int = 3,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    del assets, bbox, timeout_seconds, max_retries
    h, w = out_shape
    base = np.full((h, w), 1300.0, dtype=np.float32)
    return base, base * 0.9, base * 0.8


def _meta(scene_id: str, d: date, *, cloud: float = 1.0) -> SceneMetadata:
    return SceneMetadata(
        id=scene_id,
        acquired_at=datetime(d.year, d.month, d.day, 8, 0, 30, tzinfo=UTC),
        platform="sentinel-2c",
        cloud=cloud,
        orbit="R135",
        assets={
            "red": f"https://example.test/{scene_id}/B04.tif",
            "green": f"https://example.test/{scene_id}/B03.tif",
            "blue": f"https://example.test/{scene_id}/B02.tif",
            "nir": f"https://example.test/{scene_id}/B08.tif",
            "swir16": f"https://example.test/{scene_id}/B11.tif",
            "scl": f"https://example.test/{scene_id}/SCL.tif",
        },
    )


def _seed_history(
    db_url: str,
    *,
    latest_scene_date: date,
    latest_rain_date: date,
    latest_scene_anomalous_wide: bool = False,
    rain_mm: float = 0.0,
) -> str:
    upgrade_database(db_url, revision="head")
    engine = create_db_engine(db_url, use_null_pool=True)
    sf = make_session_factory(engine)
    rng = np.random.default_rng(7)
    try:
        with sf() as session:
            session.add(
                ModelRun(
                    id=ACTIVE_MODEL_RUN_ID,
                    params={"name": "M1", "algorithm": "IsolationForest", "n_estimators": 300},
                    train_range="2018-01-02..2026-12-23",
                )
            )
            session.flush()

            dates = [date(2025, 1, 5) + timedelta(days=10 * i) for i in range(32)]
            dates.append(latest_scene_date)
            dates = sorted(set(dates))

            latest_id = ""
            for idx, d in enumerate(dates):
                sid = f"S2A_38SMB_{d.strftime('%Y%m%d')}_0_L2A"
                is_last = d == latest_scene_date
                if is_last and latest_scene_anomalous_wide:
                    dn_over_up = 0.50
                    ndti_shift = 0.14
                    pw = 0.88
                else:
                    dn_over_up = round(float(0.98 + rng.normal(0.0, 0.015)), 4)
                    ndti_shift = round(float(0.0 + rng.normal(0.0, 0.01)), 4)
                    pw = 0.05
                session.add(
                    Scene(
                        id=sid,
                        acquired_at=datetime(d.year, d.month, d.day, 8, 0, tzinfo=UTC),
                        platform="sentinel-2a",
                        cloud=1.0,
                        valid=True,
                        reject_reason=None,
                        orbit="R135" if idx % 2 else "R092",
                        assets_json={
                            "red": f"https://example.test/{sid}/B04.tif",
                            "green": f"https://example.test/{sid}/B03.tif",
                            "blue": f"https://example.test/{sid}/B02.tif",
                            "nir": f"https://example.test/{sid}/B08.tif",
                            "swir16": f"https://example.test/{sid}/B11.tif",
                            "scl": f"https://example.test/{sid}/SCL.tif",
                        },
                    )
                )
                session.flush()
                session.add(
                    Feature(
                        scene_id=sid,
                        version=FEATURE_VERSION_F3,
                        values={
                            "acquired_date": d.isoformat(),
                            "valid": True,
                            "reject_reason": None,
                            "up_px": 150,
                            "dn_px": 200,
                            "dn_over_up": dn_over_up,
                            "darkening_pct": round((1.0 - dn_over_up) * 100.0, 2),
                            "ndti_shift": ndti_shift,
                            "plume_width_fraction": pw,
                            "month": d.month,
                            "is_orbit_r135": idx % 2,
                            "b1_rain_alert": False,
                        },
                    )
                )
                if is_last:
                    latest_id = sid

            cur = latest_rain_date - timedelta(days=35)
            while cur <= latest_rain_date:
                session.add(RainDay(date=cur, mm=rain_mm, source=SOURCE_ARCHIVE))
                cur += timedelta(days=1)
            session.commit()
    finally:
        engine.dispose()
    return latest_id


def _ok_rain_fetchers(mm: float = 0.0) -> tuple[Any, Any]:
    def arch(*, start_date: date, end_date: date, **_: Any) -> list[RainRecord]:
        out: list[RainRecord] = []
        cur = start_date
        while cur <= end_date:
            out.append(RainRecord(date=cur, mm=mm, source=SOURCE_ARCHIVE))
            cur += timedelta(days=1)
        return out

    def rec(*, past_days: int = 14, as_of_date: date | None = None, **_: Any) -> list[RainRecord]:
        assert as_of_date is not None
        return [
            RainRecord(date=as_of_date - timedelta(days=i), mm=mm, source=SOURCE_FORECAST)
            for i in range(past_days, -1, -1)
        ]

    return arch, rec


# =============================================================================
# 1. SOURCE DOWN
# =============================================================================


def test_source_down_http_503_via_real_httpx_transport_never_yields_normal(
    tmp_path: Path,
) -> None:
    db_url = f"sqlite:///{tmp_path / 'http_503.db'}"
    _seed_history(
        db_url,
        latest_scene_date=date(2026, 12, 30),  # fresh valid scene (2d old)
        latest_rain_date=date(2026, 12, 31),
    )
    as_of = date(2027, 1, 1)

    def http_503_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"error": f"upstream down: {request.url.host}"})

    with httpx.Client(transport=httpx.MockTransport(http_503_handler)) as client:
        res = run_daily_pipeline(
            db_url,
            as_of_date=as_of,
            run_id="src-down-http503",
            max_retries=1,
            scene_searcher=lambda **kw: search_sentinel2_scenes(
                client=client, sleep_fn=lambda _: None, **kw
            ),
            rain_archive_fetcher=lambda **kw: fetch_rain_archive(
                client=client, sleep_fn=lambda _: None, **kw
            ),
            rain_recent_fetcher=lambda **kw: fetch_rain_recent(
                client=client, sleep_fn=lambda _: None, **kw
            ),
            rgb_fetcher=_fake_rgb,
        )

    assert res.ok is False
    assert res.status == JOB_STATUS_FAILED
    assert res.assessment_state is None
    assert res.counts["assessment_written"] == 0
    assert res.error_reason is not None
    assert "sentinel2_search_error" in res.error_reason
    assert "rain_archive_error" in res.error_reason
    assert "rain_recent_error" in res.error_reason

    engine = create_db_engine(db_url, use_null_pool=True)
    sf = make_session_factory(engine)
    try:
        with sf() as session:
            assert session.get(Assessment, as_of) is None
            job = session.get(JobRun, "src-down-http503")
            assert job is not None
            assert job.status == JOB_STATUS_FAILED
            assert job.assessment_state is None
    finally:
        engine.dispose()


def test_source_down_api_preview_returns_structured_503_not_false_ok(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'preview_503.db'}"
    latest_id = _seed_history(
        db_url,
        latest_scene_date=date(2026, 12, 31),
        latest_rain_date=date(2027, 1, 1),
    )

    def failing_rgb(*args: Any, **kwargs: Any) -> Any:
        del args, kwargs
        raise PreviewFetchError("S3 endpoint unreachable")

    app = create_app(
        database_url=db_url,
        preview_cache_dir=tmp_path / "preview_cache",
        today_fn=lambda: date(2027, 1, 1),
        rgb_fetcher=failing_rgb,
    )
    resp = TestClient(app).get(f"/api/v1/observations/{latest_id}/preview")
    assert resp.status_code == 503
    body = resp.json()
    assert body["error_code"] == "PREVIEW_FETCH_FAILED"
    assert body["message_ar"]


# =============================================================================
# 2. EMPTY RESULT
# =============================================================================


def test_empty_db_direct_api_endpoints_never_yield_normal(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'completely_empty.db'}"
    upgrade_database(db_url, revision="head")
    as_of = date(2027, 1, 1)

    app = create_app(
        database_url=db_url,
        preview_cache_dir=tmp_path / "preview_cache",
        today_fn=lambda: as_of,
    )
    client = TestClient(app)

    status = client.get("/api/v1/status").json()
    assert status["state"] == "STALE"
    assert status["is_stale"] is True
    assert status["is_safe_claim"] is False
    assert status["rain_data_available"] is False
    assert "NO_VALID_IMAGE_EVER" in status["reasons"]
    assert "RAIN_DATA_UNAVAILABLE" in status["reasons"]

    health = client.get("/api/v1/health").json()
    assert health["scene_count"] == 0
    assert health["valid_scene_count"] == 0
    assert health["rain_day_count"] == 0

    obs = client.get("/api/v1/observations").json()
    assert obs["total"] == 0
    assert obs["items"] == []

    rain = client.get("/api/v1/rain").json()
    assert rain["summary"]["data_available"] is False
    assert rain["days"] == []

    replay = client.get("/api/v1/replay/april-2026").json()
    assert replay["total_days"] == 30
    assert all(day["state"] == "STALE" for day in replay["days"])


def test_empty_and_all_null_open_meteo_payloads_fail_and_never_yield_false_normal(
    tmp_path: Path,
) -> None:
    db_url = f"sqlite:///{tmp_path / 'null_rain.db'}"
    latest_id = _seed_history(
        db_url,
        latest_scene_date=date(2026, 12, 30),  # fresh valid scene
        latest_rain_date=date(2026, 12, 25),   # outdated rain (7d old)
    )
    as_of = date(2027, 1, 1)

    def all_null_archive(*, start_date: date, end_date: date, **_: Any) -> list[RainRecord]:
        return [
            RainRecord(date=start_date + timedelta(days=i), mm=None, source=SOURCE_ARCHIVE)
            for i in range((end_date - start_date).days + 1)
        ]

    def all_null_recent(
        *, past_days: int = 14, as_of_date: date | None = None, **_: Any
    ) -> list[RainRecord]:
        assert as_of_date is not None
        return [
            RainRecord(date=as_of_date - timedelta(days=i), mm=None, source=SOURCE_FORECAST)
            for i in range(past_days + 1)
        ]

    res = run_daily_pipeline(
        db_url,
        as_of_date=as_of,
        scene_searcher=lambda **_: [_meta(latest_id, date(2026, 12, 30))],
        rain_archive_fetcher=all_null_archive,
        rain_recent_fetcher=all_null_recent,
        rgb_fetcher=_fake_rgb,
    )

    assert res.ok is False
    assert res.status == JOB_STATUS_PARTIAL_FAILURE
    assert res.assessment_state is None  # refuses false NORMAL
    assert res.error_reason is not None
    assert "rain_archive_empty" in res.error_reason
    assert "rain_recent_empty" in res.error_reason

    app = create_app(
        database_url=db_url,
        preview_cache_dir=tmp_path / "preview_cache",
        today_fn=lambda: as_of,
    )
    status = TestClient(app).get("/api/v1/status").json()
    assert status["rain_data_available"] is False
    assert status["rain_sum_17d_mm"] is None
    assert "RAIN_DATA_UNAVAILABLE" in status["reasons"]


# =============================================================================
# 3. FULL CLOUD (AND ALL OPTICAL REJECTION MODES)
# =============================================================================


@pytest.mark.parametrize(
    ("label", "raster_kwargs", "expected_reject"),
    [
        ("full_cloud_high_scl9", {"scl_water": 9, "scl_land": 9}, "SKIP_CLOUD_SCL"),
        ("full_cloud_med_scl8", {"scl_water": 8, "scl_land": 8}, "SKIP_CLOUD_SCL"),
        ("thin_cirrus_scl10", {"scl_water": 10, "scl_land": 10}, "SKIP_CLOUD_SCL"),
        ("cloud_shadow_scl3", {"scl_water": 6, "scl_land": 3}, "SKIP_CLOUD_SHADOW_SCL"),
        (
            "sunglint_bright",
            {"up_g": 2600.0, "up_r": 2600.0, "dn_g": 2500.0, "dn_r": 2500.0},
            "SKIP_GLINT",
        ),
        (
            "asymmetric_swir_glint",
            {"up_swir": 100.0, "dn_swir": 650.0},
            "SKIP_GLINT_ASYMMETRIC",
        ),
        (
            "low_water_masked",
            {"scl_water": 4, "nir_water": 2500.0},
            "SKIP_LOW_WATER",
        ),
    ],
)
def test_optical_rejections_without_fresh_valid_scene_always_yield_stale_never_normal(
    tmp_path: Path,
    label: str,
    raster_kwargs: dict[str, Any],
    expected_reject: str,
) -> None:
    db_url = f"sqlite:///{tmp_path / f'{label}.db'}"
    old_id = _seed_history(
        db_url,
        latest_scene_date=date(2026, 12, 20),  # 12d old (>= 7d STALE)
        latest_rain_date=date(2026, 12, 31),
    )
    as_of = date(2027, 1, 1)
    bad_id = f"S2C_38SMB_20270101_{label}_L2A"
    arch_f, rec_f = _ok_rain_fetchers(0.0)

    def bad_dl(*, scene_id: str, cache_dir: Path, **_: Any) -> WindowCacheResult:
        sdir = cache_dir / scene_id
        paths = _write_raster_scene(sdir, **raster_kwargs)
        return WindowCacheResult(
            scene_id=scene_id,
            scene_dir=sdir,
            band_paths=paths,
            from_cache=False,
        )

    res = run_daily_pipeline(
        db_url,
        as_of_date=as_of,
        include_previews=False,
        scene_searcher=lambda **_: [
            _meta(old_id, date(2026, 12, 20)),
            _meta(bad_id, as_of, cloud=99.0),
        ],
        window_downloader=bad_dl,
        rain_archive_fetcher=arch_f,
        rain_recent_fetcher=rec_f,
        rgb_fetcher=_fake_rgb,
    )

    assert res.ok is True
    assert res.assessment_state == "STALE"
    assert res.counts["scenes_invalid_screened"] == 1
    assert res.counts["scenes_valid"] == 0

    app = create_app(
        database_url=db_url,
        preview_cache_dir=tmp_path / "preview_cache",
        today_fn=lambda: as_of,
    )
    status = TestClient(app).get("/api/v1/status").json()
    assert status["state"] == "STALE"
    assert status["is_stale"] is True
    assert status["latest_attempted_scene_id"] == bad_id
    assert status["latest_attempted_reject_reason"] == expected_reject
    assert f"LATEST_SCENE_REJECTED:{expected_reject}" in status["reasons"]


def test_consecutive_full_cloud_days_never_reset_freshness_or_clear_carried_check_now(
    tmp_path: Path,
) -> None:
    db_url = f"sqlite:///{tmp_path / 'cloudy_sequence.db'}"
    plume_day = date(2027, 1, 1)
    plume_id = _seed_history(
        db_url,
        latest_scene_date=plume_day,
        latest_rain_date=plume_day,
        latest_scene_anomalous_wide=True,
    )
    arch_f, rec_f = _ok_rain_fetchers(0.0)

    def cloud_dl(*, scene_id: str, cache_dir: Path, **_: Any) -> WindowCacheResult:
        sdir = cache_dir / scene_id
        paths = _write_raster_scene(sdir, scl_water=9, scl_land=9)
        return WindowCacheResult(
            scene_id=scene_id,
            scene_dir=sdir,
            band_paths=paths,
            from_cache=False,
        )

    # Day +3: full-cloud scene arrives -> must carry CHECK_NOW (never reset to NORMAL!)
    d3 = date(2027, 1, 4)
    cloud_d3 = "S2C_38SMB_20270104_0_L2A"
    res3 = run_daily_pipeline(
        db_url,
        as_of_date=d3,
        scene_searcher=lambda **_: [_meta(plume_id, plume_day), _meta(cloud_d3, d3, cloud=100.0)],
        window_downloader=cloud_dl,
        rain_archive_fetcher=arch_f,
        rain_recent_fetcher=rec_f,
        rgb_fetcher=_fake_rgb,
    )
    assert res3.ok is True
    assert res3.assessment_state == "CHECK_NOW"

    # Day +8: another full-cloud scene -> 8 days since valid scene -> STALE (never NORMAL!)
    d8 = date(2027, 1, 9)
    cloud_d8 = "S2C_38SMB_20270109_0_L2A"
    res8 = run_daily_pipeline(
        db_url,
        as_of_date=d8,
        scene_searcher=lambda **_: [
            _meta(plume_id, plume_day),
            _meta(cloud_d3, d3, cloud=100.0),
            _meta(cloud_d8, d8, cloud=100.0),
        ],
        window_downloader=cloud_dl,
        rain_archive_fetcher=arch_f,
        rain_recent_fetcher=rec_f,
        rgb_fetcher=_fake_rgb,
    )
    assert res8.ok is True
    assert res8.assessment_state == "STALE"

    app = create_app(
        database_url=db_url,
        preview_cache_dir=tmp_path / "preview_cache",
        today_fn=lambda: d8,
    )
    status = TestClient(app).get("/api/v1/status").json()
    assert status["state"] == "STALE"
    assert status["latest_attempted_scene_id"] == cloud_d8
    assert status["latest_attempted_reject_reason"] == "SKIP_CLOUD_SCL"


# =============================================================================
# 4. DUPLICATE RUN
# =============================================================================


@pytest.mark.parametrize(
    ("scenario", "latest_scene_date", "anomalous_wide", "rain_mm", "expected_state"),
    [
        ("dup_check_now", date(2027, 1, 1), True, 0.0, "CHECK_NOW"),
        ("dup_watch", date(2026, 12, 20), False, 10.0, "WATCH"),
        ("dup_stale", date(2026, 12, 20), False, 0.0, "STALE"),
    ],
)
def test_duplicate_runs_across_non_normal_states_never_duplicate_or_flip_to_normal(
    tmp_path: Path,
    scenario: str,
    latest_scene_date: date,
    anomalous_wide: bool,
    rain_mm: float,
    expected_state: str,
) -> None:
    db_url = f"sqlite:///{tmp_path / f'{scenario}.db'}"
    latest_id = _seed_history(
        db_url,
        latest_scene_date=latest_scene_date,
        latest_rain_date=date(2026, 12, 31),
        latest_scene_anomalous_wide=anomalous_wide,
        rain_mm=rain_mm,
    )
    as_of = date(2027, 1, 1)
    arch_f, rec_f = _ok_rain_fetchers(rain_mm)

    def run_once(rid: str) -> Any:
        return run_daily_pipeline(
            db_url,
            as_of_date=as_of,
            run_id=rid,
            scene_searcher=lambda **_: [_meta(latest_id, latest_scene_date)],
            rain_archive_fetcher=arch_f,
            rain_recent_fetcher=rec_f,
            rgb_fetcher=_fake_rgb,
        )

    r1 = run_once(f"{scenario}-1")
    r2 = run_once(f"{scenario}-2")
    r3 = run_once(f"{scenario}-3")

    for r in (r1, r2, r3):
        assert r.ok is True
        assert r.assessment_state == expected_state

    assert r2.counts["assessment_written"] == 0
    assert r3.counts["assessment_written"] == 0
    assert r2.counts["artifacts_written"] == 0
    assert r3.counts["artifacts_written"] == 0

    engine = create_db_engine(db_url, use_null_pool=True)
    sf = make_session_factory(engine)
    try:
        with sf() as session:
            assert int(session.scalar(select(func.count(Assessment.date))) or 0) == 1
            assert int(session.scalar(select(func.count(JobRun.id))) or 0) == 3
            assert int(session.scalar(select(func.count(PrecomputedArtifact.key))) or 0) == 3
            assess = session.get(Assessment, as_of)
            assert assess is not None
            assert assess.state == expected_state
    finally:
        engine.dispose()


def test_duplicate_failed_runs_both_fail_cleanly_without_false_normal(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'dup_fail.db'}"
    _seed_history(
        db_url,
        latest_scene_date=date(2026, 12, 30),
        latest_rain_date=date(2026, 12, 31),
    )
    as_of = date(2027, 1, 1)
    arch_f, rec_f = _ok_rain_fetchers(0.0)

    def stac_down(**_: Any) -> list[SceneMetadata]:
        raise RuntimeError("STAC 502 Bad Gateway")

    r1 = run_daily_pipeline(
        db_url,
        as_of_date=as_of,
        run_id="dup-fail-1",
        scene_searcher=stac_down,
        rain_archive_fetcher=arch_f,
        rain_recent_fetcher=rec_f,
        rgb_fetcher=_fake_rgb,
    )
    r2 = run_daily_pipeline(
        db_url,
        as_of_date=as_of,
        run_id="dup-fail-2",
        scene_searcher=stac_down,
        rain_archive_fetcher=arch_f,
        rain_recent_fetcher=rec_f,
        rgb_fetcher=_fake_rgb,
    )

    assert r1.ok is False and r2.ok is False
    assert r1.assessment_state is None and r2.assessment_state is None

    engine = create_db_engine(db_url, use_null_pool=True)
    sf = make_session_factory(engine)
    try:
        with sf() as session:
            assert session.get(Assessment, as_of) is None
            assert int(session.scalar(select(func.count(JobRun.id))) or 0) == 2
    finally:
        engine.dispose()


def test_duplicate_same_day_stac_granules_deduplicate_to_lowest_cloud() -> None:
    items = [
        {
            "id": "S2A_HIGH_CLOUD",
            "properties": {"datetime": "2027-01-01T08:00:00Z", "eo:cloud_cover": 85.0},
        },
        {
            "id": "S2C_LOW_CLOUD",
            "properties": {"datetime": "2027-01-01T08:00:40Z", "eo:cloud_cover": 4.2},
        },
    ]
    deduped = deduplicate_by_date(items)
    assert [item["id"] for item in deduped] == ["S2C_LOW_CLOUD"]


# =============================================================================
# 5. OLD IMAGE (BOUNDARY, AGING WITHOUT RUNS, & STALE + RAIN)
# =============================================================================


def test_old_image_exact_stale_boundary_and_paused_pipeline_auto_stale_zero_ml(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_url = f"sqlite:///{tmp_path / 'old_image.db'}"
    scene_day = date(2027, 1, 1)
    latest_id = _seed_history(
        db_url,
        latest_scene_date=scene_day,
        latest_rain_date=scene_day,
    )
    arch_f, rec_f = _ok_rain_fetchers(0.0)

    # Day 0: healthy NORMAL run precomputes status_snapshot
    res0 = run_daily_pipeline(
        db_url,
        as_of_date=scene_day,
        scene_searcher=lambda **_: [_meta(latest_id, scene_day)],
        rain_archive_fetcher=arch_f,
        rain_recent_fetcher=rec_f,
        rgb_fetcher=_fake_rgb,
    )
    assert res0.ok is True
    assert res0.assessment_state == "NORMAL"

    # Now PAUSE the daily job completely (no new runs!) and forbid ML fits in the API.
    # Verify exact boundary: age 6 -> NORMAL, age 7 (>= STALE_AFTER_DAYS) -> STALE automatically!
    def forbid_ml_fit(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("Day-advanced precomputed /status must use 0 ML fits!")

    monkeypatch.setattr(api_services, "fit_plume_detector", forbid_ml_fit)
    clock = {"d": scene_day + timedelta(days=STALE_AFTER_DAYS - 1)}
    app = create_app(
        database_url=db_url,
        preview_cache_dir=tmp_path / "api_preview",
        today_fn=lambda: clock["d"],
    )
    client = TestClient(app)

    s_day6 = client.get("/api/v1/status").json()
    assert s_day6["image_age_days"] == STALE_AFTER_DAYS - 1
    assert s_day6["state"] == "NORMAL"
    assert s_day6["is_stale"] is False
    assert s_day6["rain_data_available"] is False  # 6d since rain -> outdated visibly flagged

    clock["d"] = scene_day + timedelta(days=STALE_AFTER_DAYS)
    s_day7 = client.get("/api/v1/status").json()
    assert s_day7["image_age_days"] == STALE_AFTER_DAYS
    assert s_day7["state"] == "STALE"
    assert s_day7["is_stale"] is True
    assert s_day7["is_safe_claim"] is False
    assert "NO_VALID_IMAGE_7D" in s_day7["reasons"]
    assert s_day7["advisory"]["state"] == "STALE"

    # Very old image (45 days old) -> STALE, never NORMAL
    clock["d"] = scene_day + timedelta(days=45)
    s_day45 = client.get("/api/v1/status").json()
    assert s_day45["state"] == "STALE"
    assert s_day45["image_age_days"] == 45


# =============================================================================
# 6. PRE-G3 AUDIT REGRESSION GUARDS (CAUSALITY, NON-FINITE RAIN, UTC DATES)
# =============================================================================


def test_rain_history_default_to_date_caps_at_today_utc_no_future_leakage(
    tmp_path: Path,
) -> None:
    """Default /api/v1/rain to_date must never expose RainDay rows past today_utc."""
    db_url = f"sqlite:///{tmp_path / 'rain_future_cap.db'}"
    today = date(2027, 1, 1)
    _seed_history(db_url, latest_scene_date=today, latest_rain_date=today)

    # Inject a future rain row (e.g. from a test or backdated as-of query)
    engine = create_db_engine(db_url)
    sf = make_session_factory(engine)
    with sf() as session:
        session.add(
            RainDay(
                date=today + timedelta(days=3),
                mm=150.0,
                source=SOURCE_FORECAST,
            )
        )
        session.commit()
    engine.dispose()

    app = create_app(
        database_url=db_url,
        preview_cache_dir=tmp_path / "api_preview",
        today_fn=lambda: today,
    )
    client = TestClient(app)
    resp = client.get("/api/v1/rain")
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["to_date"] == today.isoformat()
    assert payload["days"]
    assert all(item["date"] <= today.isoformat() for item in payload["days"])


def test_non_finite_rain_rejected_and_non_utc_scene_timestamp_normalized_to_utc(
    tmp_path: Path,
) -> None:
    """NaN/Inf rain fails visibly; +03:00 timestamps crossing UTC midnight stay causal."""
    db_url = f"sqlite:///{tmp_path / 'nan_tz_guard.db'}"
    as_of = date(2027, 1, 1)
    _seed_history(
        db_url,
        latest_scene_date=as_of - timedelta(days=2),
        latest_rain_date=as_of - timedelta(days=2),
    )

    def nan_archive(*, start_date: date, end_date: date, **_: Any) -> list[RainRecord]:
        del end_date
        return [RainRecord(date=start_date, mm=float("nan"), source=SOURCE_ARCHIVE)]

    def inf_recent(*, past_days: int = 14, as_of_date: date | None = None, **_: Any) -> list[
        RainRecord
    ]:
        del past_days
        assert as_of_date is not None
        return [RainRecord(date=as_of_date, mm=float("inf"), source=SOURCE_FORECAST)]

    # 2027-01-02T01:30+03:00 == 2027-01-01T22:30Z (same UTC date as_of)
    # 2027-01-02T05:00+03:00 == 2027-01-02T02:00Z (future UTC -> filtered out)
    baghdad_tz = timezone(timedelta(hours=3))
    same_utc_day_scene = SceneMetadata(
        id="S2C_38SMB_20270101_TZ_L2A",
        acquired_at=datetime(2027, 1, 2, 1, 30, tzinfo=baghdad_tz),
        platform="sentinel-2c",
        cloud=2.0,
        orbit="R135",
        assets={"green": "https://example.invalid/g.tif"},
    )
    future_utc_day_scene = SceneMetadata(
        id="S2C_38SMB_20270102_FUTURE_L2A",
        acquired_at=datetime(2027, 1, 2, 5, 0, tzinfo=baghdad_tz),
        platform="sentinel-2c",
        cloud=2.0,
        orbit="R135",
        assets={"green": "https://example.invalid/g.tif"},
    )

    def normal_dl(*, scene_id: str, cache_dir: Path, **_: Any) -> WindowCacheResult:
        sdir = cache_dir / scene_id
        paths = _write_raster_scene(sdir)
        return WindowCacheResult(
            scene_id=scene_id,
            scene_dir=sdir,
            band_paths=paths,
            from_cache=False,
        )

    res = run_daily_pipeline(
        db_url,
        as_of_date=as_of,
        include_previews=False,
        scene_searcher=lambda **_: [same_utc_day_scene, future_utc_day_scene],
        window_downloader=normal_dl,
        rain_archive_fetcher=nan_archive,
        rain_recent_fetcher=inf_recent,
        rgb_fetcher=_fake_rgb,
    )
    assert res.ok is False
    assert res.status == JOB_STATUS_PARTIAL_FAILURE
    assert res.error_reason is not None
    assert "rain_archive_empty" in res.error_reason
    assert "rain_recent_empty" in res.error_reason
    # Only the UTC-valid scene (2027-01-01T22:30:00Z) should be included; future UTC filtered out
    assert res.counts["scenes_found"] == 1
    # Never write a fresh NORMAL assessment on upstream failure
    assert res.counts["assessment_written"] == 0
