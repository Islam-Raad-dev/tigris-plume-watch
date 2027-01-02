"""Sentinel-2 L2A STAC catalog search, windowed COG caching, and idempotent DB ingest (D1, F1).

Contains modified Copernicus Sentinel data accessed via Element 84 Earth Search STAC.
"""

from __future__ import annotations

import json
import logging
import os
import re
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import certifi
import httpx
import rasterio
from pyproj import Transformer
from rasterio.enums import Resampling
from rasterio.transform import from_bounds as transform_from_bounds
from rasterio.windows import from_bounds as window_from_bounds
from sqlalchemy.orm import Session

from tpw.config import (
    CONFLUENCE_BBOX,
    CONFLUENCE_OUT_SHAPE,
    DEFAULT_HTTP_MAX_RETRIES,
    DEFAULT_HTTP_TIMEOUT_SECONDS,
    STAC_API_URL,
    STAC_COLLECTION,
)
from tpw.db.models import Scene, utc_now
from tpw.ingest.http import request_with_retries

logger = logging.getLogger(__name__)

# Bands needed for B0 reproduction (green, red, nir) plus F2 screening (scl).
DEFAULT_BANDS: tuple[str, ...] = ("green", "red", "nir", "scl")
TRACKED_ASSETS: tuple[str, ...] = (
    "blue",
    "green",
    "red",
    "nir",
    "swir16",
    "swir22",
    "scl",
    "visual",
)
CATEGORICAL_BANDS: frozenset[str] = frozenset({"scl"})
_ORBIT_PATTERN = re.compile(r"_(R\d{3})_")


@dataclass(frozen=True, slots=True)
class SceneMetadata:
    """Normalized Sentinel-2 STAC item metadata."""

    id: str
    acquired_at: datetime
    platform: str
    cloud: float | None
    orbit: str | None
    assets: dict[str, str]


@dataclass(frozen=True, slots=True)
class WindowCacheResult:
    """Result of reading or reusing cached windowed GeoTIFF bands for one scene."""

    scene_id: str
    scene_dir: Path
    band_paths: dict[str, Path]
    from_cache: bool


@dataclass(frozen=True, slots=True)
class IngestSummary:
    """Counts produced by an idempotent scene ingestion run."""

    total: int
    inserted: int
    updated: int
    skipped: int
    failed: int


def parse_utc_datetime(value: str) -> datetime:
    """Parse an ISO-8601 timestamp string into timezone-aware UTC."""
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def extract_orbit(properties: Mapping[str, Any]) -> str | None:
    """Extract Sentinel-2 relative orbit (e.g., R092, R135) from STAC properties."""
    rel_orbit = properties.get("sat:relative_orbit")
    if rel_orbit is not None:
        return f"R{int(rel_orbit):03d}"
    product_uri = properties.get("s2:product_uri") or ""
    match = _ORBIT_PATTERN.search(str(product_uri))
    return match.group(1) if match else None


def parse_stac_item(item: Mapping[str, Any]) -> SceneMetadata:
    """Convert a raw Earth Search STAC feature into normalized SceneMetadata."""
    props = item["properties"]
    cloud_raw = props.get("eo:cloud_cover")
    cloud = float(cloud_raw) if cloud_raw is not None else None
    raw_assets = item.get("assets") or {}
    assets = {
        band: str(raw_assets[band]["href"])
        for band in TRACKED_ASSETS
        if band in raw_assets
        and isinstance(raw_assets[band], Mapping)
        and "href" in raw_assets[band]
    }
    return SceneMetadata(
        id=str(item["id"]),
        acquired_at=parse_utc_datetime(str(props["datetime"])),
        platform=str(props.get("platform") or "unknown"),
        cloud=cloud,
        orbit=extract_orbit(props),
        assets=assets,
    )


