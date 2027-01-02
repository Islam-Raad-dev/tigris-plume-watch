"""Label import, provenance tracking, relabel agreement, and wide-event date spread (T1.6)."""

from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
from sklearn.metrics import cohen_kappa_score
from sqlalchemy.orm import Session

from tpw.db.models import Label, utc_now
from tpw.process.label_pack import VALID_LABEL_CLASSES

LABEL_SOURCE_OWNER = "owner_manual"
LABEL_SOURCE_AI_CONSENSUS = "ai_consensus_5round"
APRIL_2026_PREFIX = "2026-04"


@dataclass(frozen=True, slots=True)
class ImportedLabelRecord:
    """Validated label row decoded via _blind_key.json with explicit provenance."""

    chip_id: str
    scene_id: str
    pass_num: int
    stratum: str
    cls: str
    source: str
    notes: str | None
    rounds: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class RelabelAgreement:
    """Consistency summary across the 20 blind duplicate pairs."""

    n_pairs: int
    exact_matches: int
    exact_rate: float
    cohen_kappa: float | None
    cross_round_matches: int | None
    cross_round_total: int | None
    cross_round_rate: float | None
    within_context_caveat: bool


@dataclass(frozen=True, slots=True)
class LabelImportReport:
    """Full summary of imported labels, agreement metrics, and wide-event date spread."""

    source: str
    csv_path: Path
    csv_sha256: str
    total_chips: int
    unique_scenes: int
    all_chip_counts: dict[str, int]
    pass1_counts: dict[str, int]
    pass1_by_stratum: dict[str, dict[str, int]]
    disputed_chips: int | None
    relabel_agreement: RelabelAgreement
    wide_scenes: tuple[dict[str, Any], ...]
    wide_by_year: dict[int, int]
    wide_by_year_month: dict[str, int]
    wide_in_april_2026: int
    wide_outside_april_2026: int


def sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest of a file."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_and_validate_labels(
    labels_csv: Path,
    blind_key_json: Path,
    *,
    source: str,
) -> tuple[list[ImportedLabelRecord], str]:
    """Load labels CSV, join against _blind_key.json, validate classes, and return records + sha."""
    key_payload = json.loads(blind_key_json.read_text(encoding="utf-8"))
    key_by_chip = {str(item["chip_id"]): item for item in key_payload.get("entries", [])}
    valid_set = set(VALID_LABEL_CLASSES)
    digest = sha256_file(labels_csv)

    records: list[ImportedLabelRecord] = []
    seen_chips: set[str] = set()
    with labels_csv.open(encoding="utf-8", newline="") as fp:
        reader = csv.DictReader(fp)
        fieldnames = reader.fieldnames or []
        round_cols = sorted(c for c in fieldnames if c.startswith("round_"))

        for row in reader:
            chip_id = str(row.get("chip_id", "")).strip()
            if chip_id not in key_by_chip:
                raise ValueError(f"Unknown chip_id in {labels_csv}: {chip_id!r}")
            if chip_id in seen_chips:
                raise ValueError(f"Duplicate chip_id in {labels_csv}: {chip_id!r}")
            seen_chips.add(chip_id)

            cls = str(row.get("cls", "")).strip().lower()
            if cls not in valid_set:
                raise ValueError(
                    f"Invalid label class {cls!r} for {chip_id}; "
                    f"expected one of {VALID_LABEL_CLASSES}"
                )

            key_item = key_by_chip[chip_id]
            raw_notes = str(row.get("notes", "")).strip()
            rounds = tuple(str(row[col]).strip().lower() for col in round_cols if row.get(col))
            records.append(
                ImportedLabelRecord(
                    chip_id=chip_id,
                    scene_id=str(key_item["scene_id"]),
                    pass_num=int(key_item["pass_num"]),
                    stratum=str(key_item["stratum"]),
                    cls=cls,
                    source=source,
                    notes=raw_notes or None,
                    rounds=rounds,
                )
            )

    if len(records) != len(key_by_chip):
        missing = sorted(set(key_by_chip) - seen_chips)
        raise ValueError(f"Missing {len(missing)} chip rows from {labels_csv}: {missing[:5]}")

    return records, digest


