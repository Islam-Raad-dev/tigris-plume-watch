"""Offline unit tests for T1.6 label import, AI provenance, relabel agreement, and wide dates."""

from __future__ import annotations

import csv
import json
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import pytest

from tpw.db import Label, Scene, create_db_engine, make_session_factory, upgrade_database
from tpw.process.labels import (
    LABEL_SOURCE_AI_CONSENSUS,
    build_label_report,
    format_label_report_markdown,
    load_and_validate_labels,
    persist_labels,
)


def _setup_mock_pack(tmp_path: Path) -> tuple[Path, Path, pd.DataFrame]:
    key_entries = [
        {"chip_id": "chip_001", "scene_id": "S2A_APR05", "pass_num": 1, "stratum": "alert"},
        {"chip_id": "chip_002", "scene_id": "S2A_APR05", "pass_num": 2, "stratum": "alert"},
        {"chip_id": "chip_003", "scene_id": "S2B_2018_07", "pass_num": 1, "stratum": "alert"},
        {"chip_id": "chip_004", "scene_id": "S2B_2018_07", "pass_num": 2, "stratum": "alert"},
        {"chip_id": "chip_005", "scene_id": "S2A_NORM", "pass_num": 1, "stratum": "non_alert"},
        {"chip_id": "chip_006", "scene_id": "S2A_UNC", "pass_num": 1, "stratum": "non_alert"},
    ]
    blind_key = tmp_path / "_blind_key.json"
    blind_key.write_text(json.dumps({"entries": key_entries}), encoding="utf-8")

    labels_csv = tmp_path / "labels_ai.csv"
    rows = [
        {
            "chip_id": "chip_001",
            "image_file": "chips/chip_001.png",
            "cls": "wide",
            "round_1": "wide",
            "round_2": "wide",
            "round_3": "wide",
            "round_4": "wide",
            "round_5": "wide",
            "notes": "AI_LABEL_NOT_GROUND_TRUTH|consensus_5of5",
        },
        {
            "chip_id": "chip_002",
            "image_file": "chips/chip_002.png",
            "cls": "wide",
            "round_1": "wide",
            "round_2": "wide",
            "round_3": "wide",
            "round_4": "wide",
            "round_5": "wide",
            "notes": "AI_LABEL_NOT_GROUND_TRUTH|consensus_5of5",
        },
        {
            "chip_id": "chip_003",
            "image_file": "chips/chip_003.png",
            "cls": "wide",
            "round_1": "wide",
            "round_2": "narrow",
            "round_3": "wide",
            "round_4": "wide",
            "round_5": "wide",
            "notes": "AI_LABEL_NOT_GROUND_TRUTH|consensus_4of5",
        },
        {
            "chip_id": "chip_004",
            "image_file": "chips/chip_004.png",
            "cls": "wide",
            "round_1": "wide",
            "round_2": "narrow",
            "round_3": "wide",
            "round_4": "wide",
            "round_5": "wide",
            "notes": "AI_LABEL_NOT_GROUND_TRUTH|consensus_4of5",
        },
        {
            "chip_id": "chip_005",
            "image_file": "chips/chip_005.png",
            "cls": "normal",
            "round_1": "normal",
            "round_2": "normal",
            "round_3": "normal",
            "round_4": "normal",
            "round_5": "normal",
            "notes": "AI_LABEL_NOT_GROUND_TRUTH|consensus_5of5",
        },
        {
            "chip_id": "chip_006",
            "image_file": "chips/chip_006.png",
            "cls": "uncertain",
            "round_1": "normal",
            "round_2": "narrow",
            "round_3": "wide",
            "round_4": "normal",
            "round_5": "narrow",
            "notes": "AI_LABEL_NOT_GROUND_TRUTH|disputed",
        },
    ]
    with labels_csv.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    baseline_df = pd.DataFrame(
        [
            {
                "id": "S2A_APR05",
                "date": "2026-04-05",
                "year": 2026,
                "status": "ALERT",
                "alert": True,
                "rz_dark": 3.52,
            },
            {
                "id": "S2B_2018_07",
                "date": "2018-07-15",
                "year": 2018,
                "status": "ALERT",
                "alert": True,
                "rz_dark": 2.40,
            },
            {
                "id": "S2A_NORM",
                "date": "2021-01-10",
                "year": 2021,
                "status": "NORMAL",
                "alert": False,
                "rz_dark": 0.10,
            },
            {
                "id": "S2A_UNC",
                "date": "2023-06-12",
                "year": 2023,
                "status": "NORMAL",
                "alert": False,
                "rz_dark": 0.90,
            },
        ]
    )
    return labels_csv, blind_key, baseline_df


