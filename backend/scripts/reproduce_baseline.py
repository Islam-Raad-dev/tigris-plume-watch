"""Resumable runner to reproduce the frozen baseline B0 (2018-2026) and verify parity (T1.4)."""

from __future__ import annotations

import argparse
import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import pandas as pd

from tpw.config import configure_logging, get_settings
from tpw.db import Scene, create_db_engine, make_session_factory, upgrade_database
from tpw.ingest.sentinel2 import (
    SceneMetadata,
    download_scene_window,
    ingest_scenes,
    load_catalog_json,
    search_sentinel2_scenes,
)
from tpw.process.baseline import (
    BASELINE_BANDS,
    BaselineB0Result,
    BaselineComparison,
    compare_with_reference_csv,
    persist_baseline_results,
    process_cached_scene_baseline,
)

logger = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Reproduce frozen baseline B0 across scenes.")
    parser.add_argument(
        "--catalog-json",
        type=Path,
        default=None,
        help="Optional local STAC catalog JSON file (e.g., stac_confluence_all_2018_2026.json)",
    )
    parser.add_argument("--start", default="2018-01-01", help="Start date YYYY-MM-DD for live STAC")
    parser.add_argument("--end", default="2026-12-26", help="End date YYYY-MM-DD for live STAC")
    parser.add_argument(
        "--reference-csv",
        type=Path,
        default=None,
        help="Optional reference CSV (frozen_backtest_2018_2026.csv) for parity check",
    )
    parser.add_argument(
        "--output-csv",
        type=Path,
        default=None,
        help="Output CSV path (default: <data_dir>/baseline_b0_reproduced.csv)",
    )
    parser.add_argument(
        "--report-md",
        type=Path,
        default=None,
        help="Optional Markdown report output path (e.g., reports/baseline_reproduction.md)",
    )
    parser.add_argument("--workers", type=int, default=12, help="Download worker threads")
    parser.add_argument(
        "--batch-size", type=int, default=50, help="Checkpoint DB/CSV every N items"
    )
    parser.add_argument("--limit", type=int, default=None, help="Optional limit for smoke runs")
    return parser


def _process_one_scene(
    meta: SceneMetadata,
    *,
    cache_dir: Path,
    timeout_seconds: float,
    max_retries: int,
) -> tuple[SceneMetadata, BaselineB0Result, Path | None, bool]:
    try:
        cache_res = download_scene_window(
            scene_id=meta.id,
            assets=meta.assets,
            cache_dir=cache_dir,
            bands=BASELINE_BANDS,
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
        )
        result = process_cached_scene_baseline(cache_res.scene_dir)
        return meta, result, cache_res.scene_dir, cache_res.from_cache
    except Exception as exc:
        err_msg = f"{type(exc).__name__}: {str(exc)[:180]}"
        return (
            meta,
            BaselineB0Result(
                status="ERR",
                alert=False,
                valid=False,
                reject_reason=f"ERR: {err_msg}",
                up_px=0,
                dn_px=0,
                err=err_msg,
            ),
            None,
            False,
        )


def _result_to_row(meta: SceneMetadata, res: BaselineB0Result) -> dict[str, Any]:
    day = meta.acquired_at.date().isoformat()
    return {
        "date": day,
        "year": meta.acquired_at.year,
        "id": meta.id,
        "cloud": round(meta.cloud, 2) if meta.cloud is not None else -1.0,
        "up_px": res.up_px if res.status != "ERR" else None,
        "dn_px": res.dn_px if res.status != "ERR" else None,
        "up_br": res.up_br,
        "dn_br": res.dn_br,
        "dn_over_up": res.dn_over_up,
        "darkening_pct": res.darkening_pct,
        "rz_dark": res.rz_dark,
        "status": res.status,
        "alert": res.alert,
        "err": res.err or "",
    }


