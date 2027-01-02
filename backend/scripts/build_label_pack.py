"""Build the offline blind label pack (image chips + labels.csv template) per PRD P5 (T1.5)."""

from __future__ import annotations

import argparse
import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd

from tpw.config import configure_logging, get_settings
from tpw.db import Scene, create_db_engine, make_session_factory
from tpw.ingest.sentinel2 import download_scene_window
from tpw.process.label_pack import (
    CHIP_BANDS,
    render_cached_scene_chip,
    select_label_pack_entries,
    write_label_pack_metadata,
)

logger = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Build offline blind label pack for owner.")
    parser.add_argument(
        "--baseline-csv",
        type=Path,
        default=None,
        help="Path to baseline_b0_reproduced.csv (default: <data_dir>/baseline_b0_reproduced.csv)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Output label pack directory (default: <data_dir>/label_pack)",
    )
    parser.add_argument("--non-alerts", type=int, default=120, help="Stratified non-alert count")
    parser.add_argument("--relabel", type=int, default=20, help="Blind relabel duplicate count")
    parser.add_argument("--seed", type=int, default=42, help="Deterministic shuffle/sample seed")
    parser.add_argument("--workers", type=int, default=16, help="Worker threads for blue band")
    return parser


def _ensure_scene_chip_bands(
    scene_id: str,
    assets: dict[str, str],
    *,
    cache_dir: Path,
    timeout_seconds: float,
    max_retries: int,
) -> tuple[str, Path]:
    res = download_scene_window(
        scene_id=scene_id,
        assets=assets,
        cache_dir=cache_dir,
        bands=CHIP_BANDS,
        timeout_seconds=timeout_seconds,
        max_retries=max_retries,
    )
    return scene_id, res.scene_dir


def main() -> None:
    args = build_parser().parse_args()
    settings = get_settings()
    configure_logging(settings.log_level)
    t0 = time.monotonic()

    baseline_csv = args.baseline_csv or (settings.data_dir / "baseline_b0_reproduced.csv")
    output_dir = args.output_dir or (settings.data_dir / "label_pack")
    cache_dir = settings.data_dir / "sentinel2_cache"

    baseline_df = pd.read_csv(baseline_csv)
    entries = select_label_pack_entries(
        baseline_df,
        n_non_alerts=args.non_alerts,
        n_relabel=args.relabel,
        seed=args.seed,
    )
    unique_scene_ids = sorted({e.scene_id for e in entries})

    # Load asset hrefs from the SQLite database populated in T1.4
    engine = create_db_engine(settings.database_url)
    session_factory = make_session_factory(engine)
    assets_by_id: dict[str, dict[str, str]] = {}
    try:
        with session_factory() as session:
            for sid in unique_scene_ids:
                row = session.get(Scene, sid)
                if row is None or not row.assets_json:
                    raise RuntimeError(f"Scene {sid} missing from DB or missing assets_json")
                assets_by_id[sid] = {k: str(v) for k, v in row.assets_json.items()}
    finally:
        engine.dispose()

    logger.info(
        "Ensuring %s bands cached for %d unique scenes (%d total chips, %d blind relabels)",
        CHIP_BANDS,
        len(unique_scene_ids),
        len(entries),
        sum(1 for e in entries if e.pass_num == 2),
    )

    scene_dirs: dict[str, Path] = {}
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = [
            pool.submit(
                _ensure_scene_chip_bands,
                sid,
                assets_by_id[sid],
                cache_dir=cache_dir,
                timeout_seconds=settings.http_timeout_seconds,
                max_retries=settings.http_max_retries,
            )
            for sid in unique_scene_ids
        ]
        for idx, fut in enumerate(as_completed(futs), start=1):
            sid, sdir = fut.result()
            scene_dirs[sid] = sdir
            if idx % 50 == 0 or idx == len(unique_scene_ids):
                logger.info(
                    "Cached RGB+NIR bands: [%d/%d] elapsed=%.1fs",
                    idx,
                    len(unique_scene_ids),
                    time.monotonic() - t0,
                )

    chips_dir = output_dir / "chips"
    chips_dir.mkdir(parents=True, exist_ok=True)
    for idx, entry in enumerate(entries, start=1):
        render_cached_scene_chip(
            chip_id=entry.chip_id,
            scene_dir=scene_dirs[entry.scene_id],
            output_path=output_dir / entry.image_file,
        )
        if idx % 50 == 0 or idx == len(entries):
            logger.info("Rendered chips: [%d/%d]", idx, len(entries))

    paths = write_label_pack_metadata(output_dir, entries, seed=args.seed)
    logger.info(
        "Label pack ready in %s (%d chips, labels=%s, elapsed=%.1fs)",
        output_dir,
        len(entries),
        paths["labels_csv"],
        time.monotonic() - t0,
    )


if __name__ == "__main__":
    main()