def persist_labels(
    session: Session,
    records: Sequence[ImportedLabelRecord],
    *,
    labeled_at: datetime | None = None,
) -> tuple[int, int]:
    """Idempotently upsert label records into the label table with provenance."""
    ts = labeled_at or utc_now()
    inserted = 0
    updated = 0

    for rec in records:
        existing = session.get(Label, (rec.scene_id, rec.pass_num))
        if existing is None:
            session.add(
                Label(
                    scene_id=rec.scene_id,
                    pass_num=rec.pass_num,
                    cls=rec.cls,
                    labeled_at=ts,
                    source=rec.source,
                    notes=rec.notes,
                )
            )
            inserted += 1
        else:
            changed = (
                existing.cls != rec.cls
                or existing.source != rec.source
                or existing.notes != rec.notes
            )
            if changed:
                existing.cls = rec.cls
                existing.source = rec.source
                existing.notes = rec.notes
                existing.labeled_at = ts
                updated += 1

    session.commit()
    return inserted, updated


def compute_relabel_agreement(records: Sequence[ImportedLabelRecord]) -> RelabelAgreement:
    """Compute exact agreement, Cohen's kappa, and memory-free cross-round duplicate match."""
    pass1 = {r.scene_id: r for r in records if r.pass_num == 1}
    pass2 = {r.scene_id: r for r in records if r.pass_num == 2}
    paired_ids = sorted(set(pass1) & set(pass2))

    if not paired_ids:
        return RelabelAgreement(
            n_pairs=0,
            exact_matches=0,
            exact_rate=0.0,
            cohen_kappa=None,
            cross_round_matches=None,
            cross_round_total=None,
            cross_round_rate=None,
            within_context_caveat=False,
        )

    y1 = [pass1[sid].cls for sid in paired_ids]
    y2 = [pass2[sid].cls for sid in paired_ids]
    exact_matches = sum(1 for a, b in zip(y1, y2, strict=True) if a == b)
    exact_rate = exact_matches / len(paired_ids)
    kappa = (
        1.0
        if len(set(y1) | set(y2)) == 1
        else float(cohen_kappa_score(y1, y2, labels=list(VALID_LABEL_CLASSES)))
    )

    # If multi-round AI votes exist, compute memory-free cross-round match R_i(A) vs R_j(B), i != j
    has_rounds = all(
        len(pass1[sid].rounds) >= 2 and len(pass1[sid].rounds) == len(pass2[sid].rounds)
        for sid in paired_ids
    )
    cross_matches: int | None = None
    cross_total: int | None = None
    cross_rate: float | None = None
    within_context_caveat = False

    if has_rounds:
        c_match = 0
        c_tot = 0
        for sid in paired_ids:
            ra = pass1[sid].rounds
            rb = pass2[sid].rounds
            for i, va in enumerate(ra):
                for j, vb in enumerate(rb):
                    if i == j:
                        continue
                    c_tot += 1
                    if va == vb:
                        c_match += 1
        cross_matches = c_match
        cross_total = c_tot
        cross_rate = c_match / c_tot if c_tot else 0.0
        within_context_caveat = any(r.source != LABEL_SOURCE_OWNER for r in records)

    return RelabelAgreement(
        n_pairs=len(paired_ids),
        exact_matches=exact_matches,
        exact_rate=exact_rate,
        cohen_kappa=round(kappa, 4),
        cross_round_matches=cross_matches,
        cross_round_total=cross_total,
        cross_round_rate=round(cross_rate, 4) if cross_rate is not None else None,
        within_context_caveat=within_context_caveat,
    )


