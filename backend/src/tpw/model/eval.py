"""PRD P10 evaluation harness for baselines (B0, B1) and future models (M1-M3) (T2.1).

Enforces:
- Episode clustering (alerts <= 7 days apart form one episode).
- Leave-one-year-out (LOYO) splits with cross-boundary episode exclusion (no event splitting).
- Past-only replay splits (strictly causal, no future leakage).
- Dual `wide` metrics: (1) excluding `uncertain`, (2) treating `uncertain` as non-`wide`.
- Full date distribution of `wide` scenes (April 2026 vs outside April 2026).
- Explicit provenance caveats (ADR-005 provisional AI labels + single documented event).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from tpw.config import (
    EVAL_EPISODE_GAP_DAYS,
    EVAL_EVENT_END_DATE,
    EVAL_EVENT_START_DATE,
    EVAL_TARGET_FIRST_ALERT_DATE,
    RAIN_ROLLING_WINDOW_DAYS,
    RAIN_TRIGGER_LOOKBACK_DAYS,
    RAIN_TRIGGER_THRESHOLD_MM,
)
from tpw.db.models import Feature, Label, RainDay, Scene, utc_now
from tpw.process.labels import LABEL_SOURCE_OWNER


@dataclass(frozen=True, slots=True)
class AlertEpisode:
    """Cluster of consecutive alerts separated by at most gap_days."""

    start_date: date
    end_date: date
    n_alerts: int
    year: int
    overlaps_event: bool


@dataclass(frozen=True, slots=True)
class LoyoSplit:
    """Leave-one-year-out fold with cross-boundary event guard."""

    test_year: int
    train_ids: tuple[str, ...]
    test_ids: tuple[str, ...]
    excluded_boundary_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class PastOnlyStep:
    """Causal past-only replay step where every train date is strictly < test_date."""

    test_date: date
    test_ids: tuple[str, ...]
    train_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class WideBinaryMetrics:
    """Precision/recall/F1 for detecting `wide` under a chosen `uncertain` treatment."""

    mode: str
    n_evaluated: int
    n_wide: int
    tp: int
    fp: int
    fn: int
    tn: int
    precision: float
    recall: float
    f1: float


@dataclass(frozen=True, slots=True)
class DetectorEvaluation:
    """Complete PRD P10 evaluation result for one detector (B0, B1, M1, M2, or M3)."""

    name: str
    description: str
    total_scenes: int
    detector_invalid_scenes: int
    detector_invalid_share: float
    labeled_invalid_scenes: int
    labeled_invalid_share: float
    alerts_on_labeled_invalid: int
    total_alert_days: int
    episodes: tuple[AlertEpisode, ...]
    non_event_episodes: int
    non_event_episodes_per_year: float
    non_event_episodes_by_year: dict[int, int]
    april_2026_first_alert: date | None
    event_episode_first_alert: date | None
    delay_vs_apr5_days: int | None
    wide_excl_uncertain: WideBinaryMetrics
    wide_uncertain_as_non_wide: WideBinaryMetrics


@dataclass(frozen=True, slots=True)
class WideDateSummary:
    """Date distribution of unique pass-1 `wide` scenes."""

    total_wide: int
    in_april_2026: int
    outside_april_2026: int
    by_year: dict[int, int]
    by_year_month: dict[str, int]
    scenes: tuple[dict[str, Any], ...]


@dataclass(frozen=True, slots=True)
class EvaluationBundle:
    """All outputs required to render reports/eval.md."""

    generated_at_utc: datetime
    years: tuple[int, ...]
    label_sources: tuple[str, ...]
    n_labeled_unique: int
    n_labeled_uncertain: int
    n_labeled_invalid: int
    evaluations: tuple[DetectorEvaluation, ...]
    wide_date_summary: WideDateSummary
    rain_episodes: tuple[dict[str, Any], ...]
    loyo_splits: tuple[LoyoSplit, ...]
    april_replay_steps: int


def cluster_alert_episodes(
    alert_dates: Sequence[date],
    *,
    gap_days: int = EVAL_EPISODE_GAP_DAYS,
    event_start: date = EVAL_EVENT_START_DATE,
    event_end: date = EVAL_EVENT_END_DATE,
) -> list[AlertEpisode]:
    """Group sorted alert dates within <= gap_days into episodes and mark event overlap."""
    unique_dates = sorted(set(alert_dates))
    if not unique_dates:
        return []

    clusters: list[list[date]] = [[unique_dates[0]]]
    for current in unique_dates[1:]:
        if (current - clusters[-1][-1]).days <= gap_days:
            clusters[-1].append(current)
        else:
            clusters.append([current])

    episodes: list[AlertEpisode] = []
    for cluster in clusters:
        start_d = cluster[0]
        end_d = cluster[-1]
        overlaps = not (end_d < event_start or start_d > event_end)
        episodes.append(
            AlertEpisode(
                start_date=start_d,
                end_date=end_d,
                n_alerts=len(cluster),
                year=start_d.year,
                overlaps_event=overlaps,
            )
        )
    return episodes


def compute_rain_b1_series(
    rain_df: pd.DataFrame,
    *,
    rolling_days: int = RAIN_ROLLING_WINDOW_DAYS,
    lookback_days: int = RAIN_TRIGGER_LOOKBACK_DAYS,
    threshold_mm: float = RAIN_TRIGGER_THRESHOLD_MM,
) -> pd.DataFrame:
    """Compute strictly causal B1 rain-only flags (PRD P6 F6).

    On day d:
      rain_sum_17d(d) = sum of daily mm over [d - rolling_days + 1 .. d]
      rain_peak_17d_in_prior_14d(d) = max of rain_sum_17d over [d - lookback_days + 1 .. d]
      b1_alert(d) = rain_peak_17d_in_prior_14d(d) >= threshold_mm
    """
    if rain_df.empty:
        return pd.DataFrame(
            columns=["date", "mm", "rain_sum_17d", "rain_peak_17d_in_prior_14d", "b1_alert"]
        )

    df = rain_df.copy()
    df["date"] = pd.to_datetime(df["date"]).dt.date
    df = df.sort_values("date").drop_duplicates(subset=["date"], keep="last")

    min_d = df["date"].iloc[0]
    max_d = df["date"].iloc[-1]
    all_days = [min_d + timedelta(days=i) for i in range((max_d - min_d).days + 1)]
    full = pd.DataFrame({"date": all_days}).merge(df[["date", "mm"]], on="date", how="left")
    mm_filled = full["mm"].fillna(0.0).astype(float)

    full["rain_sum_17d"] = mm_filled.rolling(rolling_days, min_periods=1).sum().round(3)
    full["rain_peak_17d_in_prior_14d"] = (
        full["rain_sum_17d"].rolling(lookback_days, min_periods=1).max().round(3)
    )
    full["b1_alert"] = full["rain_peak_17d_in_prior_14d"] >= threshold_mm
    return full


def make_loyo_splits(
    scenes_df: pd.DataFrame,
    *,
    gap_days: int = EVAL_EPISODE_GAP_DAYS,
) -> list[LoyoSplit]:
    """Create leave-one-year-out splits preventing event episodes from splitting across boundary."""
    df = scenes_df.copy()
    df["date"] = pd.to_datetime(df["date"]).dt.date
    years = sorted(int(y) for y in df["year"].dropna().unique())
    splits: list[LoyoSplit] = []

    for test_year in years:
        test_mask = df["year"] == test_year
        test_rows = df[test_mask]
        other_rows = df[~test_mask]
        test_dates = test_rows["date"].tolist()

        excluded: list[str] = []
        kept_train: list[str] = []
        for row in other_rows.itertuples(index=False):
            row_date: date = row.date
            near_boundary = any(abs((row_date - td).days) <= gap_days for td in test_dates)
            if near_boundary:
                excluded.append(str(row.id))
            else:
                kept_train.append(str(row.id))

        splits.append(
            LoyoSplit(
                test_year=test_year,
                train_ids=tuple(sorted(kept_train)),
                test_ids=tuple(sorted(test_rows["id"].astype(str).tolist())),
                excluded_boundary_ids=tuple(sorted(excluded)),
            )
        )
    return splits


def make_past_only_splits(
    scenes_df: pd.DataFrame,
    *,
    start_date: date,
    end_date: date,
) -> list[PastOnlyStep]:
    """Create strictly causal past-only replay steps (all train dates < test_date)."""
    df = scenes_df.copy()
    df["date"] = pd.to_datetime(df["date"]).dt.date
    in_window = df[(df["date"] >= start_date) & (df["date"] <= end_date)]
    unique_test_dates = sorted(set(in_window["date"].tolist()))

    steps: list[PastOnlyStep] = []
    for test_d in unique_test_dates:
        train_ids = tuple(sorted(df.loc[df["date"] < test_d, "id"].astype(str).tolist()))
        test_ids = tuple(sorted(df.loc[df["date"] == test_d, "id"].astype(str).tolist()))
        steps.append(PastOnlyStep(test_date=test_d, test_ids=test_ids, train_ids=train_ids))
    return steps


def compute_wide_metrics(
    y_true_cls: Sequence[str],
    y_pred: Sequence[bool],
    *,
    uncertain_mode: str,
) -> WideBinaryMetrics:
    """Compute binary precision/recall/F1 for `wide` with explicit `uncertain` policy."""
    if uncertain_mode not in {"exclude", "negative"}:
        raise ValueError(f"Unsupported uncertain_mode: {uncertain_mode!r}")

    tp = fp = fn = tn = 0
    for cls, pred in zip(y_true_cls, y_pred, strict=True):
        if uncertain_mode == "exclude" and cls == "uncertain":
            continue
        is_wide = cls == "wide"
        pred_bool = bool(pred)
        if is_wide and pred_bool:
            tp += 1
        elif not is_wide and pred_bool:
            fp += 1
        elif is_wide and not pred_bool:
            fn += 1
        else:
            tn += 1

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2.0 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    return WideBinaryMetrics(
        mode=uncertain_mode,
        n_evaluated=tp + fp + fn + tn,
        n_wide=tp + fn,
        tp=tp,
        fp=fp,
        fn=fn,
        tn=tn,
        precision=round(precision, 4),
        recall=round(recall, 4),
        f1=round(f1, 4),
    )


def evaluate_detector(
    *,
    name: str,
    description: str,
    scenes_df: pd.DataFrame,
    pred_col: str,
    detector_invalid_col: str | None,
    all_alert_dates: Sequence[date],
    years: Sequence[int],
) -> DetectorEvaluation:
    """Compute full PRD P10 metrics for one detector against scenes, alerts, and labels."""
    total_scenes = len(scenes_df)
    if detector_invalid_col is not None:
        det_invalid = int(scenes_df[detector_invalid_col].astype(bool).sum())
    else:
        det_invalid = 0
    det_invalid_share = det_invalid / total_scenes if total_scenes > 0 else 0.0

    labeled = scenes_df[scenes_df["label_cls"].notna()].copy()
    lbl_invalid = int((labeled["label_cls"] == "invalid").sum())
    lbl_invalid_share = lbl_invalid / len(labeled) if len(labeled) > 0 else 0.0
    alerts_on_lbl_invalid = int(
        ((labeled["label_cls"] == "invalid") & labeled[pred_col].astype(bool)).sum()
    )

    episodes = cluster_alert_episodes(all_alert_dates)
    non_event_eps = [ep for ep in episodes if not ep.overlaps_event]
    event_eps = [ep for ep in episodes if ep.overlaps_event]

    by_year_counter = Counter(ep.year for ep in non_event_eps)
    by_year = {int(y): int(by_year_counter.get(int(y), 0)) for y in years}
    n_years = max(len(years), 1)

    apr_dates = sorted(
        d for d in set(all_alert_dates) if EVAL_EVENT_START_DATE <= d <= EVAL_EVENT_END_DATE
    )
    apr_first = apr_dates[0] if apr_dates else None
    event_ep_first = event_eps[0].start_date if event_eps else None
    delay_vs_apr5 = (
        (event_ep_first - EVAL_TARGET_FIRST_ALERT_DATE).days
        if event_ep_first is not None
        else None
    )

    y_cls = labeled["label_cls"].astype(str).tolist()
    y_pred = labeled[pred_col].astype(bool).tolist()
    m_excl = compute_wide_metrics(y_cls, y_pred, uncertain_mode="exclude")
    m_neg = compute_wide_metrics(y_cls, y_pred, uncertain_mode="negative")

    return DetectorEvaluation(
        name=name,
        description=description,
        total_scenes=total_scenes,
        detector_invalid_scenes=det_invalid,
        detector_invalid_share=round(det_invalid_share, 4),
        labeled_invalid_scenes=lbl_invalid,
        labeled_invalid_share=round(lbl_invalid_share, 4),
        alerts_on_labeled_invalid=alerts_on_lbl_invalid,
        total_alert_days=len(set(all_alert_dates)),
        episodes=tuple(episodes),
        non_event_episodes=len(non_event_eps),
        non_event_episodes_per_year=round(len(non_event_eps) / n_years, 2),
        non_event_episodes_by_year=by_year,
        april_2026_first_alert=apr_first,
        event_episode_first_alert=event_ep_first,
        delay_vs_apr5_days=delay_vs_apr5,
        wide_excl_uncertain=m_excl,
        wide_uncertain_as_non_wide=m_neg,
    )


def build_wide_date_summary(scenes_df: pd.DataFrame) -> WideDateSummary:
    """Summarize chronological date spread of unique pass-1 `wide` scenes."""
    wide_df = scenes_df[scenes_df["label_cls"] == "wide"].sort_values(["date", "id"])
    by_year_c: Counter[int] = Counter()
    by_ym_c: Counter[str] = Counter()
    in_apr26 = 0
    outside_apr26 = 0
    rows: list[dict[str, Any]] = []

    for row in wide_df.itertuples(index=False):
        d: date = row.date
        ym = d.strftime("%Y-%m")
        is_apr26 = EVAL_EVENT_START_DATE <= d <= EVAL_EVENT_END_DATE
        if is_apr26:
            in_apr26 += 1
        else:
            outside_apr26 += 1
        by_year_c[d.year] += 1
        by_ym_c[ym] += 1
        rows.append(
            {
                "date": d.isoformat(),
                "year": d.year,
                "year_month": ym,
                "in_april_2026": is_apr26,
                "scene_id": str(row.id),
                "b0_status": str(row.b0_status),
                "b0_alert": bool(row.b0_alert),
                "dn_over_up": None if pd.isna(row.dn_over_up) else float(row.dn_over_up),
                "rz_dark": None if pd.isna(row.rz_dark) else float(row.rz_dark),
                "b1_alert": bool(row.b1_alert),
                "rain_peak_17d_in_prior_14d": (
                    None
                    if pd.isna(row.rain_peak_17d_in_prior_14d)
                    else float(row.rain_peak_17d_in_prior_14d)
                ),
            }
        )

    return WideDateSummary(
        total_wide=len(rows),
        in_april_2026=in_apr26,
        outside_april_2026=outside_apr26,
        by_year=dict(sorted(by_year_c.items())),
        by_year_month=dict(sorted(by_ym_c.items())),
        scenes=tuple(rows),
    )


def evaluate_baselines_from_session(session: Session) -> EvaluationBundle:
    """Load scenes, B0 features, pass-1 labels, and rain_day from DB and evaluate B0 & B1."""
    scenes = session.scalars(select(Scene).order_by(Scene.acquired_at)).all()
    b0_feats = {
        f.scene_id: f.values
        for f in session.scalars(select(Feature).where(Feature.version == "b0")).all()
    }
    pass1_labels = {
        lbl.scene_id: lbl
        for lbl in session.scalars(select(Label).where(Label.pass_num == 1)).all()
    }
    rain_rows = session.scalars(select(RainDay).order_by(RainDay.date)).all()

    rain_raw = pd.DataFrame([{"date": r.date, "mm": r.mm} for r in rain_rows])
    rain_b1 = compute_rain_b1_series(rain_raw)
    rain_by_date = rain_b1.set_index("date").to_dict(orient="index") if not rain_b1.empty else {}

    scene_records: list[dict[str, Any]] = []
    for sc in scenes:
        sc_date = sc.acquired_at.date()
        fv = b0_feats.get(sc.id, {})
        lbl = pass1_labels.get(sc.id)
        r_info = rain_by_date.get(sc_date, {})
        b0_status = str(fv.get("status") or (sc.reject_reason or "UNKNOWN"))
        b0_alert = bool(fv.get("alert", False))
        scene_records.append(
            {
                "id": sc.id,
                "date": sc_date,
                "year": sc_date.year,
                "b0_status": b0_status,
                "b0_alert": b0_alert,
                "b0_invalid": b0_status not in ("ALERT", "NORMAL"),
                "dn_over_up": fv.get("dn_over_up"),
                "rz_dark": fv.get("rz_dark"),
                "b1_alert": bool(r_info.get("b1_alert", False)),
                "rain_sum_17d": r_info.get("rain_sum_17d"),
                "rain_peak_17d_in_prior_14d": r_info.get("rain_peak_17d_in_prior_14d"),
                "label_cls": lbl.cls if lbl is not None else None,
                "label_source": lbl.source if lbl is not None else None,
            }
        )

    scenes_df = pd.DataFrame(scene_records)
    years = tuple(sorted(int(y) for y in scenes_df["year"].unique())) if not scenes_df.empty else ()

    b0_alert_dates = scenes_df.loc[scenes_df["b0_alert"], "date"].tolist()
    b1_alert_dates = rain_b1.loc[rain_b1["b1_alert"], "date"].tolist() if not rain_b1.empty else []

    eval_b0 = evaluate_detector(
        name="B0",
        description="Frozen optical darkening rule (rz_dark >= 1.5, glint > 2200 skipped)",
        scenes_df=scenes_df,
        pred_col="b0_alert",
        detector_invalid_col="b0_invalid",
        all_alert_dates=b0_alert_dates,
        years=years,
    )
    eval_b1 = evaluate_detector(
        name="B1",
        description=(
            f"Rain-only rule (Hamrin {RAIN_ROLLING_WINDOW_DAYS}d rolling sum >= "
            f"{RAIN_TRIGGER_THRESHOLD_MM:.0f} mm within prior {RAIN_TRIGGER_LOOKBACK_DAYS}d)"
        ),
        scenes_df=scenes_df,
        pred_col="b1_alert",
        detector_invalid_col=None,
        all_alert_dates=b1_alert_dates,
        years=years,
    )

    rain_eps_summary: list[dict[str, Any]] = []
    for ep in eval_b1.episodes:
        sub = rain_b1[(rain_b1["date"] >= ep.start_date) & (rain_b1["date"] <= ep.end_date)]
        peak_mm = float(sub["rain_sum_17d"].max()) if not sub.empty else 0.0
        rain_eps_summary.append(
            {
                "start_date": ep.start_date.isoformat(),
                "end_date": ep.end_date.isoformat(),
                "days": ep.n_alerts,
                "peak_17d_mm": round(peak_mm, 1),
                "overlaps_event": ep.overlaps_event,
            }
        )

    label_sources = tuple(sorted({lbl.source for lbl in pass1_labels.values()}))
    n_uncertain = sum(1 for lbl in pass1_labels.values() if lbl.cls == "uncertain")
    n_invalid = sum(1 for lbl in pass1_labels.values() if lbl.cls == "invalid")
    wide_summary = build_wide_date_summary(scenes_df)
    loyo_splits = tuple(make_loyo_splits(scenes_df)) if not scenes_df.empty else ()
    replay_steps = (
        len(
            make_past_only_splits(
                scenes_df,
                start_date=EVAL_EVENT_START_DATE,
                end_date=EVAL_EVENT_END_DATE,
            )
        )
        if not scenes_df.empty
        else 0
    )

    return EvaluationBundle(
        generated_at_utc=utc_now(),
        years=years,
        label_sources=label_sources,
        n_labeled_unique=len(pass1_labels),
        n_labeled_uncertain=n_uncertain,
        n_labeled_invalid=n_invalid,
        evaluations=(eval_b0, eval_b1),
        wide_date_summary=wide_summary,
        rain_episodes=tuple(rain_eps_summary),
        loyo_splits=loyo_splits,
        april_replay_steps=replay_steps,
    )


def format_eval_markdown(bundle: EvaluationBundle) -> str:
    """Render PRD P10 evaluation report Markdown (reports/eval.md)."""
    has_ai_labels = any(src != LABEL_SOURCE_OWNER for src in bundle.label_sources)
    year_span = f"{bundle.years[0]}–{bundle.years[-1]}" if bundle.years else "N/A"
    lines = ["# Evaluation Report: Baselines B0 & B1 (T2.1 / PRD P10)", ""]

    if has_ai_labels:
        lines.extend(
            [
                "> **PROVENANCE DISCLAIMER (ADR-005):** Precision and recall below use",
                "> **AI labels, not ground truth** (`data/label_pack/labels_ai.csv`,",
                f"> sources={list(bundle.label_sources)}). Never describe them as 100% accurate",
                "> or human-verified. Across 5 independent visual AI rounds, `57/220` (`25.9%`)",
                "> chips were disputed (`uncertain`), and memory-free cross-round duplicate",
                "> agreement was `278/400` (`69.5%`) vs within-context inflated `20/20`.",
                "",
            ]
        )

    lines.extend(
        [
            "> **SINGLE-EVENT LIMITATION (PRD P10):** Only **one documented mass fish-kill",
            "> event (April 2026)** is available. One documented event cannot prove general",
            "> detection ability; all numbers below measure historical consistency and",
            "> false-alarm burden across 2018–2026, not verified predictive accuracy.",
            "",
            f"- **Generated (UTC):** `{bundle.generated_at_utc.isoformat()}`",
            f"- **Period covered:** `{year_span}` (`{len(bundle.years)}` years)",
            (
                f"- **Labeled sample (unique pass-1 scenes):** `{bundle.n_labeled_unique}` "
                f"(`wide={bundle.wide_date_summary.total_wide}`, "
                f"`uncertain={bundle.n_labeled_uncertain}`, "
                f"`invalid={bundle.n_labeled_invalid}`)"
            ),
            (
                f"- **Episode clustering rule:** alerts `<= {EVAL_EPISODE_GAP_DAYS}` days apart "
                f"count as one episode; episodes overlapping `{EVAL_EVENT_START_DATE}`.."
                f"`{EVAL_EVENT_END_DATE}` count as the April 2026 event episode."
            ),
            (
                "- **PRD P10 target (target, not a result):** at least 50% fewer non-event "
                "episodes than B0 while still alerting on `2026-04-05`."
            ),
            "",
            "## 1. Baseline Comparison (B0 vs B1)",
            (
                "| Model | Non-Event Episodes (Total) | Non-Event Ep / Yr | "
                "Event Episode Start (Delay vs Apr 5) | April 2026 First Alert | "
                "Detector Invalid Share | Alerts on Labeled `invalid` |"
            ),
            "|---|---:|---:|---|---|---:|---:|",
        ]
    )

    for ev in bundle.evaluations:
        ep_start = (
            ev.event_episode_first_alert.isoformat()
            if ev.event_episode_first_alert
            else "None"
        )
        delay_str = (
            f"{ev.delay_vs_apr5_days:+d} d" if ev.delay_vs_apr5_days is not None else "missed"
        )
        apr_first = ev.april_2026_first_alert.isoformat() if ev.april_2026_first_alert else "None"
        lines.append(
            f"| **{ev.name}** | {ev.non_event_episodes} | {ev.non_event_episodes_per_year:.2f} "
            f"| `{ep_start}` ({delay_str}) | `{apr_first}` "
            f"| {ev.detector_invalid_scenes}/{ev.total_scenes} "
            f"({ev.detector_invalid_share * 100:.1f}%) "
            f"| {ev.alerts_on_labeled_invalid}/{ev.labeled_invalid_scenes} |"
        )

    lines.extend(
        [
            "",
            "### `wide` Precision and Recall (Dual Evaluation)",
            (
                "Computed twice on unique pass-1 labeled scenes: "
                "(A) **excluding `uncertain`** (`N = 150` on the 200-scene pack), and "
                "(B) treating **`uncertain` as non-`wide`** (`N = 200`)."
            ),
            "",
            (
                "| Model | Mode A: `wide` Precision (excluding `uncertain`) | "
                "Mode A: Recall | Mode A: TP/FP/FN/TN | "
                "Mode B: `wide` Precision (`uncertain` as non-`wide`) | "
                "Mode B: Recall | Mode B: TP/FP/FN/TN |"
            ),
            "|---|---:|---:|---|---:|---:|---|",
        ]
    )
    for ev in bundle.evaluations:
        a = ev.wide_excl_uncertain
        b = ev.wide_uncertain_as_non_wide
        lines.append(
            f"| **{ev.name}** | {a.precision:.3f} | {a.recall:.3f} "
            f"| `{a.tp}/{a.fp}/{a.fn}/{a.tn}` "
            f"| {b.precision:.3f} | {b.recall:.3f} "
            f"| `{b.tp}/{b.fp}/{b.fn}/{b.tn}` |"
        )

    lines.extend(["", "## 2. Non-Event Alert Episodes by Year"])
    year_headers = " | ".join(str(y) for y in bundle.years)
    year_seps = " | ".join("---:" for _ in bundle.years)
    lines.append(f"| Model | {year_headers} | Total Non-Event |")
    lines.append(f"|---| {year_seps} |---:|")
    for ev in bundle.evaluations:
        vals = " | ".join(str(ev.non_event_episodes_by_year.get(y, 0)) for y in bundle.years)
        lines.append(f"| **{ev.name}** | {vals} | {ev.non_event_episodes} |")

    ws = bundle.wide_date_summary
    lines.extend(
        [
            "",
            "## 3. Distribution of `wide` Scenes by Date",
            f"- **Total unique `wide` scenes (pass 1):** **{ws.total_wide}**",
            f"- **Inside April 2026 (`2026-04`):** **{ws.in_april_2026}**",
            f"- **Outside April 2026:** **{ws.outside_april_2026}**",
            "",
            "### `wide` Count by Year",
            "| Year | `wide` Scenes |",
            "|---|---:|",
        ]
    )
    for y, cnt in ws.by_year.items():
        lines.append(f"| {y} | {cnt} |")

    lines.extend(
        [
            "",
            "### `wide` Count by Year-Month",
            "| Year-Month | `wide` Scenes | Period |",
            "|---|---:|---|",
        ]
    )
    for ym, cnt in ws.by_year_month.items():
        period = "April 2026 event" if ym == "2026-04" else "Outside April 2026"
        lines.append(f"| `{ym}` | {cnt} | {period} |")

    lines.extend(
        [
            "",
            "### Chronological Table of All Unique `wide` Scenes (with B0 & B1 Flags)",
            (
                "| Date | Scene ID | Period | B0 Status | B0 Alert | DN/UP | rz_dark | "
                "B1 Rain Alert | Rain Peak 17d in Prior 14d (mm) |"
            ),
            "|---|---|---|---|---|---:|---:|---|---:|",
        ]
    )
    for item in ws.scenes:
        period = "April 2026" if item["in_april_2026"] else "Outside Apr 2026"
        lines.append(
            f"| {item['date']} | `{item['scene_id']}` | {period} | `{item['b0_status']}` "
            f"| `{item['b0_alert']}` | {item['dn_over_up']} | {item['rz_dark']} "
            f"| `{item['b1_alert']}` | {item['rain_peak_17d_in_prior_14d']} |"
        )

    lines.extend(
        [
            "",
            "## 4. B1 Rain-Only Episodes Across History (2018–2026)",
            "| Episode Start | Episode End | Active Days | Peak 17d Rain (mm) | Classification |",
            "|---|---|---:|---:|---|",
        ]
    )
    for ep in bundle.rain_episodes:
        cls_txt = "April 2026 event episode" if ep["overlaps_event"] else "Non-event episode"
        lines.append(
            f"| `{ep['start_date']}` | `{ep['end_date']}` | {ep['days']} "
            f"| {ep['peak_17d_mm']:.1f} | {cls_txt} |"
        )

    lines.extend(
        [
            "",
            "## 5. Split Protocol Verification (Ready for M1–M3 in T2.5)",
            (
                f"- **Primary split (LOYO with `<= {EVAL_EPISODE_GAP_DAYS}`-day boundary guard):** "
                f"`{len(bundle.loyo_splits)}` folds; cross-year boundary scenes excluded from "
                f"training: `{sum(len(s.excluded_boundary_ids) for s in bundle.loyo_splits)}` "
                "scene-fold exclusions."
            ),
            (
                f"- **Secondary split (Past-only April 2026 replay):** "
                f"`{bundle.april_replay_steps}` causal scene dates in April 2026, each trained "
                "strictly on `date < test_date`."
            ),
        ]
    )

    return "\n".join(lines) + "\n"
