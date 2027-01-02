"""Offline tests for Sentinel-2 STAC search, windowed COG caching, and idempotent ingest (T1.2)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.transform import from_bounds as transform_from_bounds

from tpw.config import CONFLUENCE_BBOX
from tpw.db import Scene, create_db_engine, make_session_factory, upgrade_database
from tpw.ingest.sentinel2 import (
    DEFAULT_BANDS,
    deduplicate_by_date,
    download_scene_window,
    ingest_scenes,
    load_catalog_json,
    parse_stac_item,
    search_sentinel2_scenes,
)


def _write_synthetic_utm_geotiff(
    path: Path,
    values: np.ndarray,
    *,
    bbox_wgs84: tuple[float, float, float, float],
    crs: str = "EPSG:32638",
) -> Path:
    """Write a synthetic single-band GeoTIFF covering a buffered area around bbox_wgs84."""
    tr = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
    x0, y0 = tr.transform(bbox_wgs84[0], bbox_wgs84[1])
    x1, y1 = tr.transform(bbox_wgs84[2], bbox_wgs84[3])
    pad_x = (x1 - x0) * 0.25
    pad_y = (y1 - y0) * 0.25
    height, width = values.shape
    transform = transform_from_bounds(x0 - pad_x, y0 - pad_y, x1 + pad_x, y1 + pad_y, width, height)
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=height,
        width=width,
        count=1,
        dtype=values.dtype,
        crs=crs,
        transform=transform,
    ) as dst:
        dst.write(values, 1)
    return path


def _make_stac_item(
    scene_id: str,
    dt_iso: str,
    *,
    cloud: float = 2.5,
    platform: str = "sentinel-2a",
    product_uri: str | None = None,
    assets: dict[str, dict[str, str]] | None = None,
) -> dict[str, Any]:
    return {
        "id": scene_id,
        "properties": {
            "datetime": dt_iso,
            "platform": platform,
            "eo:cloud_cover": cloud,
            "s2:product_uri": product_uri
            or f"S2A_MSIL2A_20260405T074621_N0511_R092_T38SMB_{scene_id}.SAFE",
        },
        "assets": assets or {"green": {"href": "https://example.test/B03.tif"}},
    }


def test_parse_stac_item_extracts_utc_orbit_and_assets() -> None:
    item = _make_stac_item(
        "S2C_38SMB_20260405_0_L2A",
        "2026-04-05T07:50:53.153000Z",
        cloud=1.4,
        platform="sentinel-2c",
        product_uri="S2C_MSIL2A_20260405T074331_N0511_R135_T38SMB_20260405T105808.SAFE",
        assets={
            "green": {"href": "https://example.test/B03.tif"},
            "red": {"href": "https://example.test/B04.tif"},
            "nir": {"href": "https://example.test/B08.tif"},
            "scl": {"href": "https://example.test/SCL.tif"},
            "thumbnail": {"href": "https://example.test/thumb.jpg"},
        },
    )

    meta = parse_stac_item(item)
    assert meta.id == "S2C_38SMB_20260405_0_L2A"
    assert meta.acquired_at == datetime(2026, 4, 5, 7, 50, 53, 153000, tzinfo=UTC)
    assert meta.platform == "sentinel-2c"
    assert meta.cloud == 1.4
    assert meta.orbit == "R135"
    assert set(meta.assets.keys()) == {"green", "red", "nir", "scl"}


def test_deduplicate_by_date_keeps_lowest_cloud_in_order() -> None:
    items = [
        _make_stac_item("S2A_DAY2", "2026-04-07T07:50:00Z", cloud=5.0),
        _make_stac_item("S2A_DAY1_CLOUDY", "2026-04-05T07:50:00Z", cloud=18.0),
        _make_stac_item("S2B_DAY1_CLEAR", "2026-04-05T07:55:00Z", cloud=1.2),
    ]

    deduped = deduplicate_by_date(items)
    assert [item["id"] for item in deduped] == ["S2B_DAY1_CLEAR", "S2A_DAY2"]


def test_search_sentinel2_scenes_handles_pagination_and_retries() -> None:
    calls = {"count": 0}
    sleeps: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        if calls["count"] == 1:
            return httpx.Response(503, json={"error": "temporary"})
        payload = json.loads(request.content.decode("utf-8"))
        if payload.get("next") == "page2":
            return httpx.Response(
                200,
                json={
                    "features": [
                        _make_stac_item("S2B_20260407", "2026-04-07T07:50:00Z", cloud=2.0),
                    ],
                    "links": [],
                },
            )
        return httpx.Response(
            200,
            json={
                "features": [
                    _make_stac_item("S2A_20260405", "2026-04-05T07:50:00Z", cloud=1.0),
                ],
                "links": [
                    {
                        "rel": "next",
                        "method": "POST",
                        "href": str(request.url),
                        "body": {**payload, "next": "page2"},
                    }
                ],
            },
        )

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        scenes = search_sentinel2_scenes(
            start_date="2026-04-01",
            end_date="2026-04-10",
            client=client,
            max_retries=2,
            sleep_fn=sleeps.append,
        )

    assert [s.id for s in scenes] == ["S2A_20260405", "S2B_20260407"]
    assert calls["count"] == 3
    assert len(sleeps) == 1


def test_download_scene_window_caches_locally_and_uses_nearest_for_scl(tmp_path: Path) -> None:
    src_dir = tmp_path / "source_cogs"
    src_dir.mkdir()
    cache_dir = tmp_path / "cache"

    green_arr = np.full((64, 64), 1200, dtype=np.uint16)
    red_arr = np.full((64, 64), 1100, dtype=np.uint16)
    nir_arr = np.full((64, 64), 800, dtype=np.uint16)
    scl_arr = np.zeros((64, 64), dtype=np.uint8)
    scl_arr[:, :32] = 6  # water class
    scl_arr[:, 32:] = 9  # high-probability cloud class

    assets = {
        "green": str(
            _write_synthetic_utm_geotiff(src_dir / "B03.tif", green_arr, bbox_wgs84=CONFLUENCE_BBOX)
        ),
        "red": str(
            _write_synthetic_utm_geotiff(src_dir / "B04.tif", red_arr, bbox_wgs84=CONFLUENCE_BBOX)
        ),
        "nir": str(
            _write_synthetic_utm_geotiff(src_dir / "B08.tif", nir_arr, bbox_wgs84=CONFLUENCE_BBOX)
        ),
        "scl": str(
            _write_synthetic_utm_geotiff(src_dir / "SCL.tif", scl_arr, bbox_wgs84=CONFLUENCE_BBOX)
        ),
    }

    first = download_scene_window(
        scene_id="S2A_38SMB_20260405_0_L2A",
        assets=assets,
        cache_dir=cache_dir,
        bands=DEFAULT_BANDS,
        out_shape=(32, 32),
    )
    assert first.from_cache is False
    assert (first.scene_dir / "manifest.json").exists()

    with rasterio.open(first.band_paths["scl"]) as src:
        scl_read = src.read(1)
        assert scl_read.shape == (32, 32)
        # Nearest-neighbor resampling preserves discrete SCL codes (no intermediate 7 or 8)
        assert set(np.unique(scl_read).tolist()).issubset({6, 9})

    # Remove source files to prove the second call serves strictly from cache
    for p in src_dir.glob("*.tif"):
        p.unlink()

    second = download_scene_window(
        scene_id="S2A_38SMB_20260405_0_L2A",
        assets=assets,
        cache_dir=cache_dir,
        bands=DEFAULT_BANDS,
        out_shape=(32, 32),
    )
    assert second.from_cache is True
    assert second.band_paths == first.band_paths


def test_ingest_scenes_is_idempotent_and_records_failures(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'ingest.db'}"
    upgrade_database(db_url)
    engine = create_db_engine(db_url)
    session_factory = make_session_factory(engine)

    src_dir = tmp_path / "source_cogs"
    src_dir.mkdir()
    cache_dir = tmp_path / "cache"
    arr = np.full((32, 32), 1000, dtype=np.uint16)
    scl = np.full((32, 32), 6, dtype=np.uint8)
    g_path = _write_synthetic_utm_geotiff(src_dir / "g.tif", arr, bbox_wgs84=CONFLUENCE_BBOX)
    r_path = _write_synthetic_utm_geotiff(src_dir / "r.tif", arr, bbox_wgs84=CONFLUENCE_BBOX)
    n_path = _write_synthetic_utm_geotiff(src_dir / "n.tif", arr, bbox_wgs84=CONFLUENCE_BBOX)
    s_path = _write_synthetic_utm_geotiff(src_dir / "s.tif", scl, bbox_wgs84=CONFLUENCE_BBOX)
    valid_assets = {
        "green": {"href": str(g_path)},
        "red": {"href": str(r_path)},
        "nir": {"href": str(n_path)},
        "scl": {"href": str(s_path)},
    }
    broken_assets = {
        "green": {"href": str(tmp_path / "missing_B03.tif")},
        "red": {"href": str(tmp_path / "missing_B04.tif")},
        "nir": {"href": str(tmp_path / "missing_B08.tif")},
        "scl": {"href": str(tmp_path / "missing_SCL.tif")},
    }

    scenes = [
        parse_stac_item(_make_stac_item("S2A_OK_1", "2026-04-05T07:50:00Z", assets=valid_assets)),
        parse_stac_item(_make_stac_item("S2A_BAD_1", "2026-04-07T07:50:00Z", assets=broken_assets)),
    ]

    try:
        with session_factory() as session:
            summary1 = ingest_scenes(
                session,
                scenes,
                cache_dir=cache_dir,
                out_shape=(16, 16),
            )
            assert summary1.inserted == 1
            assert summary1.failed == 1
            assert summary1.skipped == 0

            # Re-run: valid scene must be skipped (no duplicates); failed scene remains recorded
            summary2 = ingest_scenes(
                session,
                scenes,
                cache_dir=cache_dir,
                out_shape=(16, 16),
            )
            assert summary2.inserted == 0
            assert summary2.skipped == 1
            assert summary2.failed == 1

            rows = session.query(Scene).order_by(Scene.id).all()
            assert len(rows) == 2
            by_id = {r.id: r for r in rows}
            assert by_id["S2A_OK_1"].valid is None
            assert by_id["S2A_OK_1"].reject_reason is None
            assert by_id["S2A_OK_1"].cache_path is not None

            assert by_id["S2A_BAD_1"].valid is False
            assert by_id["S2A_BAD_1"].reject_reason is not None
            assert by_id["S2A_BAD_1"].reject_reason.startswith("ingest_error:")

            # Third run with fixed assets recovers the previously failed scene
            recovered_scene = parse_stac_item(
                _make_stac_item("S2A_BAD_1", "2026-04-07T07:50:00Z", assets=valid_assets)
            )
            summary3 = ingest_scenes(
                session,
                [scenes[0], recovered_scene],
                cache_dir=cache_dir,
                out_shape=(16, 16),
            )
            assert summary3.skipped == 1
            assert summary3.updated == 1
            assert summary3.failed == 0

            recovered_row = session.get(Scene, "S2A_BAD_1")
            assert recovered_row is not None
            assert recovered_row.valid is None
            assert recovered_row.reject_reason is None
            assert recovered_row.cache_path is not None
    finally:
        engine.dispose()


def test_load_catalog_json_deduplicates_local_stac_file(tmp_path: Path) -> None:
    catalog_path = tmp_path / "catalog.json"
    catalog_path.write_text(
        json.dumps(
            {
                "features": [
                    _make_stac_item("S2A_CLOUDY", "2026-04-05T07:50:00Z", cloud=20.0),
                    _make_stac_item("S2B_CLEAR", "2026-04-05T07:55:00Z", cloud=1.5),
                ]
            }
        ),
        encoding="utf-8",
    )

    loaded = load_catalog_json(catalog_path)
    assert [s.id for s in loaded] == ["S2B_CLEAR"]


def test_gdal_env_options_sets_gdal_curl_ca_bundle_and_keeps_strict_tls(monkeypatch) -> None:
    from tpw.ingest.sentinel2 import build_gdal_env_options

    monkeypatch.setenv("CURL_CA_BUNDLE", "/custom/ca.pem")
    monkeypatch.delenv("GDAL_CURL_CA_BUNDLE", raising=False)
    opts = build_gdal_env_options(timeout_seconds=25, max_retries=4)
    assert opts["CURL_CA_BUNDLE"] == "/custom/ca.pem"
    assert opts["GDAL_CURL_CA_BUNDLE"] == "/custom/ca.pem"
    assert "GDAL_HTTP_UNSAFESSL" not in opts


def test_download_scene_window_fetches_only_missing_bands_incrementally(tmp_path: Path) -> None:
    src_dir = tmp_path / "source_cogs"
    src_dir.mkdir()
    cache_dir = tmp_path / "cache"
    arr = np.full((32, 32), 1100, dtype=np.uint16)
    g_src = _write_synthetic_utm_geotiff(src_dir / "g.tif", arr, bbox_wgs84=CONFLUENCE_BBOX)
    r_src = _write_synthetic_utm_geotiff(src_dir / "r.tif", arr, bbox_wgs84=CONFLUENCE_BBOX)
    n_src = _write_synthetic_utm_geotiff(src_dir / "n.tif", arr, bbox_wgs84=CONFLUENCE_BBOX)
    assets = {"green": str(g_src), "red": str(r_src), "nir": str(n_src)}

    first = download_scene_window(
        scene_id="S2A_INC_1",
        assets=assets,
        cache_dir=cache_dir,
        bands=("green", "red"),
        out_shape=(16, 16),
    )
    assert first.from_cache is False

    # Delete original green/red sources to prove incremental fetch reuses cached bands
    g_src.unlink()
    r_src.unlink()

    second = download_scene_window(
        scene_id="S2A_INC_1",
        assets=assets,
        cache_dir=cache_dir,
        bands=("green", "red", "nir"),
        out_shape=(16, 16),
    )
    assert second.from_cache is False
    assert set(second.band_paths.keys()) == {"green", "red", "nir"}
    assert all(p.is_file() for p in second.band_paths.values())


