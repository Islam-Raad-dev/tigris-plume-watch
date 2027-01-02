"""One-command PRD P10 evaluation harness generating reports/eval.md (T2.1)."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from tpw.config import configure_logging, get_settings
from tpw.db import create_db_engine, make_session_factory
from tpw.model.eval import evaluate_baselines_from_session, format_eval_markdown

logger = logging.getLogger(__name__)
_SCRIPT_PARENT = Path(__file__).resolve().parents[1]
REPO_ROOT = _SCRIPT_PARENT.parent if _SCRIPT_PARENT.name == "backend" else _SCRIPT_PARENT


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run PRD P10 baseline evaluation harness.")
    parser.add_argument(
        "--output",
        type=Path,
        default=REPO_ROOT / "reports" / "eval.md",
        help="Output Markdown report path (default: reports/eval.md)",
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    settings = get_settings()
    configure_logging(settings.log_level)

    engine = create_db_engine(settings.database_url)
    session_factory = make_session_factory(engine)
    try:
        with session_factory() as session:
            bundle = evaluate_baselines_from_session(session)
    finally:
        engine.dispose()

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(format_eval_markdown(bundle), encoding="utf-8")

    for ev in bundle.evaluations:
        logger.info(
            "%s: non_event_ep=%d (%.2f/yr) | wide_excl_unc(P=%.3f R=%.3f) "
            "| wide_unc_neg(P=%.3f R=%.3f) | apr26_first=%s",
            ev.name,
            ev.non_event_episodes,
            ev.non_event_episodes_per_year,
            ev.wide_excl_uncertain.precision,
            ev.wide_excl_uncertain.recall,
            ev.wide_uncertain_as_non_wide.precision,
            ev.wide_uncertain_as_non_wide.recall,
            ev.april_2026_first_alert,
        )
    logger.info("Wrote evaluation report to %s", args.output)


if __name__ == "__main__":
    main()
