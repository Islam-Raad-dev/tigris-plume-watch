"""On-demand native 10 m true-color Sentinel-2 preview rendering & LRU cache (ADR-016/017/018).

Strict isolation contract:
- Downloads native 10 m `red`, `green`, `blue` COG windows strictly on demand ONLY when a scene's
  preview image is actually requested (or explicitly precomputed for April 2026 + latest scenes).
- Stores rendered PNG previews exclusively in a separate preview cache directory
  (`preview_cache_dir`, default `data/preview_cache/`) capped by `max_cache_bytes` (default
  100 MB LRU) and optionally hydrates curated previews from DB `precomputed_preview`.
- NEVER reads, writes, or modifies `data/sentinel2_cache/`, its `manifest.json`, `f3_v1` features,
  or any model/evaluation/rules state.
"""

from __future__ import annotations

import io
import logging
import os
import re
import tempfile
import threading
from collections.abc import Callable, Mapping
from contextlib import nullcontext, suppress
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from tpw.config import (
    CONFLUENCE_BBOX,
    DEFAULT_HTTP_MAX_RETRIES,
    DEFAULT_HTTP_TIMEOUT_SECONDS,
    PREVIEW_BANDS,
    PREVIEW_CACHE_MAX_BYTES_DEFAULT,
    PREVIEW_MAP_MAX_ZOOM,
    PREVIEW_MAP_MIN_ZOOM,
    PREVIEW_OUT_SHAPE,
    PREVIEW_RESOLUTION_M,
    PREVIEW_STRETCH_GAMMA,
    PREVIEW_STRETCH_HIGH,
    PREVIEW_STRETCH_LOW,
    PREVIEW_WARP_PAD_DEG,
)

if TYPE_CHECKING:
    import numpy as np

logger = logging.getLogger(__name__)

_SAFE_SCENE_ID_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_PREVIEW_SUFFIX = "_10m_rgb.png"

RgbFetcher = Callable[
    ...,
    tuple[Any, Any, Any],
]
PrecomputedPreviewLoader = Callable[[str], bytes | None]


class PreviewUnavailableError(RuntimeError):
    """Raised when a scene has no downloadable COG red/green/blue assets (e.g., 2018 .jp2)."""


class PreviewFetchError(RuntimeError):
    """Raised when fetching or rendering a remote COG window fails transiently."""


@dataclass(frozen=True, slots=True)
class PreviewRenderResult:
    """Rendered preview PNG bytes plus cache hit/miss/precomputed status and dimensions."""

    png_bytes: bytes
    cache_status: str
    width_px: int
    height_px: int
    bounds_wgs84: tuple[float, float, float, float]


def has_downloadable_preview_assets(assets: Mapping[str, Any] | None) -> bool:
    """Return True iff `assets` contains downloadable non-.jp2 hrefs for red, green, and blue."""
    if not assets:
        return False
    for band in PREVIEW_BANDS:
        href = assets.get(band)
        if not isinstance(href, str) or not href.strip():
            return False
        lower = href.strip().lower()
        if lower.endswith(".jp2") or lower.startswith("s3://"):
            return False
    return True


def _stretch_channel(
    arr: np.ndarray,
    *,
    low: float = PREVIEW_STRETCH_LOW,
    high: float = PREVIEW_STRETCH_HIGH,
    gamma: float = PREVIEW_STRETCH_GAMMA,
) -> np.ndarray:
    import numpy as np

    denom = max(high - low, 1e-6)
    norm = np.clip((arr.astype(np.float32) - low) / denom, 0.0, 1.0)
    return np.clip((norm**gamma) * 255.0, 0.0, 255.0).astype(np.uint8)