def build_label_report(
    records: Sequence[ImportedLabelRecord],
    baseline_df: pd.DataFrame,
    *,
    source: str,
    csv_path: Path,
    csv_sha256: str,
) -> LabelImportReport:
    """Build complete class count, relabel agreement, and wide-event date spread report."""
    meta_by_id = baseline_df.set_index("id").to_dict(orient="index")

    all_counts_raw = Counter(r.cls for r in records)
    all_chip_counts = {cls: int(all_counts_raw.get(cls, 0)) for cls in VALID_LABEL_CLASSES}

    pass1_records = [r for r in records if r.pass_num == 1]
    pass1_raw = Counter(r.cls for r in pass1_records)
    pass1_counts = {cls: int(pass1_raw.get(cls, 0)) for cls in VALID_LABEL_CLASSES}

    pass1_by_stratum: dict[str, dict[str, int]] = {}
    for stratum in ("alert", "non_alert"):
        c = Counter(r.cls for r in pass1_records if r.stratum == stratum)
        pass1_by_stratum[stratum] = {cls: int(c.get(cls, 0)) for cls in VALID_LABEL_CLASSES}

    disputed_chips: int | None = None
    if any(r.rounds for r in records):
        disputed_chips = sum(1 for r in records if r.cls == "uncertain")

    relabel = compute_relabel_agreement(records)

    wide_rows: list[dict[str, Any]] = []
    wide_by_year_counter: Counter[int] = Counter()
    wide_by_ym_counter: Counter[str] = Counter()
    wide_in_apr26 = 0
    wide_outside_apr26 = 0

    for rec in pass1_records:
        if rec.cls != "wide":
            continue
        meta = meta_by_id.get(rec.scene_id, {})
        scene_date = str(meta.get("date", "unknown"))
        year = int(meta.get("year", 0)) if meta.get("year") is not None else 0
        ym = scene_date[:7] if len(scene_date) >= 7 else "unknown"
        in_apr26 = scene_date.startswith(APRIL_2026_PREFIX)
        if in_apr26:
            wide_in_apr26 += 1
        else:
            wide_outside_apr26 += 1
        if year:
            wide_by_year_counter[year] += 1
        wide_by_ym_counter[ym] += 1

        rz_val = meta.get("rz_dark")
        dn_up_val = meta.get("dn_over_up")
        wide_rows.append(
            {
                "date": scene_date,
                "year": year,
                "year_month": ym,
                "in_april_2026": in_apr26,
                "scene_id": rec.scene_id,
                "chip_id": rec.chip_id,
                "stratum": rec.stratum,
                "b0_status": str(meta.get("status", "")),
                "b0_alert": bool(meta.get("alert", False)),
                "dn_over_up": None if pd.isna(dn_up_val) else float(dn_up_val),
                "rz_dark": None if pd.isna(rz_val) else float(rz_val),
                "notes": rec.notes or "",
            }
        )

    wide_rows.sort(key=lambda item: (item["date"], item["scene_id"]))

    return LabelImportReport(
        source=source,
        csv_path=csv_path,
        csv_sha256=csv_sha256,
        total_chips=len(records),
        unique_scenes=len(pass1_records),
        all_chip_counts=all_chip_counts,
        pass1_counts=pass1_counts,
        pass1_by_stratum=pass1_by_stratum,
        disputed_chips=disputed_chips,
        relabel_agreement=relabel,
        wide_scenes=tuple(wide_rows),
        wide_by_year=dict(sorted(wide_by_year_counter.items())),
        wide_by_year_month=dict(sorted(wide_by_ym_counter.items())),
        wide_in_april_2026=wide_in_apr26,
        wide_outside_april_2026=wide_outside_apr26,
    )


