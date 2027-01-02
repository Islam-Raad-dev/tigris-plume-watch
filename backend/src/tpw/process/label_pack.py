"""Offline blind label-pack generator per PRD P5 (T1.5).

Samples all baseline alerts plus stratified non-alerts across years and months, adds blind
relabel duplicates, shuffles everything under anonymous chip IDs, renders side-by-side RGB
and water-contrast chips, and emits a blank labels.csv with zero model scores or dates.
"""

from __future__ import annotations

import csv
import json
import random
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import rasterio
from PIL import Image, ImageDraw

from tpw.config import (
    BASELINE_DN_SLICE,
    BASELINE_NDWI_THRESHOLD,
    BASELINE_UP_SLICE,
)
from tpw.db.models import utc_now

# Label classes defined in PRD P5 (agent NEVER creates labels; only the owner labels).
VALID_LABEL_CLASSES: tuple[str, ...] = (
    "invalid",
    "normal",
    "narrow",
    "wide",
    "uncertain",
)
CHIP_BANDS: tuple[str, ...] = ("blue", "green", "red", "nir")


@dataclass(frozen=True, slots=True)
class LabelPackEntry:
    """Single anonymous labeling task item mapped internally to (scene_id, pass_num)."""

    chip_id: str
    image_file: str
    scene_id: str
    pass_num: int
    stratum: str


def _parse_year_month(row_date: str, row_year: int | None = None) -> tuple[int, int]:
    parts = str(row_date).split("-")
    year = int(parts[0]) if len(parts) >= 2 else int(row_year or 0)
    month = int(parts[1]) if len(parts) >= 2 else 1
    return year, month


