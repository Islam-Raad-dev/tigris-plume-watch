"""Offline tests for blind label pack sampling, chip rendering, and CSV privacy (T1.5)."""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

from tpw.process.label_pack import (
    VALID_LABEL_CLASSES,
    render_scene_chip,
    select_label_pack_entries,
    write_label_pack_metadata,
)


def _make_synthetic_baseline_df() -> pd.DataFrame:
    rows = []
    idx = 0
    for year in range(2018, 2027):
        for month in range(1, 13):
            for rep in range(3):
                idx += 1
                is_err = year == 2018 and month == 3 and rep == 2
                is_alert = (not is_err) and (idx % 12 == 0)
                status = "ERR" if is_err else ("ALERT" if is_alert else "NORMAL")
                rows.append(
                    {
                        "date": f"{year}-{month:02d}-{rep + 1:02d}",
                        "year": year,
                        "id": f"S2A_38SMB_{year}{month:02d}{rep + 1:02d}_0_L2A",
                        "status": status,
                        "alert": is_alert,
                        "rz_dark": 2.1 if is_alert else 0.2,
                        "dn_over_up": 0.75 if is_alert else 0.96,
                    }
                )
    return pd.DataFrame(rows)


def test_select_label_pack_entries_stratifies_shuffles_and_adds_blind_relabels() -> None:
    df = _make_synthetic_baseline_df()
    expected_alerts = int((df["alert"] & (df["status"] != "ERR")).sum())

    entries1 = select_label_pack_entries(df, n_non_alerts=120, n_relabel=20, seed=42)
    entries2 = select_label_pack_entries(df, n_non_alerts=120, n_relabel=20, seed=42)
    assert entries1 == entries2  # deterministic for same seed

    assert len(entries1) == expected_alerts + 120 + 20

    pass1 = [e for e in entries1 if e.pass_num == 1]
    pass2 = [e for e in entries1 if e.pass_num == 2]
    assert len(pass1) == expected_alerts + 120
    assert len(pass2) == 20

    # All alerts must be included in pass 1, zero ERR scenes
    alert_ids = set(df.loc[df["alert"] & (df["status"] != "ERR"), "id"])
    err_ids = set(df.loc[df["status"] == "ERR", "id"])
    pass1_ids = {e.scene_id for e in pass1}
    assert alert_ids.issubset(pass1_ids)
    assert err_ids.isdisjoint(pass1_ids)

    # Every pass-2 scene must exist in pass-1 with a distinct chip_id
    pass2_ids = {e.scene_id for e in pass2}
    assert len(pass2_ids) == 20
    assert pass2_ids.issubset(pass1_ids)
    assert len({e.chip_id for e in entries1}) == len(entries1)

    # Non-alert sample must cover all years and all 12 months
    non_alert_ids = {e.scene_id for e in pass1 if e.stratum == "non_alert"}
    non_alert_df = df[df["id"].isin(non_alert_ids)]
    assert set(non_alert_df["year"]) == set(range(2018, 2027))
    months = {int(d.split("-")[1]) for d in non_alert_df["date"]}
    assert months == set(range(1, 13))

    # Order must be shuffled (not grouped with all alerts first)
    strata_order = [e.stratum for e in entries1]
    assert strata_order != sorted(strata_order)
    assert strata_order != sorted(strata_order, reverse=True)


def test_render_scene_chip_produces_side_by_side_rgb_png(tmp_path: Path) -> None:
    h, w = 300, 300
    red = np.full((h, w), 1400.0, dtype=np.float32)
    green = np.full((h, w), 1300.0, dtype=np.float32)
    blue = np.full((h, w), 1100.0, dtype=np.float32)
    nir = np.full((h, w), 2400.0, dtype=np.float32)
    # Add water strip
    nir[100:280, 40:90] = 400.0
    green[100:280, 40:90] = 1200.0
    red[100:280, 40:90] = 1100.0
    blue[100:280, 40:90] = 900.0

    out_png = tmp_path / "chip_001.png"
    render_scene_chip(
        chip_id="chip_001",
        red=red,
        green=green,
        blue=blue,
        nir=nir,
        output_path=out_png,
    )

    assert out_png.is_file()
    with Image.open(out_png) as img:
        assert img.mode == "RGB"
        assert img.size[0] > 600
        assert img.size[1] > 300


def test_write_label_pack_metadata_hides_scores_dates_and_scene_ids(tmp_path: Path) -> None:
    df = _make_synthetic_baseline_df()
    entries = select_label_pack_entries(df, n_non_alerts=24, n_relabel=6, seed=7)

    paths = write_label_pack_metadata(tmp_path, entries, seed=7)
    labels_csv = paths["labels_csv"]
    blind_key = paths["blind_key"]
    guide_md = paths["guide_md"]

    assert labels_csv.is_file()
    assert blind_key.is_file()
    assert guide_md.is_file()

    raw_csv_text = labels_csv.read_text(encoding="utf-8")
    for forbidden in ("S2A_", "S2B_", "S2C_", "rz_dark", "dn_over_up", "alert", "pass_num"):
        assert forbidden not in raw_csv_text

    with labels_csv.open(encoding="utf-8", newline="") as fp:
        reader = csv.DictReader(fp)
        assert reader.fieldnames == ["chip_id", "image_file", "cls", "notes"]
        rows = list(reader)
        assert len(rows) == len(entries)
        # Agent never creates labels: every cls and notes cell must be empty
        assert all(row["cls"] == "" and row["notes"] == "" for row in rows)

    key_data = json.loads(blind_key.read_text(encoding="utf-8"))
    assert tuple(key_data["valid_classes"]) == VALID_LABEL_CLASSES
    assert len(key_data["entries"]) == len(entries)
    pass_counts = Counter(item["pass_num"] for item in key_data["entries"])
    assert pass_counts[2] == 6