def format_label_report_markdown(report: LabelImportReport) -> str:
    """Format T1.6 label import report in Markdown with mandatory AI-provenance caveat."""
    is_ai = report.source != LABEL_SOURCE_OWNER
    lines = ["# Label Import Summary (T1.6)", ""]

    if is_ai:
        lines.extend(
            [
                "> **PROVENANCE DISCLAIMER (ADR-005):** These are **AI labels, not ground truth**",
                f"> (`source={report.source}`, imported from `{report.csv_path}`).",
                "> They are 5-round independent AI visual consensus labels, not human-verified",
                "> owner labels or laboratory truth. Inter-round disagreement left",
                f"> **{report.disputed_chips}/{report.total_chips}** chips disputed (`uncertain`).",
                "",
            ]
        )
    else:
        lines.extend(
            [
                f"- **Source:** `{report.source}` (visual owner labels, not laboratory truth)",
                "",
            ]
        )

    lines.extend(
        [
            f"- **Imported file:** `{report.csv_path}`",
            f"- **SHA-256:** `{report.csv_sha256}`",
            f"- **Total chips:** **{report.total_chips}** (`{report.unique_scenes}` unique scenes)",
            "",
            "## Class Counts",
            (
                "| Class | All Chips (N=220) | Unique Scenes (pass 1) "
                "| B0 Alerts Stratum | Non-Alerts Stratum |"
            ),
            "|---|---:|---:|---:|---:|",
        ]
    )
    for cls in VALID_LABEL_CLASSES:
        lines.append(
            f"| `{cls}` | {report.all_chip_counts[cls]} | {report.pass1_counts[cls]} "
            f"| {report.pass1_by_stratum['alert'][cls]} "
            f"| {report.pass1_by_stratum['non_alert'][cls]} |"
        )

    agr = report.relabel_agreement
    lines.extend(
        [
            "",
            "## Blind Duplicate Relabel Agreement",
            f"- **Duplicate pairs:** {agr.n_pairs}",
            (
                f"- **Merged pass-1 vs pass-2 exact match:** {agr.exact_matches}/{agr.n_pairs} "
                f"({agr.exact_rate * 100:.1f}%), Cohen's kappa = `{agr.cohen_kappa}`"
            ),
        ]
    )
    if agr.cross_round_total is not None and agr.cross_round_matches is not None:
        rate_pct = (agr.cross_round_rate or 0.0) * 100.0
        lines.append(
            f"- **Memory-free cross-round duplicate match ($R_i$ vs $R_j$, $i \\ne j$):** "
            f"**{agr.cross_round_matches}/{agr.cross_round_total} ({rate_pct:.1f}%)**"
        )
    if agr.within_context_caveat:
        lines.append(
            "- **Caveat (ADR-005):** Raw within-round 20/20 matching is inflated by shared "
            "subagent context memory recognizing identical PNGs; use the cross-round rate above "
            "as the memory-free consistency measure."
        )

    lines.extend(
        [
            "",
            "## Distribution of `wide` Scenes by Date (Unique pass-1 Scenes)",
            f"- **Total unique `wide` scenes:** **{len(report.wide_scenes)}**",
            f"- **Inside April 2026 (`2026-04`):** **{report.wide_in_april_2026}**",
            f"- **Outside April 2026:** **{report.wide_outside_april_2026}**",
            "",
            "### `wide` Count by Year",
            "| Year | `wide` Scenes |",
            "|---|---:|",
        ]
    )
    for year, count in report.wide_by_year.items():
        lines.append(f"| {year} | {count} |")

    lines.extend(
        [
            "",
            "### `wide` Count by Year-Month",
            "| Year-Month | `wide` Scenes | Period |",
            "|---|---:|---|",
        ]
    )
    for ym, count in report.wide_by_year_month.items():
        period = "April 2026 event" if ym == APRIL_2026_PREFIX else "Outside April 2026"
        lines.append(f"| `{ym}` | {count} | {period} |")

    lines.extend(
        [
            "",
            "### All Unique `wide` Scenes (Chronological)",
            "| Date | Scene ID | Period | Stratum | B0 Status | DN/UP | rz_dark |",
            "|---|---|---|---|---|---:|---:|",
        ]
    )
    for item in report.wide_scenes:
        period = "April 2026" if item["in_april_2026"] else "Outside Apr 2026"
        lines.append(
            f"| {item['date']} | `{item['scene_id']}` | {period} | `{item['stratum']}` "
            f"| `{item['b0_status']}` | {item['dn_over_up']} | {item['rz_dark']} |"
        )

    return "\n".join(lines) + "\n"
