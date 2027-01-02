#!/usr/bin/env python3
"""CLI entrypoint for the idempotent daily pipeline job (PRD F12, T4.1).

Writes directly to `TPW_DATABASE_URL` (Neon PostgreSQL in GitHub Actions; SQLite locally),
never prints secrets, logs every run into `job_run`, and exits non-zero on any failure so
GitHub Actions notifies the operator via built-in workflow failure emails.

Usage:
    python backend/scripts/run_daily_job.py
    python backend/scripts/run_daily_job.py --as-of-date 2027-01-01 --trigger workflow_dispatch
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import date
from pathlib import Path

from tpw.config import configure_logging, get_settings
from tpw.pipeline.daily import (
    format_step_summary_markdown,
    run_daily_pipeline,
    sanitize_error_text,
)

logger = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the idempotent Tigris Plume Watch daily monitoring job (PRD F12)."
    )
    parser.add_argument(
        "--as-of-date",
        default="",
        help="Optional UTC date YYYY-MM-DD (defaults to today UTC; blank uses today UTC).",
    )
    parser.add_argument(
        "--trigger",
        default="cli",
        help="Trigger label stored in job_run (e.g. schedule, workflow_dispatch, cli).",
    )
    parser.add_argument(
        "--run-id",
        default="",
        help="Optional explicit run ID (defaults to <as_of_date>-<random>).",
    )
    parser.add_argument(
        "--work-dir",
        type=Path,
        default=None,
        help="Optional ephemeral working directory for COG windows and preview cache.",
    )
    parser.add_argument(
        "--skip-previews",
        action="store_true",
        help="Skip rendering/updating curated native 10 m previews in precomputed_preview.",
    )
    parser.add_argument(
        "--no-upgrade",
        action="store_true",
        help="Skip running `alembic upgrade head` before executing the job.",
    )
    parser.add_argument(
        "--summary-file",
        type=Path,
        default=None,
        help="Optional Markdown file path for a secret-free summary (e.g. GITHUB_STEP_SUMMARY).",
    )
    return parser


def _append_summary(path: Path | None, markdown: str) -> None:
    if path is None:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(markdown)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    settings = get_settings()
    configure_logging(settings.log_level)

    raw_date = str(args.as_of_date or "").strip()
    parsed_date = date.fromisoformat(raw_date) if raw_date else None
    raw_run_id = str(args.run_id or "").strip() or None

    try:
        result = run_daily_pipeline(
            settings.database_url,
            work_dir=args.work_dir,
            as_of_date=parsed_date,
            trigger=str(args.trigger or "cli").strip() or "cli",
            run_id=raw_run_id,
            timeout_seconds=settings.http_timeout_seconds,
            max_retries=settings.http_max_retries,
            run_migrations=not args.no_upgrade,
            include_previews=not args.skip_previews,
            prune_non_curated_previews=True,
        )
    except Exception as exc:
        safe_err = sanitize_error_text(
            f"{type(exc).__name__}: {exc}",
            database_url=settings.database_url,
        )
        logger.error("Daily job aborted before recording job_run: %s", safe_err)
        _append_summary(
            args.summary_file,
            (
                "## Tigris Plume Watch — Daily Pipeline Run\n\n"
                "- **Status:** `failed`\n"
                f"- **Error reason:** `{safe_err}`\n"
            ),
        )
        return 1

    _append_summary(args.summary_file, format_step_summary_markdown(result))
    if not result.ok:
        logger.error(
            "Daily job completed with non-success status=%s error=%s",
            result.status,
            result.error_reason,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
