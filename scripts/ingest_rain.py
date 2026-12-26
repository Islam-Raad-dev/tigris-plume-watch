"""CLI entrypoint for ingesting Hamrin ERA5 rainfall history and recent Open-Meteo rain."""

from __future__ import annotations

import argparse
import logging
from datetime import UTC, date, datetime
from pathlib import Path

from tpw.config import configure_logging, get_settings
from tpw.db import create_db_engine, make_session_factory, upgrade_database
from tpw.ingest.rain import (
    fetch_rain_archive,
    fetch_rain_recent,
    format_gap_report,
    ingest_rain,
    load_rain_json,
)

logger = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Ingest Hamrin daily rainfall and report gaps.")
    parser.add_argument("--start", required=True, help="Start date YYYY-MM-DD")
    parser.add_argument(
        "--end",
        default=None,
        help="End date YYYY-MM-DD (defaults to today UTC)",
    )
    parser.add_argument(
        "--past-days",
        type=int,
        default=14,
        help="Number of recent days to fetch from Forecast API to bridge archive lag (0 to skip)",
    )
    parser.add_argument(
        "--archive-json",
        type=Path,
        default=None,
        help="Optional local Open-Meteo archive JSON file instead of live archive fetch",
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    settings = get_settings()
    configure_logging(settings.log_level)

    start_date = date.fromisoformat(args.start)
    end_date = date.fromisoformat(args.end) if args.end else datetime.now(UTC).date()
    rain_cache_dir = settings.data_dir / "rain_cache"

    if args.archive_json is not None:
        archive_records = load_rain_json(args.archive_json, max_date=end_date)
    else:
        archive_records = fetch_rain_archive(
            start_date=start_date,
            end_date=end_date,
            cache_path=rain_cache_dir / f"archive_{start_date}_{end_date}.json",
            timeout_seconds=settings.http_timeout_seconds,
            max_retries=settings.http_max_retries,
        )

    recent_records = (
        fetch_rain_recent(
            past_days=args.past_days,
            as_of_date=end_date,
            cache_path=rain_cache_dir / f"recent_{end_date}.json",
            timeout_seconds=settings.http_timeout_seconds,
            max_retries=settings.http_max_retries,
        )
        if args.past_days > 0
        else []
    )

    upgrade_database(settings.database_url)
    engine = create_db_engine(settings.database_url)
    session_factory = make_session_factory(engine)

    try:
        with session_factory() as session:
            summary = ingest_rain(
                session,
                start_date=start_date,
                end_date=end_date,
                archive_records=archive_records,
                recent_records=recent_records,
            )
    finally:
        engine.dispose()

    logger.info(
        "Rain ingest complete: inserted=%d updated=%d skipped=%d | %s",
        summary.inserted,
        summary.updated,
        summary.skipped,
        format_gap_report(summary.gaps),
    )


if __name__ == "__main__":
    main()
