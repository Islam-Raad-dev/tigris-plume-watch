#!/usr/bin/env python3
"""Precompute status, April 2026 replay, and curated native 10 m previews into the DB (T3.3).

Usage:
    python backend/scripts/precompute_cache.py
    python backend/scripts/precompute_cache.py --as-of-date 2026-12-28 --upgrade
    python backend/scripts/precompute_cache.py --skip-previews
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import date
from pathlib import Path

from tpw.config import configure_logging, get_settings
from tpw.db.precompute import precompute_all
from tpw.db.session import redact_database_url

logger = logging.getLogger(__name__)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Precompute status, April 2026 replay, and April + latest previews in DB."
    )
    parser.add_argument(
        "--as-of-date",
        type=date.fromisoformat,
        default=None,
        help="UTC YYYY-MM-DD date for status snapshot (default: today UTC).",
    )
    parser.add_argument(
        "--preview-cache-dir",
        type=Path,
        default=None,
        help="Optional separate preview cache directory (default: settings.preview_cache_dir).",
    )
    parser.add_argument(
        "--skip-previews",
        action="store_true",
        help="Only precompute health, status, and April 2026 replay JSON artifacts.",
    )
    parser.add_argument(
        "--force-previews",
        action="store_true",
        help="Re-render and overwrite already-stored precomputed previews.",
    )
    parser.add_argument(
        "--upgrade",
        action="store_true",
        help="Run `alembic upgrade head` on target DB before precomputing.",
    )
    return parser.parse_args()


def main() -> int:
    settings = get_settings()
    configure_logging(settings.log_level)
    args = _parse_args()

    preview_dir = args.preview_cache_dir or settings.preview_cache_dir
    logger.info(
        "Precomputing artifacts into %s (preview_cache=%s)",
        redact_database_url(settings.database_url),
        preview_dir,
    )
    summary = precompute_all(
        settings.database_url,
        preview_cache_dir=preview_dir,
        as_of_date=args.as_of_date,
        include_previews=not args.skip_previews,
        force_previews=args.force_previews,
        run_migrations=args.upgrade,
    )
    logger.info(
        "Precompute complete: as_of=%s artifacts=%s previews_target=%d "
        "written=%d skipped=%d unavailable=%d total_preview_bytes=%d",
        summary.as_of_date,
        list(summary.artifacts_written),
        len(summary.target_preview_scene_ids),
        summary.previews_written,
        summary.previews_skipped,
        summary.previews_unavailable,
        summary.total_preview_bytes,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
