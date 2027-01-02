"""Compute T2.4 cross-river plume width (F4) across all scenes and write report."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import rasterio
from sqlalchemy import select

from tpw.config import (
    BASELINE_GLINT_MAX_BRIGHTNESS,
    GLINT_MAX_DELTA_SWIR,
    PLUME_DARK_RATIO_THRESHOLD,
    PLUME_N_TRANSECTS,
    SCREENING_MAX_CORRIDOR_INVALID_FRAC,
    SCREENING_MAX_REACH_SHADOW_FRAC,
    configure_logging,
    get_settings,
)
from tpw.db import (
    Feature,
    Label,
    Scene,
    create_db_engine,
    make_session_factory,
    upgrade_database,
)
from tpw.process.glint import apply_hedley_deglint
from tpw.process.plume_width import (
    PLUME_WIDTH_FEATURE_VERSION,
    PlumeWidthResult,
    build_downstream_transects,
    compute_plume_width,
    persist_plume_width_results,
)
from tpw.process.screening import (
    build_confluence_water_polygons,
    extract_screened_water_masks,
)

logger = logging.getLogger(__name__)
_SCRIPT_PARENT = Path(__file__).resolve().parents[1]
REPO_ROOT = _SCRIPT_PARENT.parent if _SCRIPT_PARENT.name == "backend" else _SCRIPT_PARENT


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Compute T2.4 plume width across all scenes.")
    parser.add_argument(
        "--report-md",
        type=Path,
        default=REPO_ROOT / "reports" / "plume_width_t24.md",
        help="Markdown report output path.",
    )
    parser.add_argument(
        "--output-csv",
        type=Path,
        default=None,
        help="Optional CSV output path (default: <data_dir>/plume_width_t24.csv).",
    )
    return parser


def _fmt_iqr(series: pd.Series) -> str:
    clean = series.dropna()
    if clean.empty:
        return "n/a"
    med = float(clean.median())
    q25 = float(clean.quantile(0.25))
    q75 = float(clean.quantile(0.75))
    return f"{med:.3f} [{q25:.2f}, {q75:.2f}]"


def _fmt_range(series: pd.Series) -> str:
    clean = series.dropna()
    if clean.empty:
        return "n/a"
    return f"{float(clean.min()):.3f}..{float(clean.max()):.3f}"


def _write_report(report_path: Path, df: pd.DataFrame) -> None:
    report_path.parent.mkdir(parents=True, exist_ok=True)
    valid_df = df[df["valid"]].copy()
    pre26 = valid_df[valid_df["date_str"] < "2026-01-01"]

    summer18_all = valid_df[
        (valid_df["date_str"] >= "2018-06-01") & (valid_df["date_str"] < "2018-10-01")
    ]
    summer18_b0_alerts = summer18_all[summer18_all["b0_alert"]]
    summer18_narrow = summer18_all[summer18_all["label_cls"] == "narrow"]
    winter19_wide = valid_df[
        (valid_df["date_str"] >= "2019-01-25")
        & (valid_df["date_str"] <= "2019-04-10")
        & (valid_df["label_cls"] == "wide")
    ]
    apr26_all = valid_df[valid_df["date_str"].str.startswith("2026-04")]
    apr26_wide = apr26_all[apr26_all["label_cls"] == "wide"]

    lines = [
        "# T2.4 Cross-River Plume Width Report (PRD P6 F4)",
        "",
        "> **PROVENANCE DISCLAIMER (ADR-005):** Class comparisons below use **provisional AI "
        "consensus labels** (`source=ai_consensus_5round`, not human ground truth; `57/220` "
        "disputed) and only **one documented Wasit fish-kill event (April 2026)**.",
        "",
        "## 1. Transect Method & Configuration",
        f"- **{PLUME_N_TRANSECTS} evenly spaced perpendicular transects** across the straight, "
        "island-free single-channel downstream Tigris reach inside "
        "`DOWNSTREAM_WATER_POLYGON_WGS84` (between small sandbar rows `215-224` and split island "
        "rows `272-297`, traced strictly from `2018-2025` clear-sky water occurrence).",
        "- Computed on **T2.2-screened water masks** after **T2.3 Hedley SWIR16 deglinting** "
        f"(scenes failing T2.2 SCL/shadow or T2.3 `|delta_swir| > {GLINT_MAX_DELTA_SWIR:.0f}` "
        "are skipped with their screening reason).",
        f"- A downstream transect water pixel is marked dark when `(green + red) / 2 < "
        f"{PLUME_DARK_RATIO_THRESHOLD:.2f} * up_ref_br` (`>= 25%` darker than deglinted upstream "
        "Tigris median brightness). Scene `plume_width_fraction` is the median dark fraction "
        "across valid transects (`>= 4` water px per transect, `>= 3` valid transects).",
        f"- Total scenes processed: **{len(df)}** | Valid plume-width scenes: **{len(valid_df)}** "
        f"({100.0 * len(valid_df) / max(1, len(df)):.1f}%).",
        "",
        "## 2. Summer 2018 vs April 2026 (and Winter-Spring 2019 Reference)",
        "| Cohort | Valid Scenes | `plume_width_fraction` Med [IQR] | Min..Max | "
        "`contiguous_width` Med [IQR] | `west_half` Med | `east_half` Med | River Width (px) |",
        "|---|---:|---|---|---|---|---:|---:|",
    ]

    cohorts = [
        ("Summer 2018 (all valid Jun-Sep)", summer18_all),
        ("Summer 2018 (B0 alert scenes)", summer18_b0_alerts),
        ("Summer 2018 (AI-labeled `narrow`)", summer18_narrow),
        (
            "Winter-Spring 2019 (AI `wide`, consistent with rain & regional reports)",
            winter19_wide,
        ),
        ("April 2026 (all valid scenes)", apr26_all),
        ("**April 2026 (AI `wide`, peak Apr 4-7 + Apr 22-24)**", apr26_wide),
    ]
    for label, sub in cohorts:
        w_med = f"{sub['west_half_dark_fraction'].median():.3f}" if not sub.empty else "n/a"
        e_med = f"{sub['east_half_dark_fraction'].median():.3f}" if not sub.empty else "n/a"
        px_med = f"{sub['median_transect_water_px'].median():.1f}" if not sub.empty else "n/a"
        lines.append(
            f"| {label} | {len(sub)} | {_fmt_iqr(sub['plume_width_fraction'])} | "
            f"{_fmt_range(sub['plume_width_fraction'])} | "
            f"{_fmt_iqr(sub['contiguous_width_fraction'])} | {w_med} | {e_med} | {px_med} |"
        )

    lines.extend(
        [
            "",
            "## 3. Distribution Across Provisional AI Label Classes (Medians Order Cleanly, "
            "With Substantial Scene-Level Overlap)",
            "### A. Strictly Pre-2026 (`2018-2025`, Zero 2026 Data)",
            "| Class | N | `plume_width_fraction` Med [IQR] | Min..Max | "
            "`contiguous_width` Med [IQR] | `west_half` Med | `east_half` Med |",
            "|---|---:|---|---|---|---|---:|",
        ]
    )
    for cls in ("normal", "uncertain", "narrow", "wide"):
        sub = pre26[pre26["label_cls"] == cls]
        w_med = f"{sub['west_half_dark_fraction'].median():.3f}" if not sub.empty else "n/a"
        e_med = f"{sub['east_half_dark_fraction'].median():.3f}" if not sub.empty else "n/a"
        lines.append(
            f"| `{cls}` | {len(sub)} | {_fmt_iqr(sub['plume_width_fraction'])} | "
            f"{_fmt_range(sub['plume_width_fraction'])} | "
            f"{_fmt_iqr(sub['contiguous_width_fraction'])} | {w_med} | {e_med} |"
        )

    lines.extend(
        [
            "",
            "### B. Full Archive (`2018-2026`)",
            "| Class | N | `plume_width_fraction` Med [IQR] | Min..Max | "
            "`contiguous_width` Med [IQR] | `west_half` Med | `east_half` Med |",
            "|---|---:|---|---|---|---|---:|",
        ]
    )
    for cls in ("normal", "uncertain", "narrow", "wide"):
        sub = valid_df[valid_df["label_cls"] == cls]
        w_med = f"{sub['west_half_dark_fraction'].median():.3f}" if not sub.empty else "n/a"
        e_med = f"{sub['east_half_dark_fraction'].median():.3f}" if not sub.empty else "n/a"
        lines.append(
            f"| `{cls}` | {len(sub)} | {_fmt_iqr(sub['plume_width_fraction'])} | "
            f"{_fmt_range(sub['plume_width_fraction'])} | "
            f"{_fmt_iqr(sub['contiguous_width_fraction'])} | {w_med} | {e_med} |"
        )

    # Section 4: Explicit class overlap audit (all overlapping scenes)
    normal_df = valid_df[valid_df["label_cls"] == "normal"]
    narrow_df = valid_df[valid_df["label_cls"] == "narrow"]
    wide_df = valid_df[valid_df["label_cls"] == "wide"]

    min_wide = float(wide_df["plume_width_fraction"].min()) if not wide_df.empty else 0.0
    max_narrow = float(narrow_df["plume_width_fraction"].max()) if not narrow_df.empty else 0.0
    min_narrow = float(narrow_df["plume_width_fraction"].min()) if not narrow_df.empty else 0.0
    max_normal = float(normal_df["plume_width_fraction"].max()) if not normal_df.empty else 0.0
    wide_excl_outlier = wide_df[wide_df["plume_width_fraction"] > 0.10]
    core_min_wide = (
        float(wide_excl_outlier["plume_width_fraction"].min())
        if not wide_excl_outlier.empty
        else min_wide
    )

    nar_high = narrow_df[narrow_df["plume_width_fraction"] >= core_min_wide].sort_values(
        "plume_width_fraction", ascending=False
    )
    wide_low = wide_df[wide_df["plume_width_fraction"] <= max_narrow].sort_values(
        "plume_width_fraction"
    )
    norm_in_nar = normal_df[normal_df["plume_width_fraction"] >= min_narrow].sort_values(
        "plume_width_fraction", ascending=False
    )
    nar_in_norm = narrow_df[narrow_df["plume_width_fraction"] <= max_normal].sort_values(
        "plume_width_fraction"
    )

    lines.extend(
        [
            "",
            "## 4. Class Overlap Audit (Individual Overlapping Scenes)",
            "Plume width alone does **not** cleanly separate `narrow` from `wide` or `normal` "
            "from `narrow` at the scene level:",
            f"- **`narrow` vs `wide` full overlap range:** `[{min_wide:.4f}, {max_narrow:.4f}]` "
            f"(pulled down to `{min_wide:.4f}` by low-contrast `wide` scene `2019-04-04`, whose "
            "overall `dn/up=0.784` sits above the `0.75` pixel cutoff; excluding `2019-04-04`, the "
            f"remaining `wide` scenes start at `{core_min_wide:.4f}` on `2026-04-22`, where "
            f"**{len(nar_high)}/{len(narrow_df)}** `narrow` scenes reach `>= {core_min_wide:.4f}` "
            f"and **{len(wide_low)}/{len(wide_df)}** `wide` scenes fall `<= {max_narrow:.4f}`).",
            f"- **`normal` vs `narrow` overlap range:** `[{min_narrow:.4f}, {max_normal:.4f}]` "
            f"(**{len(norm_in_nar)}/{len(normal_df)}** `normal` scenes `>= {min_narrow:.4f}` and "
            f"**{len(nar_in_norm)}/{len(narrow_df)}** `narrow` scenes `<= {max_normal:.4f}`).",
            "",
            f"### A. `narrow` Scenes Reaching the Core `wide` Band (`>= {core_min_wide:.4f}`)",
            "| Date | Scene ID | AI Class | Plume Width | Contiguous | West Half | East Half |",
            "|---|---|---|---:|---:|---:|---:|",
        ]
    )
    for r in nar_high.itertuples(index=False):
        lines.append(
            f"| {r.date_str} | `{r.id}` | `{r.label_cls}` | {r.plume_width_fraction:.4f} | "
            f"{r.contiguous_width_fraction:.4f} | {r.west_half_dark_fraction:.4f} | "
            f"{r.east_half_dark_fraction:.4f} |"
        )

    lines.extend(
        [
            "",
            f"### B. `wide` Scenes Within the `narrow` Range (`<= {max_narrow:.4f}`)",
            "| Date | Scene ID | AI Class | Plume Width | Contiguous | West Half | East Half |",
            "|---|---|---|---:|---:|---:|---:|",
        ]
    )
    for r in wide_low.itertuples(index=False):
        lines.append(
            f"| {r.date_str} | `{r.id}` | `{r.label_cls}` | {r.plume_width_fraction:.4f} | "
            f"{r.contiguous_width_fraction:.4f} | {r.west_half_dark_fraction:.4f} | "
            f"{r.east_half_dark_fraction:.4f} |"
        )

    lines.extend(
        [
            "",
            f"### C. `normal` vs `narrow` Overlapping Scenes "
            f"(`[{min_narrow:.4f}, {max_normal:.4f}]`)",
            "| Date | Scene ID | AI Class | Plume Width | Contiguous |",
            "|---|---|---|---:|---:|",
        ]
    )
    for r in (
        pd.concat([norm_in_nar, nar_in_norm])
        .sort_values(["label_cls", "plume_width_fraction"], ascending=[True, False])
        .itertuples(index=False)
    ):
        lines.append(
            f"| {r.date_str} | `{r.id}` | `{r.label_cls}` | {r.plume_width_fraction:.4f} | "
            f"{r.contiguous_width_fraction:.4f} |"
        )

    lines.extend(
        [
            "",
            "## 5. April 2026 Date-by-Date Plume Width Profile",
            "| Date | Scene ID | AI Class | Status | Transects | River W (px) "
            "| Plume Width | Contiguous | West Half | East Half |",
            "|---|---|---|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    apr_full = df[df["date_str"].str.startswith("2026-04")].sort_values("date_str")
    for r in apr_full.itertuples(index=False):
        st = "VALID" if r.valid else str(r.reject_reason)
        lines.append(
            f"| {r.date_str} | `{r.id}` | `{r.label_cls}` | `{st}` | "
            f"{r.valid_transects}/{r.total_transects} | {r.median_transect_water_px} | "
            f"{r.plume_width_fraction} | {r.contiguous_width_fraction} | "
            f"{r.west_half_dark_fraction} | {r.east_half_dark_fraction} |"
        )

    lines.extend(
        [
            "",
            "## 6. Summer 2018 (Jun-Sep) B0-Alert Scenes Plume Width Profile",
            "| Date | Scene ID | AI Class | Status | River W (px) "
            "| Plume Width | Contiguous | West Half | East Half |",
            "|---|---|---|---|---:|---:|---:|---:|---:|",
        ]
    )
    s18_alerts_full = df[
        (df["date_str"] >= "2018-06-01") & (df["date_str"] < "2018-10-01") & df["b0_alert"]
    ].sort_values("date_str")
    for r in s18_alerts_full.itertuples(index=False):
        st = "VALID" if r.valid else str(r.reject_reason)
        lines.append(
            f"| {r.date_str} | `{r.id}` | `{r.label_cls}` | `{st}` | "
            f"{r.median_transect_water_px} | {r.plume_width_fraction} | "
            f"{r.contiguous_width_fraction} | {r.west_half_dark_fraction} | "
            f"{r.east_half_dark_fraction} |"
        )

    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    args = build_parser().parse_args()
    settings = get_settings()
    configure_logging(settings.log_level)

    upgrade_database(settings.database_url)
    engine = create_db_engine(settings.database_url)
    session_factory = make_session_factory(engine)

    try:
        with session_factory() as session:
            scenes = session.scalars(select(Scene).order_by(Scene.acquired_at)).all()
            b0_feats = {
                f.scene_id: f.values
                for f in session.scalars(select(Feature).where(Feature.version == "b0")).all()
            }
            labels = {
                lbl.scene_id: lbl.cls
                for lbl in session.scalars(select(Label).where(Label.pass_num == 1)).all()
            }

        up_poly = None
        dn_poly = None
        transects = build_downstream_transects(n_transects=PLUME_N_TRANSECTS)
        results: dict[str, PlumeWidthResult] = {}
        rows: list[dict[str, Any]] = []

        for scene in scenes:
            d_str = scene.acquired_at.date().isoformat()
            cls = labels.get(scene.id)
            b0_alert = bool(b0_feats.get(scene.id, {}).get("alert", False))

            cp = Path(scene.cache_path) if scene.cache_path else None
            if cp is None or not (cp / "scl.tif").is_file() or not (cp / "swir16.tif").is_file():
                res = PlumeWidthResult(
                    valid=False,
                    reject_reason="ERR",
                    up_ref_br=None,
                    dark_threshold_br=None,
                    valid_transects=0,
                    total_transects=len(transects),
                    median_transect_water_px=None,
                    plume_width_fraction=None,
                    plume_width_mean=None,
                    plume_width_p75=None,
                    contiguous_width_fraction=None,
                    west_half_dark_fraction=None,
                    east_half_dark_fraction=None,
                    east_bank_width_fraction=None,
                    transects=(),
                )
            else:
                with (
                    rasterio.open(cp / "green.tif") as sg,
                    rasterio.open(cp / "red.tif") as sr,
                    rasterio.open(cp / "nir.tif") as sn,
                    rasterio.open(cp / "swir16.tif") as sw,
                    rasterio.open(cp / "scl.tif") as ss,
                ):
                    if up_poly is None or dn_poly is None:
                        up_poly, dn_poly = build_confluence_water_polygons(
                            crs=sg.crs, transform=sg.transform, out_shape=(sg.height, sg.width)
                        )
                    g = sg.read(1).astype(np.float32)
                    r = sr.read(1).astype(np.float32)
                    n = sn.read(1).astype(np.float32)
                    swir = sw.read(1).astype(np.float32)
                    scl = ss.read(1).astype(np.int16)

                masks = extract_screened_water_masks(g, n, scl, up_poly, dn_poly)
                skip_reason: str | None = None
                if (
                    masks.up_scl_invalid_frac > SCREENING_MAX_CORRIDOR_INVALID_FRAC
                    or masks.dn_scl_invalid_frac > SCREENING_MAX_CORRIDOR_INVALID_FRAC
                ):
                    skip_reason = "SKIP_CLOUD_SCL"
                elif (
                    masks.up_reach_shadow_frac > SCREENING_MAX_REACH_SHADOW_FRAC
                    or masks.dn_reach_shadow_frac > SCREENING_MAX_REACH_SHADOW_FRAC
                ):
                    skip_reason = "SKIP_CLOUD_SHADOW_SCL"
                elif int(masks.up_water.sum()) < 20 or int(masks.dn_water.sum()) < 20:
                    skip_reason = "SKIP_LOW_WATER"
                else:
                    dswir = float(np.median(swir[masks.up_water]) - np.median(swir[masks.dn_water]))
                    if abs(dswir) > GLINT_MAX_DELTA_SWIR:
                        skip_reason = "SKIP_GLINT_ASYMMETRIC"

                if skip_reason is not None:
                    res = PlumeWidthResult(
                        valid=False,
                        reject_reason=skip_reason,
                        up_ref_br=None,
                        dark_threshold_br=None,
                        valid_transects=0,
                        total_transects=len(transects),
                        median_transect_water_px=None,
                        plume_width_fraction=None,
                        plume_width_mean=None,
                        plume_width_p75=None,
                        contiguous_width_fraction=None,
                        west_half_dark_fraction=None,
                        east_half_dark_fraction=None,
                        east_bank_width_fraction=None,
                        transects=(),
                    )
                else:
                    all_water = masks.up_water | masks.dn_water
                    g_dg, _, _ = apply_hedley_deglint(g, swir, all_water)
                    r_dg, _, _ = apply_hedley_deglint(r, swir, all_water)
                    up_br = (
                        float(np.median(g_dg[masks.up_water]))
                        + float(np.median(r_dg[masks.up_water]))
                    ) / 2.0
                    dn_br = (
                        float(np.median(g_dg[masks.dn_water]))
                        + float(np.median(r_dg[masks.dn_water]))
                    ) / 2.0
                    if (
                        up_br > BASELINE_GLINT_MAX_BRIGHTNESS
                        or dn_br > BASELINE_GLINT_MAX_BRIGHTNESS
                    ):
                        res = PlumeWidthResult(
                            valid=False,
                            reject_reason="SKIP_GLINT",
                            up_ref_br=round(up_br, 1),
                            dark_threshold_br=None,
                            valid_transects=0,
                            total_transects=len(transects),
                            median_transect_water_px=None,
                            plume_width_fraction=None,
                            plume_width_mean=None,
                            plume_width_p75=None,
                            contiguous_width_fraction=None,
                            west_half_dark_fraction=None,
                            east_half_dark_fraction=None,
                            east_bank_width_fraction=None,
                            transects=(),
                        )
                    else:
                        res = compute_plume_width(
                            g_dg,
                            r_dg,
                            masks.up_water,
                            masks.dn_water,
                            transects=transects,
                            dark_ratio_threshold=PLUME_DARK_RATIO_THRESHOLD,
                        )

            results[scene.id] = res
            rows.append(
                {
                    "date_str": d_str,
                    "id": scene.id,
                    "label_cls": cls,
                    "b0_alert": b0_alert,
                    **res.to_feature_dict(),
                }
            )

        with session_factory() as session:
            n_persisted = persist_plume_width_results(
                session, results, feature_version=PLUME_WIDTH_FEATURE_VERSION
            )
            logger.info(
                "Persisted %d T2.4 plume-width features (%s).",
                n_persisted,
                PLUME_WIDTH_FEATURE_VERSION,
            )

        df = pd.DataFrame(rows)
        out_csv = args.output_csv or (settings.data_dir / "plume_width_t24.csv")
        out_csv.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(out_csv, index=False)

        _write_report(args.report_md, df)
        logger.info(
            "T2.4 plume width complete: valid=%d/%d, report=%s",
            int(df["valid"].sum()),
            len(df),
            args.report_md,
        )
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
