#!/usr/bin/env python3
"""Safely copy local `data/tpw.db` (read-only) into Neon PostgreSQL (T3.3).

Reads the target connection string from an environment variable (never CLI flags) so
database passwords are never recorded in shell history or process listings.

Usage:
    TPW_TARGET_DATABASE_URL="postgresql://..." \\
        python backend/scripts/copy_sqlite_to_postgres.py --dry-run
    TPW_TARGET_DATABASE_URL="postgresql://..." \\
        python backend/scripts/copy_sqlite_to_postgres.py
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path

from tpw.config import configure_logging
from tpw.db.migrate_data import copy_sqlite_to_target

logger = logging.getLogger(__name__)
_SCRIPT_PARENT = Path(__file__).resolve().parents[1]
REPO_ROOT = _SCRIPT_PARENT.parent if _SCRIPT_PARENT.name == "backend" else _SCRIPT_PARENT


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Safely copy local read-only SQLite DB into PostgreSQL/Neon."
    )
    parser.add_argument(
        "--source",
        type=Path,
        default=REPO_ROOT / "data" / "tpw.db",
        help="Path to local source SQLite file (opened strictly read-only).",
    )
    parser.add_argument(
        "--target-env",
        default="TPW_TARGET_DATABASE_URL",
        help=(
            "Environment variable holding target PostgreSQL URL "
            "(falls back to TPW_DATABASE_URL if unset)."
        ),
    )
    parser.add_argument(
        "--skip-migrate",
        action="store_true",
        help="Skip running `alembic upgrade head` on target before copying.",
    )
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Delete existing rows on target before copying (default is safe idempotent upsert).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Inspect source row counts and redacted target URL without modifying target.",
    )
    return parser.parse_args()


def main() -> int:
    configure_logging()
    args = _parse_args()

    target_url = os.getenv(args.target_env) or os.getenv("TPW_DATABASE_URL")
    if not target_url or not target_url.strip():
        logger.error(
            "Target database URL missing. Set %s (or TPW_DATABASE_URL) in the environment; "
            "never pass database passwords on the command line or commit them to git.",
            args.target_env,
        )
        return 2

    if target_url.strip().startswith("sqlite") and not args.dry_run:
        logger.warning(
            "Target URL uses sqlite rather than postgresql; proceeding because target differs "
            "from source."
        )

    report = copy_sqlite_to_target(
        source_sqlite_path=args.source,
        target_database_url=target_url.strip(),
        run_migrations=not args.skip_migrate,
        replace_existing=args.replace,
        dry_run=args.dry_run,
    )

    logger.info(
        "Database copy complete (%s -> %s, dry_run=%s, replace=%s):",
        report.source_path,
        report.target_url_redacted,
        report.dry_run,
        report.replace_existing,
    )
    for item in report.tables:
        logger.info(
            "  %-22s source=%-5d copied=%-5d target=%-5d",
            item.table_name,
            item.source_rows,
            item.copied_rows,
            item.target_rows,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