def select_label_pack_entries(
    baseline_df: pd.DataFrame,
    *,
    n_non_alerts: int = 120,
    n_relabel: int = 20,
    seed: int = 42,
) -> list[LabelPackEntry]:
    """Select all alerts + stratified non-alerts + blind relabels, shuffled anonymously."""
    rng = random.Random(seed)

    usable = baseline_df[baseline_df["status"] != "ERR"].copy()
    alert_mask = usable["alert"].astype(bool)
    alerts_df = usable[alert_mask].sort_values("id")
    non_alerts_df = usable[~alert_mask].sort_values("id")

    alert_ids = alerts_df["id"].astype(str).tolist()

    # Stratify non-alerts evenly across (year, month) buckets via deterministic round-robin
    buckets: dict[tuple[int, int], list[str]] = defaultdict(list)
    for row in non_alerts_df.itertuples(index=False):
        ym = _parse_year_month(str(row.date), int(row.year))
        buckets[ym].append(str(row.id))

    for ids in buckets.values():
        rng.shuffle(ids)

    bucket_keys = sorted(buckets.keys())
    rng.shuffle(bucket_keys)

    selected_non_alert_ids: list[str] = []
    target_non_alerts = min(n_non_alerts, len(non_alerts_df))
    while len(selected_non_alert_ids) < target_non_alerts:
        progressed = False
        for key in bucket_keys:
            if buckets[key]:
                selected_non_alert_ids.append(buckets[key].pop())
                progressed = True
                if len(selected_non_alert_ids) >= target_non_alerts:
                    break
        if not progressed:
            break

    # Build pass-1 items
    raw_items: list[tuple[str, int, str]] = [
        (sid, 1, "alert") for sid in alert_ids
    ] + [
        (sid, 1, "non_alert") for sid in selected_non_alert_ids
    ]

    # Pick blind relabel subset balanced between alerts and non-alerts
    target_relabel = min(n_relabel, len(raw_items))
    n_relabel_alerts = min(target_relabel // 2, len(alert_ids))
    n_relabel_non_alerts = min(target_relabel - n_relabel_alerts, len(selected_non_alert_ids))
    # Top up from whichever stratum still has spare scenes if one was smaller
    shortfall = target_relabel - (n_relabel_alerts + n_relabel_non_alerts)
    if shortfall > 0:
        extra_alerts = min(shortfall, len(alert_ids) - n_relabel_alerts)
        n_relabel_alerts += extra_alerts
        shortfall -= extra_alerts
    if shortfall > 0:
        n_relabel_non_alerts += min(shortfall, len(selected_non_alert_ids) - n_relabel_non_alerts)

    relabel_alert_ids = rng.sample(alert_ids, n_relabel_alerts) if n_relabel_alerts > 0 else []
    relabel_non_alert_ids = (
        rng.sample(selected_non_alert_ids, n_relabel_non_alerts)
        if n_relabel_non_alerts > 0
        else []
    )
    raw_items.extend((sid, 2, "alert") for sid in relabel_alert_ids)
    raw_items.extend((sid, 2, "non_alert") for sid in relabel_non_alert_ids)

    # Shuffle all pass-1 and pass-2 items together before assigning anonymous chip IDs
    rng.shuffle(raw_items)
    width = max(3, len(str(len(raw_items))))
    entries: list[LabelPackEntry] = []
    for idx, (scene_id, pass_num, stratum) in enumerate(raw_items, start=1):
        chip_id = f"chip_{idx:0{width}d}"
        entries.append(
            LabelPackEntry(
                chip_id=chip_id,
                image_file=f"chips/{chip_id}.png",
                scene_id=scene_id,
                pass_num=pass_num,
                stratum=stratum,
            )
        )
    return entries


def _stretch_channel(arr: np.ndarray, low: float, high: float, gamma: float = 0.85) -> np.ndarray:
    denom = max(high - low, 1e-6)
    norm = np.clip((arr - low) / denom, 0.0, 1.0)
    return np.clip((norm**gamma) * 255.0, 0.0, 255.0).astype(np.uint8)


def render_scene_chip(
    *,
    chip_id: str,
    red: np.ndarray,
    green: np.ndarray,
    blue: np.ndarray,
    nir: np.ndarray,
    output_path: Path,
) -> Path:
    """Render an anonymous side-by-side True Color + Water Contrast PNG chip."""
    r = np.asarray(red, dtype=np.float32)
    g = np.asarray(green, dtype=np.float32)
    b = np.asarray(blue, dtype=np.float32)
    n = np.asarray(nir, dtype=np.float32)
    h, w = r.shape

    # Left panel: fixed physical reflectance scale so glare/dust/clouds stay visibly bright
    left_rgb = np.stack(
        [
            _stretch_channel(r, 200.0, 3200.0, gamma=0.85),
            _stretch_channel(g, 200.0, 3200.0, gamma=0.85),
            _stretch_channel(b, 200.0, 3200.0, gamma=0.85),
        ],
        axis=-1,
    )

    # Right panel: water-only contrast stretch (NDWI > 0.02) over dimmed land background
    ndwi = (g - n) / (g + n + np.float32(1e-6))
    water_mask = ndwi > BASELINE_NDWI_THRESHOLD
    right_rgb = (left_rgb.astype(np.float32) * 0.42).astype(np.uint8)
    if int(water_mask.sum()) >= 20:
        w_vals = np.concatenate([r[water_mask], g[water_mask], b[water_mask]])
        lo = float(np.percentile(w_vals, 2))
        hi = float(np.percentile(w_vals, 98))
        if hi - lo < 100.0:
            hi = lo + 100.0
        water_stretched = np.stack(
            [
                _stretch_channel(r, lo, hi, gamma=0.9),
                _stretch_channel(g, lo, hi, gamma=0.9),
                _stretch_channel(b, lo, hi, gamma=0.9),
            ],
            axis=-1,
        )
        right_rgb[water_mask] = water_stretched[water_mask]

    header_h = 36
    pad = 12
    canvas_w = pad * 3 + w * 2
    canvas_h = header_h + h + pad
    canvas = Image.new("RGB", (canvas_w, canvas_h), color=(20, 24, 30))
    canvas.paste(Image.fromarray(left_rgb, mode="RGB"), (pad, header_h))
    right_x = pad * 2 + w
    canvas.paste(Image.fromarray(right_rgb, mode="RGB"), (right_x, header_h))

    draw = ImageDraw.Draw(canvas)
    draw.text((pad, 10), f"{chip_id} | True Color (Fixed Scale)", fill=(240, 244, 248))
    draw.text(
        (right_x, 10),
        "Water Contrast (NDWI > 0.02) | UP/DN boxes",
        fill=(180, 225, 255),
    )

    # Subtle UP and DN reference outlines on the right panel only (scaled if chip != 300x300)
    ur0, ur1, uc0, uc1 = BASELINE_UP_SLICE
    dr0, dr1, dc0, dc1 = BASELINE_DN_SLICE
    if h == 300 and w == 300:
        draw.rectangle(
            [right_x + uc0, header_h + ur0, right_x + uc1, header_h + ur1],
            outline=(110, 230, 180),
            width=1,
        )
        draw.text((right_x + uc0 + 3, header_h + ur0 + 2), "UP", fill=(110, 230, 180))
        draw.rectangle(
            [right_x + dc0, header_h + dr0, right_x + dc1, header_h + dr1],
            outline=(255, 190, 90),
            width=1,
        )
        draw.text((right_x + dc0 + 3, header_h + dr0 + 2), "DN", fill=(255, 190, 90))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output_path, format="PNG", optimize=True)
    return output_path


