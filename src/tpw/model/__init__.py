"""Anomaly detection models and evaluation harness."""

from tpw.model.eval import (
    AlertEpisode,
    DetectorEvaluation,
    EvaluationBundle,
    LoyoSplit,
    PastOnlyStep,
    WideBinaryMetrics,
    WideDateSummary,
    build_wide_date_summary,
    cluster_alert_episodes,
    compute_rain_b1_series,
    compute_wide_metrics,
    evaluate_baselines_from_session,
    evaluate_detector,
    format_eval_markdown,
    make_loyo_splits,
    make_past_only_splits,
)

__all__ = [
    "AlertEpisode",
    "DetectorEvaluation",
    "EvaluationBundle",
    "LoyoSplit",
    "PastOnlyStep",
    "WideBinaryMetrics",
    "WideDateSummary",
    "build_wide_date_summary",
    "cluster_alert_episodes",
    "compute_rain_b1_series",
    "compute_wide_metrics",
    "evaluate_baselines_from_session",
    "evaluate_detector",
    "format_eval_markdown",
    "make_loyo_splits",
    "make_past_only_splits",
]
