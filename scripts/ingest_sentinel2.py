"""CLI entrypoint for idempotent Sentinel-2 catalog search and windowed COG caching."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from tpw.config import configure_logging, get_settings
from tpw.db import create_db_engine, make_session_factory, upgrade_database
from tpw.ingest.sentinel2 import (
    DEFAULT_BANDS,
    ingest_scenes,
    load_catalog_json,
    search_sentinel2_scenes,
)

logger = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Ingest Sentinel-2 confluence windows.")
    parser.add_argument("--start", required=False, help="Start date YYYY-MM-DD (for STAC search)")
    parser.add_argument("--end", required=False, help="End date YYYY-MM-DD (for STAC search)")
    parser.add_argument("--catalog-json", type=Path, help="Optional local STAC JSON cache")
    parser.add_argument("--max-cloud", type=float, default=None, help="Optional max cloud %")
    parser.add_argument("--bands", nargs="+", default=list(DEFAULT_BANDS), help="Bands to cache")
    parser.add_argument(
        "--metadata-only",
        action="store_true",
        help="Store STAC scene metadata without downloading COG windows",
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    settings = get_settings()
    configure_logging(settings.log_level)

    if args.catalog_json is not None:
        scenes = load_catalog_json(args.catalog_json)
    elif args.start and args.end:
        scenes = search_sentinel2_scenes(
            start_date=args.start,
            end_date=args.end,
            max_cloud_cover=args.max_cloud,
            timeout_seconds=settings.http_timeout_seconds,
            max_retries=settings.http_max_retries,
        )
    else:
        raise SystemExit("Provide either --catalog-json or both --start and --end.")

    upgrade_database(settings.database_url)
    engine = create_db_engine(settings.database_url)
    session_factory = make_session_factory(engine)
    cache_dir = settings.data_dir / "sentinel2_cache"

    try:
        with session_factory() as session:
            summary = ingest_scenes(
                session,
                scenes,
                cache_dir=cache_dir,
                bands=tuple(args.bands),
                download_windows=not args.metadata_only,
            )
    finally:
        engine.dispose()

    logger.info(
        "Sentinel-2 ingest complete: total=%d inserted=%d updated=%d skipped=%d failed=%d",
        summary.total,
        summary.inserted,
        summary.updated,
        summary.skipped,
        summary.failed,
    )


if __name__ == "__main__":
    main()