def render_cached_scene_chip(
    *,
    chip_id: str,
    scene_dir: Path,
    output_path: Path,
) -> Path:
    """Load cached blue/green/red/nir GeoTIFF windows and render an anonymous PNG chip."""
    bands: dict[str, np.ndarray] = {}
    for band in CHIP_BANDS:
        with rasterio.open(scene_dir / f"{band}.tif") as src:
            bands[band] = src.read(1).astype(np.float32)
    return render_scene_chip(
        chip_id=chip_id,
        red=bands["red"],
        green=bands["green"],
        blue=bands["blue"],
        nir=bands["nir"],
        output_path=output_path,
    )


def write_label_pack_metadata(
    output_dir: Path,
    entries: Sequence[LabelPackEntry],
    *,
    seed: int,
) -> dict[str, Path]:
    """Write blank labels.csv (no scores/dates/IDs), separate _blind_key.json, and guide."""
    output_dir.mkdir(parents=True, exist_ok=True)
    labels_csv = output_dir / "labels.csv"
    blind_key = output_dir / "_blind_key.json"
    guide_md = output_dir / "README_LABELING.md"

    with labels_csv.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=["chip_id", "image_file", "cls", "notes"])
        writer.writeheader()
        for entry in entries:
            writer.writerow(
                {
                    "chip_id": entry.chip_id,
                    "image_file": entry.image_file,
                    "cls": "",
                    "notes": "",
                }
            )

    key_payload: dict[str, Any] = {
        "seed": seed,
        "created_at_utc": utc_now().isoformat(),
        "valid_classes": list(VALID_LABEL_CLASSES),
        "total_chips": len(entries),
        "entries": [
            {
                "chip_id": e.chip_id,
                "image_file": e.image_file,
                "scene_id": e.scene_id,
                "pass_num": e.pass_num,
                "stratum": e.stratum,
            }
            for e in entries
        ],
    }
    blind_key.write_text(json.dumps(key_payload, indent=2), encoding="utf-8")

    guide_text = """# Offline Labeling Guide | دليل التصنيف اليدوي (T1.5 / T1.6)

Open each PNG inside `chips/` and fill the `cls` column in `labels.csv` using
**only** one of the five exact labels below (lowercase English).
Leave `_blind_key.json` closed until after you finish so the 20 consistency
duplicates remain blind.

## Valid classes (`cls`)
- `invalid`: Cloud, dust/haze, or strong sun glint hiding river water.
- `normal`: Clear view; downstream (`DN`) looks similar to upstream (`UP`).
- `narrow`: Clear view with a thin dark ribbon hugging one bank downstream.
- `wide`: Clear view with a dark plume across most of the downstream width.
- `uncertain`: Partly readable, but not clear enough to pick a class.

## Notes
- Left panel: True Color RGB on a fixed reflectance scale (glint/dust stay bright).
- Right panel: Water-only stretch (`NDWI > 0.02`) with `UP` and `DN` boxes.
- Visual labels are not lab water-quality truth; judge only from the chip.
- Save `labels.csv` when finished and tell the agent to run T1.6 import.
"""
    guide_md.write_text(guide_text, encoding="utf-8")

    return {
        "labels_csv": labels_csv,
        "blind_key": blind_key,
        "guide_md": guide_md,
    }