def deduplicate_by_date(items: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """Keep the lowest-cloud STAC item per UTC date, sorted chronologically."""
    best_by_date: dict[str, Mapping[str, Any]] = {}
    for item in items:
        props = item["properties"]
        day = str(props["datetime"])[:10]
        cloud = float(props.get("eo:cloud_cover", 100.0))
        existing = best_by_date.get(day)
        if existing is None or cloud < float(existing["properties"].get("eo:cloud_cover", 100.0)):
            best_by_date[day] = item
    return sorted(best_by_date.values(), key=lambda x: str(x["properties"]["datetime"]))


def load_catalog_json(path: Path, *, deduplicate: bool = True) -> list[SceneMetadata]:
    """Load Sentinel-2 SceneMetadata items from a local STAC FeatureCollection JSON."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    features = payload.get("features", [])
    if deduplicate:
        features = deduplicate_by_date(features)
    return [parse_stac_item(item) for item in features]


def search_sentinel2_scenes(
    *,
    start_date: str,
    end_date: str,
    bbox: tuple[float, float, float, float] = CONFLUENCE_BBOX,
    max_cloud_cover: float | None = None,
    limit: int = 100,
    max_pages: int = 50,
    deduplicate: bool = True,
    stac_url: str = STAC_API_URL,
    client: httpx.Client | None = None,
    timeout_seconds: float = DEFAULT_HTTP_TIMEOUT_SECONDS,
    max_retries: int = DEFAULT_HTTP_MAX_RETRIES,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> list[SceneMetadata]:
    """Query Earth Search STAC for Sentinel-2 L2A scenes intersecting bbox."""
    body: dict[str, Any] = {
        "collections": [STAC_COLLECTION],
        "bbox": list(bbox),
        "datetime": f"{start_date}T00:00:00Z/{end_date}T23:59:59Z",
        "limit": limit,
    }
    if max_cloud_cover is not None:
        body["query"] = {"eo:cloud_cover": {"lt": max_cloud_cover}}

    own_client = client is None
    http_client = client or httpx.Client(timeout=timeout_seconds)
    features: list[Mapping[str, Any]] = []
    next_method = "POST"
    next_url = stac_url
    next_body: dict[str, Any] | None = body

    try:
        for _page in range(max_pages):
            req_kwargs: dict[str, Any] = {"timeout": timeout_seconds}
            if next_method == "POST":
                req_kwargs["json"] = next_body
            resp = request_with_retries(
                http_client,
                next_method,
                next_url,
                max_retries=max_retries,
                sleep_fn=sleep_fn,
                **req_kwargs,
            )
            payload = resp.json()
            page_features = payload.get("features") or []
            features.extend(page_features)

            next_link = next(
                (link for link in payload.get("links") or [] if link.get("rel") == "next"),
                None,
            )
            if next_link is None or not page_features:
                break
            next_method = str(next_link.get("method") or "GET").upper()
            next_url = str(next_link.get("href") or stac_url)
            if next_method == "POST":
                link_body = next_link.get("body") or {}
                if next_link.get("merge"):
                    merged = dict(next_body or {})
                    merged.update(link_body)
                    next_body = merged
                else:
                    next_body = dict(link_body)
            else:
                next_body = None
    finally:
        if own_client:
            http_client.close()

    if deduplicate:
        features = deduplicate_by_date(features)
    return [parse_stac_item(item) for item in features]


def _resolve_ca_bundle() -> str:
    return (
        os.environ.get("CURL_CA_BUNDLE")
        or os.environ.get("SSL_CERT_FILE")
        or os.environ.get("REQUESTS_CA_BUNDLE")
        or certifi.where()
    )


def build_gdal_env_options(
    *,
    timeout_seconds: float = DEFAULT_HTTP_TIMEOUT_SECONDS,
    max_retries: int = DEFAULT_HTTP_MAX_RETRIES,
) -> dict[str, str]:
    """Build strict-TLS GDAL/rasterio environment options for windowed COG reads."""
    ca_bundle = _resolve_ca_bundle()
    return {
        "GDAL_CURL_CA_BUNDLE": ca_bundle,
        "CURL_CA_BUNDLE": ca_bundle,
        "GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR",
        "CPL_VSIL_CURL_ALLOWED_EXTENSIONS": ".tif,.tiff",
        "GDAL_HTTP_TIMEOUT": str(int(timeout_seconds)),
        "GDAL_HTTP_MAX_RETRY": str(int(max_retries)),
    }


def _read_matching_manifest(
    scene_dir: Path,
    bbox: tuple[float, float, float, float],
    out_shape: tuple[int, int],
) -> dict[str, Any] | None:
    manifest_path = scene_dir / "manifest.json"
    if not manifest_path.exists():
        return None
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if manifest.get("bbox") != list(bbox) or manifest.get("out_shape") != list(out_shape):
        return None
    return manifest


def _manifest_matches(
    scene_dir: Path,
    bands: Sequence[str],
    bbox: tuple[float, float, float, float],
    out_shape: tuple[int, int],
) -> bool:
    manifest = _read_matching_manifest(scene_dir, bbox, out_shape)
    if manifest is None:
        return False
    cached_bands = set(manifest.get("bands") or [])
    if not set(bands).issubset(cached_bands):
        return False
    return all((scene_dir / f"{band}.tif").is_file() for band in bands)


def download_scene_window(
    *,
    scene_id: str,
    assets: Mapping[str, str],
    cache_dir: Path,
    bands: Sequence[str] = DEFAULT_BANDS,
    bbox: tuple[float, float, float, float] = CONFLUENCE_BBOX,
    out_shape: tuple[int, int] = CONFLUENCE_OUT_SHAPE,
    timeout_seconds: float = DEFAULT_HTTP_TIMEOUT_SECONDS,
    max_retries: int = DEFAULT_HTTP_MAX_RETRIES,
    force: bool = False,
) -> WindowCacheResult:
    """Download windowed Sentinel-2 COG bands to local cache, reusing valid cached files."""
    scene_dir = cache_dir / scene_id
    band_paths = {band: scene_dir / f"{band}.tif" for band in bands}

    existing_manifest = None if force else _read_matching_manifest(scene_dir, bbox, out_shape)
    already_cached: set[str] = set()
    if existing_manifest is not None:
        manifest_bands = set(existing_manifest.get("bands") or [])
        already_cached = {
            band for band in manifest_bands if (scene_dir / f"{band}.tif").is_file()
        }

    bands_to_fetch = list(bands) if force else [b for b in bands if b not in already_cached]
    if not bands_to_fetch:
        return WindowCacheResult(
            scene_id=scene_id,
            scene_dir=scene_dir,
            band_paths=band_paths,
            from_cache=True,
        )

    missing = [band for band in bands_to_fetch if band not in assets]
    if missing:
        raise KeyError(f"Missing required assets for {scene_id}: {', '.join(missing)}")

    scene_dir.mkdir(parents=True, exist_ok=True)
    height, width = out_shape
    env_options = build_gdal_env_options(
        timeout_seconds=timeout_seconds,
        max_retries=max_retries,
    )

    with rasterio.Env(**env_options):
        for band in bands_to_fetch:
            href = assets[band]
            resampling = Resampling.nearest if band in CATEGORICAL_BANDS else Resampling.bilinear
            with rasterio.open(href) as src:
                transformer = Transformer.from_crs("EPSG:4326", src.crs, always_xy=True)
                x0, y0 = transformer.transform(bbox[0], bbox[1])
                x1, y1 = transformer.transform(bbox[2], bbox[3])
                window = window_from_bounds(x0, y0, x1, y1, src.transform)
                data = src.read(1, window=window, out_shape=out_shape, resampling=resampling)
                out_transform = transform_from_bounds(x0, y0, x1, y1, width, height)
                tmp_path = scene_dir / f".{band}.tif.tmp"
                with rasterio.open(
                    tmp_path,
                    "w",
                    driver="GTiff",
                    height=height,
                    width=width,
                    count=1,
                    dtype=data.dtype,
                    crs=src.crs,
                    transform=out_transform,
                    compress="deflate",
                ) as dst:
                    dst.write(data, 1)
                os.replace(tmp_path, band_paths[band])

    merged_bands = sorted(already_cached | set(bands_to_fetch))
    merged_hrefs: dict[str, str] = {}
    if existing_manifest is not None and isinstance(existing_manifest.get("source_hrefs"), dict):
        merged_hrefs.update(
            {
                k: str(v)
                for k, v in existing_manifest["source_hrefs"].items()
                if k in already_cached
            }
        )
    merged_hrefs.update({band: assets[band] for band in bands_to_fetch})

    manifest = {
        "scene_id": scene_id,
        "bbox": list(bbox),
        "out_shape": list(out_shape),
        "bands": merged_bands,
        "source_hrefs": merged_hrefs,
        "downloaded_at_utc": utc_now().isoformat(),
    }
    tmp_manifest = scene_dir / ".manifest.json.tmp"
    tmp_manifest.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    os.replace(tmp_manifest, scene_dir / "manifest.json")

    return WindowCacheResult(
        scene_id=scene_id,
        scene_dir=scene_dir,
        band_paths=band_paths,
        from_cache=False,
    )


def ingest_scenes(
    session: Session,
    scenes: Sequence[SceneMetadata],
    *,
    cache_dir: Path,
    bands: Sequence[str] = DEFAULT_BANDS,
    bbox: tuple[float, float, float, float] = CONFLUENCE_BBOX,
    out_shape: tuple[int, int] = CONFLUENCE_OUT_SHAPE,
    download_windows: bool = True,
    batch_size: int = 25,
    window_downloader: Callable[..., WindowCacheResult] = download_scene_window,
) -> IngestSummary:
    """Idempotently ingest Sentinel-2 scenes into DB and cache windowed COGs (F1)."""
    inserted = 0
    updated = 0
    skipped = 0
    failed = 0

    for idx, meta in enumerate(scenes, start=1):
        existing = session.get(Scene, meta.id)
        is_new = existing is None

        if existing is not None:
            has_ingest_err = bool(
                existing.reject_reason and existing.reject_reason.startswith("ingest_error:")
            )
            cache_ready = (not download_windows) or (
                existing.cache_path is not None
                and _manifest_matches(Path(existing.cache_path), bands, bbox, out_shape)
            )
            if not has_ingest_err and cache_ready:
                skipped += 1
                continue
            scene_row = existing
            scene_row.acquired_at = meta.acquired_at
            scene_row.platform = meta.platform
            scene_row.cloud = meta.cloud
            scene_row.orbit = meta.orbit
            scene_row.assets_json = dict(meta.assets)
        else:
            scene_row = Scene(
                id=meta.id,
                acquired_at=meta.acquired_at,
                platform=meta.platform,
                cloud=meta.cloud,
                orbit=meta.orbit,
                assets_json=dict(meta.assets),
                valid=None,
                reject_reason=None,
                ingested_at=utc_now(),
            )
            session.add(scene_row)

        if download_windows:
            try:
                result = window_downloader(
                    scene_id=meta.id,
                    assets=meta.assets,
                    cache_dir=cache_dir,
                    bands=bands,
                    bbox=bbox,
                    out_shape=out_shape,
                )
                scene_row.cache_path = str(result.scene_dir)
                if scene_row.reject_reason and scene_row.reject_reason.startswith("ingest_error:"):
                    scene_row.reject_reason = None
                    scene_row.valid = None
                if is_new:
                    inserted += 1
                else:
                    updated += 1
            except Exception as exc:
                reason = f"ingest_error: {type(exc).__name__}: {str(exc)[:180]}"
                logger.warning("Failed to ingest scene %s: %s", meta.id, reason)
                scene_row.valid = False
                scene_row.reject_reason = reason
                failed += 1
        else:
            if is_new:
                inserted += 1
            else:
                updated += 1

        if idx % batch_size == 0:
            session.commit()

    session.commit()
    return IngestSummary(
        total=len(scenes),
        inserted=inserted,
        updated=updated,
        skipped=skipped,
        failed=failed,
    )