def render_true_color_png(
    red: np.ndarray,
    green: np.ndarray,
    blue: np.ndarray,
) -> bytes:
    """Encode native 10 m reflectance arrays into an optimized lossless true-color RGB PNG."""
    import numpy as np
    from PIL import Image

    if not (red.shape == green.shape == blue.shape):
        raise ValueError(
            f"RGB preview band shapes must match, got {red.shape}, {green.shape}, {blue.shape}"
        )
    rgb = np.stack(
        [
            _stretch_channel(red),
            _stretch_channel(green),
            _stretch_channel(blue),
        ],
        axis=-1,
    )
    buf = io.BytesIO()
    Image.fromarray(rgb, mode="RGB").save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def fetch_native_10m_rgb_window(
    assets: Mapping[str, str],
    *,
    bbox: tuple[float, float, float, float] = CONFLUENCE_BBOX,
    out_shape: tuple[int, int] = PREVIEW_OUT_SHAPE,
    timeout_seconds: float = DEFAULT_HTTP_TIMEOUT_SECONDS,
    max_retries: int = DEFAULT_HTTP_MAX_RETRIES,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Read native 10 m red/green/blue COG windows in memory and warp to exact WGS84 bbox."""
    if not has_downloadable_preview_assets(assets):
        raise PreviewUnavailableError("Scene lacks downloadable COG red/green/blue assets.")

    import numpy as np
    import rasterio
    from pyproj import Transformer
    from rasterio.enums import Resampling
    from rasterio.transform import from_bounds
    from rasterio.warp import reproject
    from rasterio.windows import from_bounds as window_from_bounds

    from tpw.ingest.sentinel2 import build_gdal_env_options

    dst_h, dst_w = out_shape
    dst_transform = from_bounds(bbox[0], bbox[1], bbox[2], bbox[3], dst_w, dst_h)
    padded_bbox = (
        bbox[0] - PREVIEW_WARP_PAD_DEG,
        bbox[1] - PREVIEW_WARP_PAD_DEG,
        bbox[2] + PREVIEW_WARP_PAD_DEG,
        bbox[3] + PREVIEW_WARP_PAD_DEG,
    )
    gdal_env = build_gdal_env_options(
        timeout_seconds=timeout_seconds,
        max_retries=max_retries,
    )

    warped: dict[str, np.ndarray] = {}
    try:
        with rasterio.Env(**gdal_env):
            for band in PREVIEW_BANDS:
                href = str(assets[band])
                with rasterio.open(href) as src:
                    transformer = Transformer.from_crs("EPSG:4326", src.crs, always_xy=True)
                    xs, ys = transformer.transform(
                        [padded_bbox[0], padded_bbox[0], padded_bbox[2], padded_bbox[2]],
                        [padded_bbox[1], padded_bbox[3], padded_bbox[1], padded_bbox[3]],
                    )
                    win = (
                        window_from_bounds(min(xs), min(ys), max(xs), max(ys), src.transform)
                        .round_offsets()
                        .round_lengths()
                    )
                    src_arr = src.read(1, window=win, boundless=True, fill_value=0).astype(
                        np.float32
                    )
                    src_transform = src.window_transform(win)
                    dst_arr = np.zeros((dst_h, dst_w), dtype=np.float32)
                    reproject(
                        source=src_arr,
                        destination=dst_arr,
                        src_transform=src_transform,
                        src_crs=src.crs,
                        dst_transform=dst_transform,
                        dst_crs="EPSG:4326",
                        resampling=Resampling.bilinear,
                    )
                    warped[band] = dst_arr
    except PreviewUnavailableError:
        raise
    except Exception as exc:
        logger.warning("Native 10 m RGB preview fetch failed: %s", exc)
        raise PreviewFetchError(f"Failed to fetch native 10 m RGB preview: {exc}") from exc

    return warped["red"], warped["green"], warped["blue"]


class PreviewCacheService:
    """Manages on-demand native 10 m true-color preview PNGs in an isolated LRU cache directory."""

    def __init__(
        self,
        cache_dir: Path,
        *,
        rgb_fetcher: RgbFetcher = fetch_native_10m_rgb_window,
        bbox: tuple[float, float, float, float] = CONFLUENCE_BBOX,
        out_shape: tuple[int, int] = PREVIEW_OUT_SHAPE,
        timeout_seconds: float = DEFAULT_HTTP_TIMEOUT_SECONDS,
        max_retries: int = DEFAULT_HTTP_MAX_RETRIES,
        max_cache_bytes: int = PREVIEW_CACHE_MAX_BYTES_DEFAULT,
        max_concurrent_renders: int | None = None,
    ) -> None:
        self.cache_dir = Path(cache_dir)
        self.rgb_fetcher = rgb_fetcher
        self.bbox = bbox
        self.out_shape = out_shape
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.max_cache_bytes = max(0, int(max_cache_bytes))
        self._lru_lock = threading.Lock()
        self._render_semaphore = (
            threading.Semaphore(max_concurrent_renders)
            if max_concurrent_renders is not None and max_concurrent_renders > 0
            else None
        )

    def cache_path_for(self, scene_id: str) -> Path:
        """Return validated, path-traversal-safe PNG path inside the separate preview cache."""
        if ".." in scene_id or not _SAFE_SCENE_ID_RE.match(scene_id):
            raise ValueError(f"Invalid scene_id for preview cache: {scene_id!r}")
        return self.cache_dir / f"{scene_id}{_PREVIEW_SUFFIX}"

    def list_cached_scene_ids(self) -> set[str]:
        if not self.cache_dir.exists():
            return set()
        ids: set[str] = set()
        for p in self.cache_dir.glob(f"*{_PREVIEW_SUFFIX}"):
            if p.is_file() and p.name.endswith(_PREVIEW_SUFFIX):
                ids.add(p.name[: -len(_PREVIEW_SUFFIX)])
        return ids

    def count_cached_previews(self) -> int:
        return len(self.list_cached_scene_ids())

    def total_cache_bytes(self) -> int:
        if not self.cache_dir.exists():
            return 0
        total = 0
        for p in self.cache_dir.glob(f"*{_PREVIEW_SUFFIX}"):
            try:
                if p.is_file():
                    total += p.stat().st_size
            except FileNotFoundError:
                continue
        return total

    def get_cache_info(
        self,
        scene_id: str,
        *,
        precomputed_size_bytes: int | None = None,
    ) -> tuple[bool, int | None]:
        """Return `(is_cached, size_bytes)` without triggering any remote download."""
        path = self.cache_path_for(scene_id)
        try:
            if path.is_file():
                return True, path.stat().st_size
        except FileNotFoundError:
            pass
        if precomputed_size_bytes is not None:
            return True, int(precomputed_size_bytes)
        return False, None

    def build_bounds_metadata(
        self,
        *,
        scene_id: str,
        acquired_at: Any,
        image_url: str,
        assets: Mapping[str, Any] | None,
        precomputed_size_bytes: int | None = None,
    ) -> dict[str, Any]:
        """Return georeferencing metadata for a scene preview without downloading bands."""
        cached, size_bytes = self.get_cache_info(
            scene_id,
            precomputed_size_bytes=precomputed_size_bytes,
        )
        available = cached or has_downloadable_preview_assets(assets)
        min_lon, min_lat, max_lon, max_lat = self.bbox
        height_px, width_px = self.out_shape
        return {
            "scene_id": scene_id,
            "acquired_at": acquired_at,
            "image_url": image_url,
            "preview_available": available,
            "cached": cached,
            "size_bytes": size_bytes,
            "bounds_wgs84": [min_lon, min_lat, max_lon, max_lat],
            "leaflet_bounds": [[min_lat, min_lon], [max_lat, max_lon]],
            "crs": "EPSG:4326",
            "width_px": width_px,
            "height_px": height_px,
            "resolution_m": PREVIEW_RESOLUTION_M,
            "band_composition": "true_color_rgb",
            "min_zoom": PREVIEW_MAP_MIN_ZOOM,
            "max_zoom": PREVIEW_MAP_MAX_ZOOM,
        }

    def _touch_lru(self, path: Path) -> None:
        with suppress(OSError):
            os.utime(path, None)

    def _evict_lru_locked(self, *, keep_path: Path) -> int:
        """Evict oldest-mtime `*_10m_rgb.png` files until total bytes <= `max_cache_bytes`."""
        if self.max_cache_bytes <= 0 or not self.cache_dir.exists():
            return 0

        entries: list[tuple[int, str, int, Path]] = []
        total_bytes = 0
        for p in self.cache_dir.glob(f"*{_PREVIEW_SUFFIX}"):
            try:
                st = p.stat()
            except FileNotFoundError:
                continue
            if not p.is_file():
                continue
            total_bytes += st.st_size
            entries.append((st.st_mtime_ns, p.name, st.st_size, p))

        if total_bytes <= self.max_cache_bytes:
            return 0

        entries.sort(key=lambda item: (item[0], item[1]))
        evicted = 0
        keep_resolved = keep_path.resolve()
        for _mtime_ns, _name, size, candidate in entries:
            if total_bytes <= self.max_cache_bytes:
                break
            if candidate.resolve() == keep_resolved:
                continue
            try:
                candidate.unlink()
                total_bytes -= size
                evicted += 1
            except FileNotFoundError:
                continue

        if evicted:
            logger.info(
                "Preview LRU cache evicted %d file(s); total_bytes=%d cap=%d",
                evicted,
                total_bytes,
                self.max_cache_bytes,
            )
        return evicted

    def _write_cache_file(self, path: Path, png_bytes: bytes) -> None:
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        tmp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb",
                dir=self.cache_dir,
                prefix=f".{path.name}.",
                suffix=".tmp",
                delete=False,
            ) as tmp_file:
                tmp_path = Path(tmp_file.name)
                tmp_file.write(png_bytes)
                tmp_file.flush()
            os.replace(tmp_path, path)
        except BaseException:
            if tmp_path is not None:
                tmp_path.unlink(missing_ok=True)
            raise

        with self._lru_lock:
            self._evict_lru_locked(keep_path=path)

    def get_or_render_preview(
        self,
        *,
        scene_id: str,
        assets: Mapping[str, Any] | None,
        precomputed_loader: PrecomputedPreviewLoader | None = None,
    ) -> PreviewRenderResult:
        """Serve cached PNG, hydrate DB precomputed PNG, or fetch native 10 m RGB on demand."""
        path = self.cache_path_for(scene_id)
        height_px, width_px = self.out_shape

        if path.is_file():
            self._touch_lru(path)
            return PreviewRenderResult(
                png_bytes=path.read_bytes(),
                cache_status="HIT",
                width_px=width_px,
                height_px=height_px,
                bounds_wgs84=self.bbox,
            )

        if precomputed_loader is not None:
            precomputed_bytes = precomputed_loader(scene_id)
            if precomputed_bytes is not None:
                self._write_cache_file(path, precomputed_bytes)
                return PreviewRenderResult(
                    png_bytes=precomputed_bytes,
                    cache_status="PRECOMPUTED",
                    width_px=width_px,
                    height_px=height_px,
                    bounds_wgs84=self.bbox,
                )

        if not has_downloadable_preview_assets(assets):
            raise PreviewUnavailableError(
                f"Scene {scene_id} does not have downloadable native 10 m COG RGB assets."
            )

        clean_assets = {band: str(assets[band]) for band in PREVIEW_BANDS if assets is not None}
        guard = self._render_semaphore if self._render_semaphore is not None else nullcontext()
        with guard:
            # When concurrency is serialized (production Semaphore(1)), avoid duplicate S3 fetch
            # if an earlier queued request already rendered and cached this scene.
            if self._render_semaphore is not None and path.is_file():
                self._touch_lru(path)
                return PreviewRenderResult(
                    png_bytes=path.read_bytes(),
                    cache_status="HIT",
                    width_px=width_px,
                    height_px=height_px,
                    bounds_wgs84=self.bbox,
                )

            red, green, blue = self.rgb_fetcher(
                clean_assets,
                bbox=self.bbox,
                out_shape=self.out_shape,
                timeout_seconds=self.timeout_seconds,
                max_retries=self.max_retries,
            )
            png_bytes = render_true_color_png(red, green, blue)
            self._write_cache_file(path, png_bytes)

        return PreviewRenderResult(
            png_bytes=png_bytes,
            cache_status="MISS",
            width_px=width_px,
            height_px=height_px,
            bounds_wgs84=self.bbox,
        )
