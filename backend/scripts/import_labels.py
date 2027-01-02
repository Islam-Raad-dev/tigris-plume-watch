"""CLI entrypoint to import label CSV into SQLite with explicit provenance (T1.6)."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

import pandas as pd

from tpw.config import configure_logging, get_settings
from tpw.db import create_db_engine, make_session_factory, upgrade_database
from tpw.process.labels import (
    LABEL_SOURCE_AI_CONSENSUS,
    LABEL_SOURCE_OWNER,
    build_label_report,
    format_label_report_markdown,
    load_and_validate_labels,
    persist_labels,
)

logger = logging.getLogger(__name__)
_SCRIPT_PARENT = Path(__file__).resolve().parents[1]
REPO_ROOT = _SCRIPT_PARENT.parent if _SCRIPT_PARENT.name == "backend" else _SCRIPT_PARENT


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Import label pack CSV into SQLite with report.")
    parser.add_argument(
        "--labels-csv",
        type=Path,
        default=REPO_ROOT / "data" / "label_pack" / "labels_ai.csv",
        help="Path to filled labels CSV (default: data/label_pack/labels_ai.csv per ADR-005)",
    )
    parser.add_argument(
        "--blind-key",
        type=Path,
        default=REPO_ROOT / "data" / "label_pack" / "_blind_key.json",
        help="Path to _blind_key.json generated in T1.5",
    )
    parser.add_argument(
        "--baseline-csv",
        type=Path,
        default=None,
        help="Path to baseline_b0_reproduced.csv (default: <data_dir>/baseline_b0_reproduced.csv)",
    )
    parser.add_argument(
        "--source",
        default=LABEL_SOURCE_AI_CONSENSUS,
        choices=[LABEL_SOURCE_AI_CONSENSUS, LABEL_SOURCE_OWNER],
        help="Provenance source stored on every label row",
    )
    parser.add_argument(
        "--report-md",
        type=Path,
        default=REPO_ROOT / "reports" / "labels_summary.md",
        help="Output Markdown summary report path",
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    settings = get_settings()
    configure_logging(settings.log_level)

    baseline_csv = args.baseline_csv or (settings.data_dir / "baseline_b0_reproduced.csv")
    records, digest = load_and_validate_labels(
        args.labels_csv,
        args.blind_key,
        source=args.source,
    )

    upgrade_database(settings.database_url)
    engine = create_db_engine(settings.database_url)
    session_factory = make_session_factory(engine)
    try:
        with session_factory() as session:
            inserted, updated = persist_labels(session, records)
    finally:
        engine.dispose()

    baseline_df = pd.read_csv(baseline_csv)
    report = build_label_report(
        records,
        baseline_df,
        source=args.source,
        csv_path=args.labels_csv,
        csv_sha256=digest,
    )
    args.report_md.parent.mkdir(parents=True, exist_ok=True)
    args.report_md.write_text(format_label_report_markdown(report), encoding="utf-8")

    logger.info(
        "Imported %d labels (inserted=%d updated=%d source=%s) | pass1=%s "
        "| wide_apr26=%d wide_outside_apr26=%d | report=%s",
        len(records),
        inserted,
        updated,
        args.source,
        report.pass1_counts,
        report.wide_in_april_2026,
        report.wide_outside_april_2026,
        args.report_md,
    )


if __name__ == "__main__":
    main()