def test_load_and_validate_labels_rejects_invalid_class(tmp_path: Path) -> None:
    labels_csv, blind_key, _ = _setup_mock_pack(tmp_path)
    bad_csv = tmp_path / "bad.csv"
    bad_csv.write_text(
        "chip_id,image_file,cls,notes\nchip_001,chips/chip_001.png,bogus,\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Invalid label class"):
        load_and_validate_labels(bad_csv, blind_key, source=LABEL_SOURCE_AI_CONSENSUS)


def test_persist_labels_stores_ai_source_idempotently(tmp_path: Path) -> None:
    labels_csv, blind_key, baseline_df = _setup_mock_pack(tmp_path)
    records, _sha = load_and_validate_labels(
        labels_csv, blind_key, source=LABEL_SOURCE_AI_CONSENSUS
    )

    db_url = f"sqlite:///{tmp_path / 'labels.db'}"
    upgrade_database(db_url)
    engine = create_db_engine(db_url)
    session_factory = make_session_factory(engine)
    try:
        with session_factory() as session:
            for row in baseline_df.itertuples(index=False):
                session.add(
                    Scene(
                        id=str(row.id),
                        acquired_at=datetime.fromisoformat(f"{row.date}T07:50:00+00:00").astimezone(
                            UTC
                        ),
                        platform="sentinel-2a",
                        cloud=1.0,
                    )
                )
            session.commit()

            ins1, upd1 = persist_labels(session, records)
            assert (ins1, upd1) == (6, 0)

            # Re-run must be idempotent (0 new inserts, 0 duplicates)
            ins2, upd2 = persist_labels(session, records)
            assert ins2 == 0
            assert session.query(Label).count() == 6

            lbl = session.get(Label, ("S2A_APR05", 1))
            assert lbl is not None
            assert lbl.cls == "wide"
            assert lbl.source == LABEL_SOURCE_AI_CONSENSUS
            assert lbl.notes is not None and "AI_LABEL_NOT_GROUND_TRUTH" in lbl.notes
    finally:
        engine.dispose()


def test_label_report_computes_cross_round_agreement_and_wide_date_split(tmp_path: Path) -> None:
    labels_csv, blind_key, baseline_df = _setup_mock_pack(tmp_path)
    records, sha = load_and_validate_labels(
        labels_csv, blind_key, source=LABEL_SOURCE_AI_CONSENSUS
    )

    report = build_label_report(
        records,
        baseline_df,
        source=LABEL_SOURCE_AI_CONSENSUS,
        csv_path=labels_csv,
        csv_sha256=sha,
    )

    assert report.total_chips == 6
    assert report.unique_scenes == 4
    assert report.pass1_counts["wide"] == 2
    assert report.wide_in_april_2026 == 1
    assert report.wide_outside_april_2026 == 1
    assert report.wide_by_year == {2018: 1, 2026: 1}
    assert report.wide_by_year_month == {"2018-07": 1, "2026-04": 1}

    # Merged duplicate agreement: 2/2 (100%), cross-round on pair 1: 20/20 + pair 2: 12/20 = 32/40
    assert report.relabel_agreement.n_pairs == 2
    assert report.relabel_agreement.exact_matches == 2
    assert report.relabel_agreement.cross_round_total == 40
    assert report.relabel_agreement.cross_round_matches == 32
    assert report.relabel_agreement.within_context_caveat is True

    md = format_label_report_markdown(report)
    assert "AI labels, not ground truth" in md
    assert "2018-07-15" in md
    assert "2026-04-05" in md
    assert "outside april 2026" in md.lower()
