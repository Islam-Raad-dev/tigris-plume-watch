"""Offline tests for the stateless, idempotent daily pipeline & workflow (PRD F12, T4.1)."""

from __future__ import annotations

import subprocess
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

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
    DAILY_CRON_UTC,
    PREVIEW_OUT_SHAPE,
)
from tpw.db import (
    Assessment,
    Feature,
    JobRun,
    ModelRun,
    PrecomputedArtifact,
    PrecomputedPreview,
    RainDay,
    Scene,
    create_db_engine,
    make_session_factory,
    upgrade_database,
)
from tpw.ingest.rain import SOURCE_ARCHIVE, SOURCE_FORECAST, RainRecord
from tpw.ingest.sentinel2 import SceneMetadata, WindowCacheResult
from tpw.pipeline.daily import (
    JOB_STATUS_FAILED,
    JOB_STATUS_PARTIAL_FAILURE,
    JOB_STATUS_SUCCESS,
    format_step_summary_markdown,
    run_daily_pipeline,
    sanitize_error_text,
)
from tpw.process.features import F3_REQUIRED_BANDS, FEATURE_VERSION_F3
from tpw.process.screening import build_confluence_water_polygons

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[2]


def _write_synthetic_scene_bands(
    scene_dir: Path,
    *,
    up_g: float = 1000.0,
    up_r: float = 1100.0,
    dn_g: float = 980.0,
    dn_r: float = 1080.0,
    swir_val: float = 150.0,
    scl_val: int = 6,
) -> dict[str, Path]:
    """Write valid synthetic GeoTIFF bands over CONFLUENCE_BBOX for offline F3 extraction."""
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
    band_paths: dict[str, Path] = {}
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
        band_paths[name] = p
    return band_paths