def _write_markdown_report(
    report_path: Path,
    df: pd.DataFrame,
    comparison: BaselineComparison | None,
) -> None:
    report_path.parent.mkdir(parents=True, exist_ok=True)
    status_counts = df["status"].value_counts().to_dict()
    valid_count = int(df["status"].isin(["ALERT", "NORMAL"]).sum())
    alert_count = int((df["status"] == "ALERT").sum())
    apr2026 = df[df["date"].str.startswith("2026-04")].sort_values("date")
    first_apr_alert = (
        apr2026[apr2026["alert"]]["date"].min() if apr2026["alert"].any() else "None"
    )

    lines = [
        "# Baseline B0 Reproduction Report (T1.4)",
        "",
        (
            "Reproduced with `scripts/reproduce_baseline.py` using frozen PRD P4 "
            "constants in `src/tpw/config.py`."
        ),
        "",
        "## Summary",
        f"- Total scenes processed: **{len(df)}**",
        f"- Valid scenes (`ALERT` + `NORMAL`): **{valid_count}**",
        f"- Baseline alerts (`rz_dark >= 1.5`): **{alert_count}**",
        f"- Status counts: `{status_counts}`",
        f"- First April 2026 alert date: **{first_apr_alert}**",
        "",
        "## Per-Year Breakdown",
        "| Year | Total | Valid | Alerts | Skip Glint | Skip Low Water | Errors | Alert Rate % |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for year, grp in df.groupby("year"):
        v = int(grp["status"].isin(["ALERT", "NORMAL"]).sum())
        a = int((grp["status"] == "ALERT").sum())
        sg = int((grp["status"] == "SKIP_GLINT").sum())
        sw = int((grp["status"] == "SKIP_LOW_WATER").sum())
        er = int((grp["status"] == "ERR").sum())
        rate = round(100.0 * a / max(1, v), 1)
        lines.append(f"| {year} | {len(grp)} | {v} | {a} | {sg} | {sw} | {er} | {rate:.1f}% |")

    lines.extend(
        [
            "",
            "## April 2026 Scenes",
            "| Date | Scene ID | Status | Alert | UP Brightness | DN/UP | rz_dark |",
            "|---|---|---|---|---:|---:|---:|",
        ]
    )
    for row in apr2026.itertuples(index=False):
        lines.append(
            f"| {row.date} | `{row.id}` | `{row.status}` | `{row.alert}` "
            f"| {row.up_br} | {row.dn_over_up} | {row.rz_dark} |"
        )

    if comparison is not None:
        ref_line = (
            f"- Reference valid / alerts: **{comparison.reference_valid}** "
            f"/ **{comparison.reference_alerts}**"
        )
        rep_line = (
            f"- Reproduced valid / alerts: **{comparison.reproduced_valid}** "
            f"/ **{comparison.reproduced_alerts}**"
        )
        match_line = (
            f"- Exact status matches: **{comparison.status_matches} "
            f"/ {comparison.total_scenes}**"
        )
        lines.extend(
            [
                "",
                "## Comparison Against Frozen Reference CSV",
                ref_line,
                rep_line,
                match_line,
                f"- Total differing scenes: **{len(comparison.differences)}**",
            ]
        )
        if comparison.differences:
            lines.extend(
                [
                    "",
                    "### Differing Scenes",
                    "| Date | Scene ID | Ref Status | Rep Status | Ref rz_dark | Rep rz_dark |",
                    "|---|---|---|---|---:|---:|",
                ]
            )
            for diff in comparison.differences:
                lines.append(
                    f"| {diff['date']} | `{diff['id']}` | `{diff['ref_status']}` "
                    f"| `{diff['rep_status']}` | {diff['ref_rz_dark']} | {diff['rep_rz_dark']} |"
                )

    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    args = build_parser().parse_args()
    settings = get_settings()
    configure_logging(settings.log_level)
    t0 = time.monotonic()

    if args.catalog_json is not None:
        scenes = load_catalog_json(args.catalog_json, deduplicate=False)
    else:
        scenes = search_sentinel2_scenes(
            start_date=args.start,
            end_date=args.end,
            timeout_seconds=settings.http_timeout_seconds,
            max_retries=settings.http_max_retries,
        )

    scenes = sorted(scenes, key=lambda s: s.acquired_at)
    if args.limit is not None:
        scenes = scenes[: args.limit]

    cache_dir = settings.data_dir / "sentinel2_cache"
    output_csv = args.output_csv or (settings.data_dir / "baseline_b0_reproduced.csv")
    output_csv.parent.mkdir(parents=True, exist_ok=True)

    upgrade_database(settings.database_url)
    engine = create_db_engine(settings.database_url)
    session_factory = make_session_factory(engine)

    with session_factory() as session:
        ingest_scenes(session, scenes, cache_dir=cache_dir, download_windows=False)

    rows: list[dict[str, Any]] = []
    batch_results: dict[str, BaselineB0Result] = {}
    batch_cache_paths: dict[str, str] = {}
    cache_hits = 0

    logger.info(
        "Starting B0 baseline reproduction on %d scenes with %d workers...",
        len(scenes),
        args.workers,
    )

    try:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = [
                pool.submit(
                    _process_one_scene,
                    meta,
                    cache_dir=cache_dir,
                    timeout_seconds=settings.http_timeout_seconds,
                    max_retries=settings.http_max_retries,
                )
                for meta in scenes
            ]
            for done_idx, fut in enumerate(as_completed(futures), start=1):
                meta, res, scene_dir, from_cache = fut.result()
                if from_cache:
                    cache_hits += 1
                rows.append(_result_to_row(meta, res))
                batch_results[meta.id] = res
                if scene_dir is not None:
                    batch_cache_paths[meta.id] = str(scene_dir)

                if done_idx % args.batch_size == 0 or done_idx == len(scenes):
                    with session_factory() as session:
                        for sid, cpath in batch_cache_paths.items():
                            row_obj = session.get(Scene, sid)
                            if row_obj is not None:
                                row_obj.cache_path = cpath
                        persist_baseline_results(session, batch_results)
                    batch_results.clear()
                    batch_cache_paths.clear()

                    df_ckpt = pd.DataFrame(rows).sort_values(["date", "id"])
                    df_ckpt.to_csv(output_csv, index=False)
                    valid_so_far = int(df_ckpt["status"].isin(["ALERT", "NORMAL"]).sum())
                    alerts_so_far = int((df_ckpt["status"] == "ALERT").sum())
                    errs_so_far = int((df_ckpt["status"] == "ERR").sum())
                    logger.info(
                        "[%4d/%d] elapsed=%.1fs cache_hits=%d valid=%d alerts=%d err=%d",
                        done_idx,
                        len(scenes),
                        time.monotonic() - t0,
                        cache_hits,
                        valid_so_far,
                        alerts_so_far,
                        errs_so_far,
                    )
    finally:
        engine.dispose()

    df = pd.DataFrame(rows).sort_values(["date", "id"]).reset_index(drop=True)
    df.to_csv(output_csv, index=False)

    comparison: BaselineComparison | None = None
    if args.reference_csv is not None:
        comparison = compare_with_reference_csv(df, args.reference_csv)
        logger.info(
            "Reference comparison: ref_valid=%d ref_alerts=%d | rep_valid=%d rep_alerts=%d "
            "| status_matches=%d/%d diffs=%d",
            comparison.reference_valid,
            comparison.reference_alerts,
            comparison.reproduced_valid,
            comparison.reproduced_alerts,
            comparison.status_matches,
            comparison.total_scenes,
            len(comparison.differences),
        )

    if args.report_md is not None:
        _write_markdown_report(args.report_md, df, comparison)
        logger.info("Wrote baseline reproduction report to %s", args.report_md)


if __name__ == "__main__":
    main()
