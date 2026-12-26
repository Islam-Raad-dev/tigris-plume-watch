"""Data ingestion modules (Sentinel-2 STAC/COG and Open-Meteo rainfall)."""

from tpw.ingest.http import request_with_retries
from tpw.ingest.sentinel2 import (
    DEFAULT_BANDS,
    IngestSummary,
    SceneMetadata,
    WindowCacheResult,
    deduplicate_by_date,
    download_scene_window,
    extract_orbit,
    ingest_scenes,
    load_catalog_json,
    parse_stac_item,
    search_sentinel2_scenes,
)

__all__ = [
    "DEFAULT_BANDS",
    "IngestSummary",
    "SceneMetadata",
    "WindowCacheResult",
    "deduplicate_by_date",
    "download_scene_window",
    "extract_orbit",
    "ingest_scenes",
    "load_catalog_json",
    "parse_stac_item",
    "request_with_retries",
    "search_sentinel2_scenes",
]