def _fake_rgb_fetcher(
    assets: dict[str, str],
    *,
    bbox: tuple[float, float, float, float] = CONFLUENCE_BBOX,
    out_shape: tuple[int, int] = PREVIEW_OUT_SHAPE,
    timeout_seconds: float = 30.0,
    max_retries: int = 3,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    del assets, bbox, timeout_seconds, max_retries
    h, w = out_shape
    base = np.full((h, w), 1400.0, dtype=np.float32)
    return base, base * 0.9, base * 0.8


def _seed_neon_like_db(
    db_url: str,
    *,
    latest_scene_date: date = date(2026, 12, 23),
    latest_rain_date: date = date(2026, 12, 26),
    include_precomputed_preview: bool = True,
) -> tuple[str, dict[str, Any]]:
    """Seed a DB mirroring Neon (historical f3_v1 + rain + M1 metadata, NO local raster cache)."""
    upgrade_database(db_url, revision="head")
    engine = create_db_engine(db_url, use_null_pool=True)
    sf = make_session_factory(engine)
    rng = np.random.default_rng(42)

    try:
        with sf() as session:
            session.add(
                ModelRun(
                    id=ACTIVE_MODEL_RUN_ID,
                    params={"name": "M1", "algorithm": "IsolationForest", "n_estimators": 300},
                    train_range="2018-01-02..2026-12-23 (LOYO + causal past-only)",
                )
            )
            session.flush()

            # 35 normal historical scenes (including 1 April 2026 scene + latest_scene_date)
            # Notice cache_path points to a NON-EXISTENT local path to prove zero local dependency.
            hist_dates = [date(2025, 1, 5) + timedelta(days=10 * i) for i in range(30)]
            hist_dates.extend(
                [
                    date(2026, 3, 28),
                    date(2026, 4, 5),
                    date(2026, 12, 10),
                    latest_scene_date,
                ]
            )
            hist_dates = sorted(set(hist_dates))

            latest_id = ""
            latest_f3_snapshot: dict[str, Any] = {}
            for idx, d in enumerate(hist_dates):
                sid = f"S2A_38SMB_{d.strftime('%Y%m%d')}_0_L2A"
                dn_over_up = round(float(0.98 + rng.normal(0.0, 0.015)), 4)
                ndti_shift = round(float(0.0 + rng.normal(0.0, 0.01)), 4)
                f3_vals = {
                    "acquired_date": d.isoformat(),
                    "valid": True,
                    "reject_reason": None,
                    "up_px": 150,
                    "dn_px": 200,
                    "dn_over_up": dn_over_up,
                    "darkening_pct": round((1.0 - dn_over_up) * 100.0, 2),
                    "ndti_shift": ndti_shift,
                    "plume_width_fraction": 0.05,
                    "month": d.month,
                    "is_orbit_r135": idx % 2,
                    "b1_rain_alert": False,
                }
                session.add(
                    Scene(
                        id=sid,
                        acquired_at=datetime(d.year, d.month, d.day, 8, 0, tzinfo=UTC),
                        platform="sentinel-2a",
                        cloud=1.5,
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
                        cache_path=f"/nonexistent/local/machine/sentinel2_cache/{sid}",
                    )
                )
                session.flush()
                session.add(
                    Feature(
                        scene_id=sid,
                        version=FEATURE_VERSION_F3,
                        values=f3_vals,
                    )
                )
                if d == latest_scene_date:
                    latest_id = sid
                    latest_f3_snapshot = dict(f3_vals)

            # Seed daily rain up to latest_rain_date (including April 2026 + trailing Dec 2026)
            rain_start = latest_rain_date - timedelta(days=40)
            cur = rain_start
            while cur <= latest_rain_date:
                session.add(RainDay(date=cur, mm=0.0, source=SOURCE_ARCHIVE))
                cur += timedelta(days=1)

            if include_precomputed_preview:
                fake_png = b"\x89PNG\r\n\x1a\nOLD_PREVIEW_BYTES"
                for sid in (
                    "S2A_38SMB_20260328_0_L2A",
                    "S2A_38SMB_20260405_0_L2A",
                    latest_id,
                ):
                    session.add(
                        PrecomputedPreview(
                            scene_id=sid,
                            png_bytes=fake_png,
                            width_px=609,
                            height_px=718,
                            resolution_m=10,
                            bounds_wgs84=list(CONFLUENCE_BBOX),
                            size_bytes=len(fake_png),
                        )
                    )
            session.commit()
    finally:
        engine.dispose()

    return latest_id, latest_f3_snapshot


def _make_rain_fetchers(
    *,
    daily_mm: float = 0.0,
) -> tuple[Any, Any]:
    def archive_fetcher(
        *,
        start_date: date,
        end_date: date,
        timeout_seconds: float = 30.0,
        max_retries: int = 3,
    ) -> list[RainRecord]:
        del timeout_seconds, max_retries
        out: list[RainRecord] = []
        cur = start_date
        while cur <= end_date:
            out.append(RainRecord(date=cur, mm=daily_mm, source=SOURCE_ARCHIVE))
            cur += timedelta(days=1)
        return out

    def recent_fetcher(
        *,
        past_days: int = 14,
        as_of_date: date | None = None,
        timeout_seconds: float = 30.0,
        max_retries: int = 3,
    ) -> list[RainRecord]:
        del timeout_seconds, max_retries
        assert as_of_date is not None
        out: list[RainRecord] = []
        for offset in range(past_days, -1, -1):
            d = as_of_date - timedelta(days=offset)
            out.append(RainRecord(date=d, mm=daily_mm, source=SOURCE_FORECAST))
        return out

    return archive_fetcher, recent_fetcher


def _scene_meta(scene_id: str, d: date, *, cloud: float = 2.0) -> SceneMetadata:
    return SceneMetadata(
        id=scene_id,
        acquired_at=datetime(d.year, d.month, d.day, 8, 0, 40, tzinfo=UTC),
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


def test_daily_pipeline_end_to_end_idempotent_and_preserves_history(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_url = f"sqlite:///{tmp_path / 'neon_sim.db'}"
    old_latest_id, old_latest_f3 = _seed_neon_like_db(
        db_url,
        latest_scene_date=date(2026, 12, 23),
        latest_rain_date=date(2026, 12, 26),
    )

    as_of = date(2027, 1, 1)
    new_scene_id = "S2C_38SMB_20270101_0_L2A"
    downloaded_ids: list[str] = []
    downloaded_bands: list[tuple[str, ...]] = []

    def searcher(*, start_date: str, end_date: str, **_: Any) -> list[SceneMetadata]:
        assert date.fromisoformat(end_date) <= as_of
        assert date.fromisoformat(start_date) <= date(2026, 12, 23)
        return [
            _scene_meta(old_latest_id, date(2026, 12, 23)),
            _scene_meta(new_scene_id, as_of),
            # Future scene must be defensively ignored
            _scene_meta("S2C_38SMB_20270102_0_L2A", date(2027, 1, 2)),
        ]

    def downloader(
        *,
        scene_id: str,
        assets: dict[str, str],
        cache_dir: Path,
        bands: tuple[str, ...],
        **_: Any,
    ) -> WindowCacheResult:
        del assets
        downloaded_ids.append(scene_id)
        downloaded_bands.append(tuple(bands))
        scene_dir = cache_dir / scene_id
        paths = _write_synthetic_scene_bands(scene_dir)
        return WindowCacheResult(
            scene_id=scene_id,
            scene_dir=scene_dir,
            band_paths=paths,
            from_cache=False,
        )

    arch_f, rec_f = _make_rain_fetchers(daily_mm=0.0)
    fixed_t1 = datetime(2027, 1, 1, 15, 17, 10, tzinfo=UTC)

    res1 = run_daily_pipeline(
        db_url,
        as_of_date=as_of,
        trigger="workflow_dispatch",
        run_id="run-1",
        scene_searcher=searcher,
        window_downloader=downloader,
        rain_archive_fetcher=arch_f,
        rain_recent_fetcher=rec_f,
        rgb_fetcher=_fake_rgb_fetcher,
        now_fn=lambda: fixed_t1,
    )

    assert res1.ok is True
    assert res1.status == JOB_STATUS_SUCCESS
    assert res1.assessment_state == "NORMAL"
    assert res1.error_reason is None
    assert res1.counts["scenes_found"] == 2
    assert res1.counts["scenes_skipped_existing"] == 1
    assert res1.counts["scenes_new"] == 1
    assert res1.counts["scenes_valid"] == 1
    assert res1.counts["features_written"] == 1
    assert res1.counts["assessment_written"] == 1
    assert res1.counts["artifacts_written"] == 3
    assert res1.counts["previews_written"] == 1
    assert res1.counts["previews_pruned"] == 1  # old 2026-12-23 preview pruned
    assert downloaded_ids == [new_scene_id]
    assert downloaded_bands == [F3_REQUIRED_BANDS]

    # Verify DB state: historical f3_v1 untouched, cache_path=None, April previews kept
    engine = create_db_engine(db_url, use_null_pool=True)
    sf = make_session_factory(engine)
    try:
        with sf() as session:
            old_f3 = session.get(Feature, (old_latest_id, FEATURE_VERSION_F3))
            assert old_f3 is not None
            assert old_f3.values == old_latest_f3

            new_scene = session.get(Scene, new_scene_id)
            assert new_scene is not None
            assert new_scene.valid is True
            assert new_scene.reject_reason is None
            assert new_scene.cache_path is None  # ephemeral runner path never persisted
            assert session.get(Scene, "S2C_38SMB_20270102_0_L2A") is None

            # Curated previews: 2026-03-28 + 2026-04-05 + new latest (2026-12-23 pruned)
            prev_ids = set(session.scalars(select(PrecomputedPreview.scene_id)).all())
            assert prev_ids == {
                "S2A_38SMB_20260328_0_L2A",
                "S2A_38SMB_20260405_0_L2A",
                new_scene_id,
            }

            assess = session.get(Assessment, as_of)
            assert assess is not None
            assert assess.state == "NORMAL"
            assert assess.scene_id == new_scene_id
            assert assess.model_run_id == ACTIVE_MODEL_RUN_ID

            run1_row = session.get(JobRun, "run-1")
            assert run1_row is not None
            assert run1_row.status == JOB_STATUS_SUCCESS
            assert run1_row.started_at == fixed_t1
            assert run1_row.finished_at == fixed_t1
            assert run1_row.counts["scenes_new"] == 1

            counts_after_run1 = {
                "scene": int(session.scalar(select(func.count(Scene.id))) or 0),
                "feature": int(session.scalar(select(func.count(Feature.scene_id))) or 0),
                "rain_day": int(session.scalar(select(func.count(RainDay.date))) or 0),
                "assessment": int(session.scalar(select(func.count(Assessment.date))) or 0),
                "artifact": int(session.scalar(select(func.count(PrecomputedArtifact.key))) or 0),
                "preview": int(
                    session.scalar(select(func.count(PrecomputedPreview.scene_id))) or 0
                ),
            }
    finally:
        engine.dispose()

    # API reads the updated precomputed snapshots with ZERO IsolationForest fits
    def forbid_ml_fit(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("API must serve precomputed status/replay with 0 ML fits!")

    monkeypatch.setattr(api_services, "fit_plume_detector", forbid_ml_fit)
    app = create_app(
        database_url=db_url,
        preview_cache_dir=tmp_path / "api_preview_cache",
        today_fn=lambda: as_of,
    )
    client = TestClient(app)
    status_after_run1 = client.get("/api/v1/status").json()
    health_after_run1 = client.get("/api/v1/health").json()
    assert status_after_run1["state"] == "NORMAL"
    assert status_after_run1["latest_valid_scene_id"] == new_scene_id
    assert health_after_run1["latest_assessment_date"] == as_of.isoformat()
    assert health_after_run1["latest_rain_date"] == as_of.isoformat()

    # Run a SECOND time on the same day -> 100% idempotent, 0 duplicates, 0 result changes
    fixed_t2 = datetime(2027, 1, 1, 16, 0, 0, tzinfo=UTC)
    res2 = run_daily_pipeline(
        db_url,
        as_of_date=as_of,
        trigger="schedule",
        run_id="run-2",
        scene_searcher=searcher,
        window_downloader=downloader,
        rain_archive_fetcher=arch_f,
        rain_recent_fetcher=rec_f,
        rgb_fetcher=_fake_rgb_fetcher,
        now_fn=lambda: fixed_t2,
    )
    assert res2.ok is True
    assert res2.assessment_state == "NORMAL"
    assert res2.counts["scenes_new"] == 0
    assert res2.counts["scenes_skipped_existing"] == 2
    assert res2.counts["features_written"] == 0
    assert res2.counts["rain_inserted"] == 0
    assert res2.counts["rain_updated"] == 0
    assert res2.counts["assessment_written"] == 0
    assert res2.counts["artifacts_written"] == 0
    assert res2.counts["artifacts_skipped"] == 3
    assert res2.counts["previews_written"] == 0
    assert res2.counts["previews_pruned"] == 0
    assert downloaded_ids == [new_scene_id]  # never re-downloaded

    engine2 = create_db_engine(db_url, use_null_pool=True)
    sf2 = make_session_factory(engine2)
    try:
        with sf2() as session:
            counts_after_run2 = {
                "scene": int(session.scalar(select(func.count(Scene.id))) or 0),
                "feature": int(session.scalar(select(func.count(Feature.scene_id))) or 0),
                "rain_day": int(session.scalar(select(func.count(RainDay.date))) or 0),
                "assessment": int(session.scalar(select(func.count(Assessment.date))) or 0),
                "artifact": int(session.scalar(select(func.count(PrecomputedArtifact.key))) or 0),
                "preview": int(
                    session.scalar(select(func.count(PrecomputedPreview.scene_id))) or 0
                ),
            }
            assert counts_after_run2 == counts_after_run1
            assert int(session.scalar(select(func.count(JobRun.id))) or 0) == 2
    finally:
        engine2.dispose()

    assert client.get("/api/v1/status").json() == status_after_run1


def test_daily_pipeline_detects_wide_dark_plume_check_now(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'plume.db'}"
    old_latest_id, _ = _seed_neon_like_db(db_url, latest_scene_date=date(2026, 12, 23))
    as_of = date(2027, 1, 1)
    plume_scene_id = "S2C_38SMB_20270101_0_L2A"

    def searcher(**_: Any) -> list[SceneMetadata]:
        return [
            _scene_meta(old_latest_id, date(2026, 12, 23)),
            _scene_meta(plume_scene_id, as_of),
        ]

    def dark_plume_downloader(*, scene_id: str, cache_dir: Path, **_: Any) -> WindowCacheResult:
        scene_dir = cache_dir / scene_id
        # Wide dark downstream plume (~0.50 dn/up, elevated NDTI shift) across full channel
        paths = _write_synthetic_scene_bands(
            scene_dir,
            up_g=1000.0,
            up_r=1000.0,
            dn_g=450.0,
            dn_r=580.0,
            swir_val=150.0,
            scl_val=6,
        )
        return WindowCacheResult(
            scene_id=scene_id,
            scene_dir=scene_dir,
            band_paths=paths,
            from_cache=False,
        )

    arch_f, rec_f = _make_rain_fetchers(daily_mm=0.0)
    res = run_daily_pipeline(
        db_url,
        as_of_date=as_of,
        scene_searcher=searcher,
        window_downloader=dark_plume_downloader,
        rain_archive_fetcher=arch_f,
        rain_recent_fetcher=rec_f,
        rgb_fetcher=_fake_rgb_fetcher,
    )

    assert res.ok is True
    assert res.assessment_state == "CHECK_NOW"

    app = create_app(
        database_url=db_url,
        preview_cache_dir=tmp_path / "api_preview",
        today_fn=lambda: as_of,
    )
    status = TestClient(app).get("/api/v1/status").json()
    assert status["state"] == "CHECK_NOW"
    assert status["is_anomalous"] is True
    assert status["is_wide"] is True
    assert status["eta"] is not None


def test_daily_pipeline_heavy_rain_triggers_watch_even_when_image_stale(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'watch.db'}"
    old_latest_id, _ = _seed_neon_like_db(
        db_url,
        latest_scene_date=date(2026, 12, 20),  # 12d old -> stale imagery
        latest_rain_date=date(2026, 12, 26),
    )
    as_of = date(2027, 1, 1)
    # 10 mm/day across 17 days -> 170 mm >= 100 mm F6 rain trigger
    arch_f, rec_f = _make_rain_fetchers(daily_mm=10.0)

    res = run_daily_pipeline(
        db_url,
        as_of_date=as_of,
        scene_searcher=lambda **_: [_scene_meta(old_latest_id, date(2026, 12, 20))],
        rain_archive_fetcher=arch_f,
        rain_recent_fetcher=rec_f,
        rgb_fetcher=_fake_rgb_fetcher,
    )

    assert res.ok is True
    assert res.assessment_state == "WATCH"
    assert res.counts["assessment_written"] == 1

    app = create_app(
        database_url=db_url,
        preview_cache_dir=tmp_path / "api_preview",
        today_fn=lambda: as_of,
    )
    status = TestClient(app).get("/api/v1/status").json()
    assert status["state"] == "WATCH"
    assert status["rain_flag_active"] is True
    assert status["is_stale"] is True
    assert "IMAGE_STALE_DURING_WATCH" in status["reasons"]


def test_full_cloud_scene_and_old_image_yield_stale_with_visible_rejection(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'cloud.db'}"
    old_latest_id, _ = _seed_neon_like_db(db_url, latest_scene_date=date(2026, 12, 20))
    as_of = date(2027, 1, 1)  # 12 days after last valid scene (>= 7d STALE)
    cloudy_id = "S2C_38SMB_20270101_0_L2A"

    def searcher(**_: Any) -> list[SceneMetadata]:
        return [
            _scene_meta(old_latest_id, date(2026, 12, 20)),
            _scene_meta(cloudy_id, as_of, cloud=98.5),
        ]

    def cloudy_downloader(*, scene_id: str, cache_dir: Path, **_: Any) -> WindowCacheResult:
        scene_dir = cache_dir / scene_id
        # SCL = 9 (CloudHighProb) across the river corridor -> SKIP_CLOUD_SCL
        paths = _write_synthetic_scene_bands(scene_dir, scl_val=9)
        return WindowCacheResult(
            scene_id=scene_id,
            scene_dir=scene_dir,
            band_paths=paths,
            from_cache=False,
        )

    arch_f, rec_f = _make_rain_fetchers(daily_mm=0.0)
    res = run_daily_pipeline(
        db_url,
        as_of_date=as_of,
        scene_searcher=searcher,
        window_downloader=cloudy_downloader,
        rain_archive_fetcher=arch_f,
        rain_recent_fetcher=rec_f,
        rgb_fetcher=_fake_rgb_fetcher,
    )

    assert res.ok is True
    assert res.assessment_state == "STALE"
    assert res.counts["scenes_invalid_screened"] == 1
    assert res.counts["scenes_valid"] == 0

    app = create_app(
        database_url=db_url,
        preview_cache_dir=tmp_path / "api_preview",
        today_fn=lambda: as_of,
    )
    status = TestClient(app).get("/api/v1/status").json()
    assert status["state"] == "STALE"
    assert status["is_stale"] is True
    assert status["latest_attempted_scene_id"] == cloudy_id
    assert status["latest_attempted_reject_reason"] == "SKIP_CLOUD_SCL"
    assert status["latest_attempted_reject_reason_ar"] == "غيوم تغطي ممر النهر"
    assert "NO_VALID_IMAGE_7D" in status["reasons"]
    assert "LATEST_SCENE_REJECTED:SKIP_CLOUD_SCL" in status["reasons"]


def test_empty_db_and_empty_stac_yields_stale_never_normal(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'empty.db'}"
    as_of = date(2027, 1, 1)
    arch_f, rec_f = _make_rain_fetchers(daily_mm=0.0)

    res = run_daily_pipeline(
        db_url,
        as_of_date=as_of,
        scene_searcher=lambda **_: [],
        rain_archive_fetcher=arch_f,
        rain_recent_fetcher=rec_f,
        rgb_fetcher=_fake_rgb_fetcher,
    )

    assert res.ok is True
    assert res.assessment_state == "STALE"
    assert res.counts["scenes_found"] == 0

    app = create_app(
        database_url=db_url,
        preview_cache_dir=tmp_path / "api_preview",
        today_fn=lambda: as_of,
    )
    status = TestClient(app).get("/api/v1/status").json()
    assert status["state"] == "STALE"
    assert "NO_VALID_IMAGE_EVER" in status["reasons"]


def test_stac_source_down_never_writes_false_normal_and_fails_visibly(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'stac_down.db'}"
    # Fresh valid scene 2 days ago (would otherwise evaluate NORMAL)
    _seed_neon_like_db(
        db_url,
        latest_scene_date=date(2026, 12, 30),
        latest_rain_date=date(2026, 12, 31),
    )
    as_of = date(2027, 1, 1)
    arch_f, rec_f = _make_rain_fetchers(daily_mm=0.0)

    def broken_stac(**_: Any) -> list[SceneMetadata]:
        raise RuntimeError("Element 84 STAC HTTP 503 Service Unavailable")

    res = run_daily_pipeline(
        db_url,
        as_of_date=as_of,
        run_id="stac-down-1",
        scene_searcher=broken_stac,
        rain_archive_fetcher=arch_f,
        rain_recent_fetcher=rec_f,
        rgb_fetcher=_fake_rgb_fetcher,
    )

    assert res.ok is False
    assert res.status == JOB_STATUS_PARTIAL_FAILURE
    assert res.assessment_state is None
    assert res.counts["assessment_written"] == 0
    assert res.error_reason is not None
    assert "sentinel2_search_error" in res.error_reason

    engine = create_db_engine(db_url, use_null_pool=True)
    sf = make_session_factory(engine)
    try:
        with sf() as session:
            assert session.get(Assessment, as_of) is None
            job = session.get(JobRun, "stac-down-1")
            assert job is not None
            assert job.status == JOB_STATUS_PARTIAL_FAILURE
            assert job.assessment_state is None
            assert job.finished_at is not None
            assert job.error_reason is not None
    finally:
        engine.dispose()


def test_stac_anomalous_empty_result_with_recent_scene_never_writes_false_normal(
    tmp_path: Path,
) -> None:
    db_url = f"sqlite:///{tmp_path / 'stac_empty_anom.db'}"
    _seed_neon_like_db(
        db_url,
        latest_scene_date=date(2026, 12, 30),
        latest_rain_date=date(2026, 12, 31),
    )
    as_of = date(2027, 1, 1)
    arch_f, rec_f = _make_rain_fetchers(daily_mm=0.0)

    res = run_daily_pipeline(
        db_url,
        as_of_date=as_of,
        scene_searcher=lambda **_: [],
        rain_archive_fetcher=arch_f,
        rain_recent_fetcher=rec_f,
        rgb_fetcher=_fake_rgb_fetcher,
    )

    assert res.ok is False
    assert res.status == JOB_STATUS_PARTIAL_FAILURE
    assert res.assessment_state is None
    assert res.error_reason is not None
    assert "sentinel2_empty_anomaly" in res.error_reason


def test_rain_source_down_records_failure_and_keeps_rain_unavailability_visible(
    tmp_path: Path,
) -> None:
    db_url = f"sqlite:///{tmp_path / 'rain_down.db'}"
    old_latest_id, _ = _seed_neon_like_db(
        db_url,
        latest_scene_date=date(2026, 12, 20),  # 12d old -> STALE
        latest_rain_date=date(2026, 12, 25),   # 7d old -> outdated rain
    )
    as_of = date(2027, 1, 1)

    def broken_rain(**_: Any) -> list[RainRecord]:
        raise TimeoutError("Open-Meteo request timed out")

    res = run_daily_pipeline(
        db_url,
        as_of_date=as_of,
        scene_searcher=lambda **_: [_scene_meta(old_latest_id, date(2026, 12, 20))],
        rain_archive_fetcher=broken_rain,
        rain_recent_fetcher=broken_rain,
        rgb_fetcher=_fake_rgb_fetcher,
    )

    assert res.ok is False
    assert res.status == JOB_STATUS_PARTIAL_FAILURE
    assert res.assessment_state == "STALE"
    assert res.error_reason is not None
    assert "rain_archive_error" in res.error_reason
    assert "rain_recent_error" in res.error_reason

    app = create_app(
        database_url=db_url,
        preview_cache_dir=tmp_path / "api_preview",
        today_fn=lambda: as_of,
    )
    status = TestClient(app).get("/api/v1/status").json()
    assert status["state"] == "STALE"
    assert status["rain_data_available"] is False
    assert "RAIN_DATA_UNAVAILABLE" in status["reasons"]


def test_all_sources_down_sets_failed_status_and_never_normal(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'all_down.db'}"
    _seed_neon_like_db(
        db_url,
        latest_scene_date=date(2026, 12, 30),
        latest_rain_date=date(2026, 12, 31),
    )
    as_of = date(2027, 1, 1)

    def boom(**_: Any) -> Any:
        raise ConnectionError("network unreachable")

    res = run_daily_pipeline(
        db_url,
        as_of_date=as_of,
        scene_searcher=boom,
        rain_archive_fetcher=boom,
        rain_recent_fetcher=boom,
        rgb_fetcher=_fake_rgb_fetcher,
    )

    assert res.ok is False
    assert res.status == JOB_STATUS_FAILED
    assert res.assessment_state is None
    assert res.counts["assessment_written"] == 0


def test_scene_download_failure_then_automatic_retry_recovery(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'retry.db'}"
    old_latest_id, _ = _seed_neon_like_db(
        db_url,
        latest_scene_date=date(2026, 12, 30),
        latest_rain_date=date(2026, 12, 31),
    )
    as_of = date(2027, 1, 1)
    new_id = "S2C_38SMB_20270101_0_L2A"
    arch_f, rec_f = _make_rain_fetchers(daily_mm=0.0)

    def searcher(**_: Any) -> list[SceneMetadata]:
        return [
            _scene_meta(old_latest_id, date(2026, 12, 30)),
            _scene_meta(new_id, as_of),
        ]

    def failing_dl(**_: Any) -> WindowCacheResult:
        raise RuntimeError("S3 HTTP 502 Bad Gateway")

    res_fail = run_daily_pipeline(
        db_url,
        as_of_date=as_of,
        run_id="retry-fail",
        scene_searcher=searcher,
        window_downloader=failing_dl,
        rain_archive_fetcher=arch_f,
        rain_recent_fetcher=rec_f,
        rgb_fetcher=_fake_rgb_fetcher,
    )
    assert res_fail.ok is False
    assert res_fail.status == JOB_STATUS_PARTIAL_FAILURE
    assert res_fail.assessment_state is None  # no false NORMAL on download failure
    assert res_fail.counts["scenes_failed"] == 1

    # Verify Arabic translation of ingest_error on /api/v1/status
    app = create_app(
        database_url=db_url,
        preview_cache_dir=tmp_path / "api_preview",
        today_fn=lambda: as_of,
    )
    status_mid = TestClient(app).get("/api/v1/status").json()
    assert status_mid["latest_attempted_scene_id"] == new_id
    assert status_mid["latest_attempted_reject_reason"].startswith("ingest_error:")
    assert status_mid["latest_attempted_reject_reason_ar"] == "تعذّر قراءة بيانات الصورة الفضائية"

    def ok_dl(*, scene_id: str, cache_dir: Path, **_: Any) -> WindowCacheResult:
        scene_dir = cache_dir / scene_id
        paths = _write_synthetic_scene_bands(scene_dir)
        return WindowCacheResult(
            scene_id=scene_id,
            scene_dir=scene_dir,
            band_paths=paths,
            from_cache=False,
        )

    res_ok = run_daily_pipeline(
        db_url,
        as_of_date=as_of,
        run_id="retry-ok",
        scene_searcher=searcher,
        window_downloader=ok_dl,
        rain_archive_fetcher=arch_f,
        rain_recent_fetcher=rec_f,
        rgb_fetcher=_fake_rgb_fetcher,
    )
    assert res_ok.ok is True
    assert res_ok.status == JOB_STATUS_SUCCESS
    assert res_ok.assessment_state == "NORMAL"
    assert res_ok.counts["scenes_retried"] == 1
    assert res_ok.counts["scenes_failed"] == 0
    assert res_ok.counts["features_written"] == 1


def test_preview_fetch_error_marks_partial_failure_while_preserving_existing_previews(
    tmp_path: Path,
) -> None:
    db_url = f"sqlite:///{tmp_path / 'preview_err.db'}"
    old_latest_id, _ = _seed_neon_like_db(db_url, latest_scene_date=date(2026, 12, 23))
    as_of = date(2027, 1, 1)
    new_id = "S2C_38SMB_20270101_0_L2A"
    arch_f, rec_f = _make_rain_fetchers(daily_mm=0.0)

    def ok_dl(*, scene_id: str, cache_dir: Path, **_: Any) -> WindowCacheResult:
        scene_dir = cache_dir / scene_id
        paths = _write_synthetic_scene_bands(scene_dir)
        return WindowCacheResult(
            scene_id=scene_id,
            scene_dir=scene_dir,
            band_paths=paths,
            from_cache=False,
        )

    def broken_rgb(*args: Any, **kwargs: Any) -> Any:
        del args, kwargs
        raise PreviewFetchError("S3 503 fetching B04.tif")

    res = run_daily_pipeline(
        db_url,
        as_of_date=as_of,
        scene_searcher=lambda **_: [
            _scene_meta(old_latest_id, date(2026, 12, 23)),
            _scene_meta(new_id, as_of),
        ],
        window_downloader=ok_dl,
        rain_archive_fetcher=arch_f,
        rain_recent_fetcher=rec_f,
        rgb_fetcher=broken_rgb,
    )

    assert res.ok is False
    assert res.status == JOB_STATUS_PARTIAL_FAILURE
    assert res.error_reason is not None
    assert "preview_precompute_error" in res.error_reason

    # Existing curated previews were NOT pruned when new preview render failed
    engine = create_db_engine(db_url, use_null_pool=True)
    sf = make_session_factory(engine)
    try:
        with sf() as session:
            prev_ids = set(session.scalars(select(PrecomputedPreview.scene_id)).all())
            assert old_latest_id in prev_ids
            assert "S2A_38SMB_20260405_0_L2A" in prev_ids
    finally:
        engine.dispose()


def test_sanitize_error_text_never_leaks_database_passwords_or_secrets(tmp_path: Path) -> None:
    secret_url = (
        "postgresql://neondb_owner:Super%40Secret%25Pass99@ep-demo-pooler."
        "eu-central-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require"
    )
    raw = (
        f"Connection failed for {secret_url} with decoded Super@Secret%Pass99 "
        "and secondary postgres://u:OtherSecret@db.example.com/app"
    )
    safe = sanitize_error_text(raw, database_url=secret_url)
    assert "Super@Secret%Pass99" not in safe
    assert "Super%40Secret%25Pass99" not in safe
    assert "OtherSecret" not in safe
    assert "***" in safe

    # Summary markdown also never leaks secrets
    summary = format_step_summary_markdown(
        run_daily_pipeline(
            f"sqlite:///{tmp_path / 'redact.db'}",
            as_of_date=date(2027, 1, 1),
            scene_searcher=lambda **_: (_ for _ in ()).throw(RuntimeError(raw)),
            rain_archive_fetcher=lambda **_: [],
            rain_recent_fetcher=lambda **_: [],
            rgb_fetcher=_fake_rgb_fetcher,
        )
    )
    assert "OtherSecret" not in summary
    assert "### Error reason" in summary


def test_cli_entrypoint_exits_nonzero_on_failure_and_writes_summary(tmp_path: Path) -> None:
    summary_path = tmp_path / "step_summary.md"
    proc = subprocess.run(
        [
            sys.executable,
            str(BACKEND_ROOT / "scripts" / "run_daily_job.py"),
            "--as-of-date",
            "2027-01-01",
            "--summary-file",
            str(summary_path),
        ],
        env={
            "TPW_DATABASE_URL": "postgresql://baduser:TopSecretPass@127.0.0.1:1/nonexistent",
            "TPW_HTTP_TIMEOUT_SECONDS": "1",
            "TPW_HTTP_MAX_RETRIES": "0",
            "PATH": "",
        },
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 1
    assert "TopSecretPass" not in proc.stdout
    assert "TopSecretPass" not in proc.stderr
    assert summary_path.is_file()
    summary_text = summary_path.read_text(encoding="utf-8")
    assert "TopSecretPass" not in summary_text
    assert "`failed`" in summary_text


def test_daily_workflow_yaml_contract_schedule_secrets_and_visible_failure() -> None:
    wf_path = REPO_ROOT / ".github" / "workflows" / "daily-pipeline.yml"
    assert wf_path.is_file()
    content = wf_path.read_text(encoding="utf-8")

    # Schedule & manual dispatch
    assert f'cron: "{DAILY_CRON_UTC}"' in content
    assert "workflow_dispatch:" in content
    assert "as_of_date:" in content

    # Least privilege & non-cancelling concurrency
    assert "contents: read" in content
    assert "cancel-in-progress: false" in content

    # Secret wiring & zero secret leaks or external web-service dependency
    assert "${{ secrets.TPW_DATABASE_URL }}" in content
    assert "python backend/scripts/run_daily_job.py" in content
    assert "postgresql://" not in content
    assert "neon.tech" not in content
    assert "onrender.com" not in content
    assert "telegram" not in content.lower()
    # Must fail visibly (never swallow failures)
    assert "continue-on-error: true" not in content
