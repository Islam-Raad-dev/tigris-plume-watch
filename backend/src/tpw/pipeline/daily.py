"""Stateless, idempotent daily pipeline writing directly to Neon/SQLite (PRD F12, T4.1).

Design guarantees (ADR-019, ADR-020):
- Runs without any dependency on the public web service or local-only files (`data/tpw.db`,
  `data/sentinel2_cache/`, `data/preview_cache/`, or local model pickle files).
- Never modifies historical `f3_v1` feature rows, `label` rows, `model_run` metadata, or
  locked `M1` / `f3_v1` / threshold / Gate G1–G2 parameters.
- Downloads only the 5 `F3_REQUIRED_BANDS` (`green`, `red`, `nir`, `swir16`, `scl`) into an
  ephemeral work directory for new or incomplete scenes, computes `f3_v1`, and persists them.
- Fits locked `M1` (`m1_iforest_v1`) strictly causally (`date < target_scene_date`) on valid
  historical `f3_v1` rows from the DB and applies existing F6–F9 rules unchanged.
- Never writes a false `NORMAL` assessment when an upstream/processing error occurred.
- Records every run (start, end, status, counts, redacted error reason) in `job_run`.
"""

from __future__ import annotations

import logging
import math
import re
import shutil
import tempfile
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from urllib.parse import quote, unquote

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from tpw.api.preview import PreviewFetchError, RgbFetcher, fetch_native_10m_rgb_window
from tpw.api.services import _end_of_utc_day, compute_live_status
from tpw.config import (
    CONFLUENCE_BBOX,
    CONFLUENCE_OUT_SHAPE,
    DAILY_JOB_NAME,
    DAILY_MAX_CATCHUP_DAYS,
    DAILY_RAIN_ARCHIVE_LAG_DAYS,
    DAILY_RAIN_ARCHIVE_LOOKBACK_DAYS,
    DAILY_RAIN_RECENT_PAST_DAYS,
    DAILY_SCENE_LOOKBACK_DAYS,
    DEFAULT_HTTP_MAX_RETRIES,
    DEFAULT_HTTP_TIMEOUT_SECONDS,
)
from tpw.db.models import Assessment, Feature, JobRun, ModelRun, RainDay, Scene, utc_now
from tpw.db.precompute import precompute_all
from tpw.db.session import (
    create_db_engine,
    make_session_factory,
    redact_database_url,
    upgrade_database,
)
from tpw.ingest.rain import (
    RainRecord,
    analyze_rain_gaps,
    fetch_rain_archive,
    fetch_rain_recent,
    ingest_rain,
)
from tpw.ingest.sentinel2 import (
    SceneMetadata,
    WindowCacheResult,
    download_scene_window,
    search_sentinel2_scenes,
)
from tpw.process.features import (
    F3_REQUIRED_BANDS,
    FEATURE_VERSION_F3,
    compute_causal_rain_features,
    extract_features_for_scene,
)
from tpw.process.plume_width import build_downstream_transects
from tpw.rules.state_machine import RiskState

logger = logging.getLogger(__name__)

JOB_STATUS_RUNNING = "running"
JOB_STATUS_SUCCESS = "success"
JOB_STATUS_PARTIAL_FAILURE = "partial_failure"
JOB_STATUS_FAILED = "failed"

_DSN_CRED_RE = re.compile(r"([a-zA-Z][a-zA-Z0-9+.-]*://[^:@/\s]+:)([^@/\s]+)(@)")
_MAX_ERROR_LEN = 1024

SceneSearcher = Callable[..., list[SceneMetadata]]
WindowDownloader = Callable[..., WindowCacheResult]
RainArchiveFetcher = Callable[..., list[RainRecord]]
RainRecentFetcher = Callable[..., list[RainRecord]]


@dataclass(frozen=True, slots=True)
class DailyJobResult:
    """Outcome summary of one daily pipeline execution."""

    run_id: str
    job_name: str
    trigger: str
    as_of_date: date
    started_at: datetime
    finished_at: datetime
    status: str
    assessment_state: str | None
    counts: dict[str, int]
    error_reason: str | None

    @property
    def ok(self) -> bool:
        return self.status == JOB_STATUS_SUCCESS


def sanitize_error_text(
    text: str,
    *,
    database_url: str | None = None,
    max_len: int = _MAX_ERROR_LEN,
) -> str:
    """Redact any credentials or database passwords from error text before logging/persisting."""
    cleaned = str(text)
    if database_url:
        redacted = redact_database_url(database_url)
        cleaned = cleaned.replace(database_url, redacted)
        try:
            parsed = make_url(database_url)
            if parsed.password:
                for variant in {
                    parsed.password,
                    quote(parsed.password, safe=""),
                    unquote(parsed.password),
                }:
                    if variant:
                        cleaned = cleaned.replace(variant, "***")
        except Exception:
            pass
    cleaned = _DSN_CRED_RE.sub(r"\1***\3", cleaned)
    cleaned = " ".join(cleaned.split())
    if len(cleaned) > max_len:
        return cleaned[: max_len - 3] + "..."
    return cleaned


def _initial_counts() -> dict[str, int]:
    return {
        "scenes_found": 0,
        "scenes_new": 0,
        "scenes_retried": 0,
        "scenes_skipped_existing": 0,
        "scenes_valid": 0,
        "scenes_invalid_screened": 0,
        "scenes_failed": 0,
        "features_written": 0,
        "rain_archive_fetched": 0,
        "rain_recent_fetched": 0,
        "rain_inserted": 0,
        "rain_updated": 0,
        "rain_skipped": 0,
        "rain_gap_days_30d": 0,
        "assessment_written": 0,
        "artifacts_written": 0,
        "artifacts_skipped": 0,
        "previews_written": 0,
        "previews_skipped": 0,
        "previews_pruned": 0,
        "previews_unavailable": 0,
    }


def _compute_rain_windows(
    session: Session,
    *,
    as_of_date: date,
    archive_lookback_days: int,
    archive_lag_days: int,
    recent_past_days: int,
    max_catchup_days: int,
) -> tuple[date, date, int]:
    """Compute strictly causal `(archive_start, archive_end, forecast_past_days)`."""
    latest_rain: date | None = session.scalar(
        select(func.max(RainDay.date)).where(RainDay.date <= as_of_date)
    )
    archive_end = as_of_date - timedelta(days=max(0, archive_lag_days))
    base_start = as_of_date - timedelta(days=max(archive_lookback_days, archive_lag_days + 1))

    if latest_rain is not None:
        catchup_floor = as_of_date - timedelta(days=max_catchup_days)
        catchup_start = max(catchup_floor, latest_rain - timedelta(days=7))
        archive_start = min(base_start, catchup_start)
        gap_days = max(0, (as_of_date - latest_rain).days)
        past_days = min(92, max(recent_past_days, gap_days + 2))
    else:
        archive_start = base_start
        past_days = min(92, max(recent_past_days, 30))

    if archive_start > archive_end:
        archive_start = archive_end

    return archive_start, archive_end, past_days


def _compute_scene_window(
    session: Session,
    *,
    as_of_date: date,
    lookback_days: int,
    max_catchup_days: int,
) -> tuple[date, date]:
    """Compute strictly causal `(scene_start, scene_end)` covering recent revisit & catch-up."""
    cutoff_dt = _end_of_utc_day(as_of_date)
    latest_acq: datetime | None = session.scalar(
        select(func.max(Scene.acquired_at)).where(Scene.acquired_at <= cutoff_dt)
    )
    base_start = as_of_date - timedelta(days=lookback_days)
    if latest_acq is not None:
        catchup_floor = as_of_date - timedelta(days=max_catchup_days)
        catchup_start = max(catchup_floor, latest_acq.date() - timedelta(days=2))
        scene_start = min(base_start, catchup_start)
    else:
        scene_start = base_start
    return scene_start, as_of_date


def _scene_has_complete_f3(
    existing_scene: Scene | None,
    existing_f3: Feature | None,
) -> bool:
    """Return True iff scene already exists without ingest_error and has a non-ERR `f3_v1` row."""
    if existing_scene is None or existing_f3 is None:
        return False
    if existing_scene.reject_reason and existing_scene.reject_reason.startswith("ingest_error:"):
        return False
    vals = existing_f3.values if isinstance(existing_f3.values, dict) else {}
    return vals.get("reject_reason") != "ERR"


def _upsert_assessment_if_changed(
    session: Session,
    *,
    as_of_date: date,
    state: str,
    scene_id: str | None,
    model_run_id: str | None,
    reasons: list[str],
    now_fn: Callable[[], datetime],
) -> int:
    """Idempotently upsert `Assessment` for `as_of_date`, skipping writes when unchanged."""
    resolved_model_run_id = (
        model_run_id
        if (model_run_id is not None and session.get(ModelRun, model_run_id) is not None)
        else None
    )
    existing = session.get(Assessment, as_of_date)
    if existing is not None:
        if (
            existing.state == state
            and existing.scene_id == scene_id
            and existing.model_run_id == resolved_model_run_id
            and list(existing.reasons) == reasons
        ):
            return 0
        existing.state = state
        existing.scene_id = scene_id
        existing.model_run_id = resolved_model_run_id
        existing.reasons = reasons
        existing.created_at = now_fn()
        session.commit()
        return 1

    session.add(
        Assessment(
            date=as_of_date,
            state=state,
            scene_id=scene_id,
            model_run_id=resolved_model_run_id,
            reasons=reasons,
            created_at=now_fn(),
        )
    )
    session.commit()
    return 1


def format_step_summary_markdown(result: DailyJobResult) -> str:
    """Render a concise secret-free Markdown run summary for GitHub Actions job summaries."""
    c = result.counts
    lines = [
        "## Tigris Plume Watch — Daily Pipeline Run",
        "",
        f"- **Run ID:** `{result.run_id}`",
        f"- **Trigger:** `{result.trigger}`",
        f"- **As-of date (UTC):** `{result.as_of_date.isoformat()}`",
        f"- **Status:** `{result.status}`",
        f"- **Assessment state:** `{result.assessment_state or 'NOT_WRITTEN'}`",
        f"- **Started (UTC):** `{result.started_at.astimezone(UTC).isoformat()}`",
        f"- **Finished (UTC):** `{result.finished_at.astimezone(UTC).isoformat()}`",
        "",
        "### Counts",
        "| Metric | Value |",
        "|---|---:|",
        f"| Sentinel-2 scenes found | {c['scenes_found']} |",
        f"| Scenes new / retried / skipped | "
        f"{c['scenes_new']} / {c['scenes_retried']} / {c['scenes_skipped_existing']} |",
        f"| Scenes valid / invalid screened / failed | "
        f"{c['scenes_valid']} / {c['scenes_invalid_screened']} / {c['scenes_failed']} |",
        f"| F3 features written | {c['features_written']} |",
        f"| Rain fetched (archive / recent) | "
        f"{c['rain_archive_fetched']} / {c['rain_recent_fetched']} |",
        f"| Rain inserted / updated / skipped | "
        f"{c['rain_inserted']} / {c['rain_updated']} / {c['rain_skipped']} |",
        f"| Rain gap days (trailing 30d) | {c['rain_gap_days_30d']} |",
        f"| Assessment written | {c['assessment_written']} |",
        f"| Precomputed artifacts written / skipped | "
        f"{c['artifacts_written']} / {c['artifacts_skipped']} |",
        f"| Precomputed previews written / skipped / pruned / unavailable | "
        f"{c['previews_written']} / {c['previews_skipped']} / "
        f"{c['previews_pruned']} / {c['previews_unavailable']} |",
    ]
    if result.error_reason:
        lines.extend(["", "### Error reason", f"`{result.error_reason}`"])
    return "\n".join(lines) + "\n"


def run_daily_pipeline(
    database_url: str,
    *,
    work_dir: Path | None = None,
    as_of_date: date | None = None,
    trigger: str = "cli",
    run_id: str | None = None,
    job_name: str = DAILY_JOB_NAME,
    scene_lookback_days: int = DAILY_SCENE_LOOKBACK_DAYS,
    max_catchup_days: int = DAILY_MAX_CATCHUP_DAYS,
    rain_archive_lookback_days: int = DAILY_RAIN_ARCHIVE_LOOKBACK_DAYS,
    rain_archive_lag_days: int = DAILY_RAIN_ARCHIVE_LAG_DAYS,
    rain_recent_past_days: int = DAILY_RAIN_RECENT_PAST_DAYS,
    timeout_seconds: float = DEFAULT_HTTP_TIMEOUT_SECONDS,
    max_retries: int = DEFAULT_HTTP_MAX_RETRIES,
    run_migrations: bool = True,
    include_previews: bool = True,
    prune_non_curated_previews: bool = True,
    scene_searcher: SceneSearcher = search_sentinel2_scenes,
    window_downloader: WindowDownloader = download_scene_window,
    rain_archive_fetcher: RainArchiveFetcher = fetch_rain_archive,
    rain_recent_fetcher: RainRecentFetcher = fetch_rain_recent,
    rgb_fetcher: RgbFetcher = fetch_native_10m_rgb_window,
    now_fn: Callable[[], datetime] = utc_now,
) -> DailyJobResult:
    """Execute one idempotent, stateless daily ingestion, scoring, precompute, and audit run."""
    if not database_url or not database_url.strip():
        raise ValueError("database_url must be a non-empty database connection string.")

    started_at = now_fn()
    effective_date = as_of_date or started_at.astimezone(UTC).date()
    effective_run_id = run_id or f"{effective_date.isoformat()}-{uuid.uuid4().hex[:12]}"
    counts = _initial_counts()
    errors: list[str] = []

    if run_migrations:
        upgrade_database(database_url, revision="head")

    managed_work_dir = work_dir is None
    effective_work_dir = (
        Path(tempfile.mkdtemp(prefix="tpw_daily_")) if work_dir is None else Path(work_dir)
    )
    scene_cache_dir = effective_work_dir / "sentinel2_cache"
    preview_cache_dir = effective_work_dir / "preview_cache"

    engine = create_db_engine(database_url, use_null_pool=True)
    session_factory = make_session_factory(engine)
    redacted_url = redact_database_url(database_url)
    logger.info(
        "Starting daily pipeline run_id=%s trigger=%s as_of_date=%s db=%s",
        effective_run_id,
        trigger,
        effective_date.isoformat(),
        redacted_url,
    )

    rain_archive_ok = False
    rain_recent_ok = False
    stac_ok = False
    assessment_state: str | None = None
    fatal_error = False

    try:
        with session_factory() as session:
            session.add(
                JobRun(
                    id=effective_run_id,
                    job_name=job_name,
                    trigger=trigger,
                    as_of_date=effective_date,
                    started_at=started_at,
                    finished_at=None,
                    status=JOB_STATUS_RUNNING,
                    assessment_state=None,
                    counts=dict(counts),
                    error_reason=None,
                )
            )
            session.commit()

        try:
            # ------------------------------------------------------------------
            # Step 1: Recent + ERA5 archive Hamrin rainfall (run before F3 so new
            # scenes immediately get strictly causal rain features <= scene_date)
            # ------------------------------------------------------------------
            with session_factory() as session:
                arch_start, arch_end, past_days = _compute_rain_windows(
                    session,
                    as_of_date=effective_date,
                    archive_lookback_days=rain_archive_lookback_days,
                    archive_lag_days=rain_archive_lag_days,
                    recent_past_days=rain_recent_past_days,
                    max_catchup_days=max_catchup_days,
                )

            archive_records: list[RainRecord] = []
            try:
                raw_archive = rain_archive_fetcher(
                    start_date=arch_start,
                    end_date=arch_end,
                    timeout_seconds=timeout_seconds,
                    max_retries=max_retries,
                )
                archive_records = [r for r in raw_archive if r.date <= effective_date]
                counts["rain_archive_fetched"] = len(archive_records)
                if not any(r.mm is not None and math.isfinite(r.mm) for r in archive_records):
                    errors.append(
                        f"rain_archive_empty: 0 valid values for {arch_start}..{arch_end}"
                    )
                else:
                    rain_archive_ok = True
            except Exception as exc:
                msg = sanitize_error_text(
                    f"rain_archive_error: {type(exc).__name__}: {exc}",
                    database_url=database_url,
                    max_len=320,
                )
                logger.error("Rain archive fetch failed: %s", msg)
                errors.append(msg)

            recent_records: list[RainRecord] = []
            try:
                raw_recent = rain_recent_fetcher(
                    past_days=past_days,
                    as_of_date=effective_date,
                    timeout_seconds=timeout_seconds,
                    max_retries=max_retries,
                )
                recent_records = [r for r in raw_recent if r.date <= effective_date]
                counts["rain_recent_fetched"] = len(recent_records)
                if not any(r.mm is not None and math.isfinite(r.mm) for r in recent_records):
                    errors.append(
                        f"rain_recent_empty: 0 valid values for past_days={past_days} "
                        f"as_of={effective_date}"
                    )
                else:
                    rain_recent_ok = True
            except Exception as exc:
                msg = sanitize_error_text(
                    f"rain_recent_error: {type(exc).__name__}: {exc}",
                    database_url=database_url,
                    max_len=320,
                )
                logger.error("Rain recent fetch failed: %s", msg)
                errors.append(msg)

            gap_start = effective_date - timedelta(days=29)
            with session_factory() as session:
                if archive_records or recent_records:
                    rain_summary = ingest_rain(
                        session,
                        start_date=gap_start,
                        end_date=effective_date,
                        archive_records=archive_records,
                        recent_records=recent_records,
                    )
                    counts["rain_inserted"] = rain_summary.inserted
                    counts["rain_updated"] = rain_summary.updated
                    counts["rain_skipped"] = rain_summary.skipped
                    counts["rain_gap_days_30d"] = rain_summary.gaps.total_gap_days
                else:
                    gaps = analyze_rain_gaps(session, gap_start, effective_date)
                    counts["rain_gap_days_30d"] = gaps.total_gap_days

            # ------------------------------------------------------------------
            # Step 2: New Sentinel-2 scenes & incremental f3_v1 extraction
            # (strictly skips already-processed historical scenes; never touches
            # historical f3_v1 rows or requires local data/sentinel2_cache/)
            # ------------------------------------------------------------------
            with session_factory() as session:
                scene_start, scene_end = _compute_scene_window(
                    session,
                    as_of_date=effective_date,
                    lookback_days=scene_lookback_days,
                    max_catchup_days=max_catchup_days,
                )
                window_start_dt = datetime(
                    scene_start.year, scene_start.month, scene_start.day, 0, 0, 0, tzinfo=UTC
                )
                window_end_dt = _end_of_utc_day(scene_end)
                existing_in_window = int(
                    session.scalar(
                        select(func.count(Scene.id)).where(
                            Scene.acquired_at >= window_start_dt,
                            Scene.acquired_at <= window_end_dt,
                        )
                    )
                    or 0
                )

            scenes: list[SceneMetadata] = []
            try:
                raw_scenes = scene_searcher(
                    start_date=scene_start.isoformat(),
                    end_date=scene_end.isoformat(),
                    timeout_seconds=timeout_seconds,
                    max_retries=max_retries,
                )
                scenes = [
                    m
                    for m in raw_scenes
                    if (
                        m.acquired_at.replace(tzinfo=UTC)
                        if m.acquired_at.tzinfo is None
                        else m.acquired_at.astimezone(UTC)
                    ).date()
                    <= effective_date
                ]
                scenes.sort(key=lambda m: (m.acquired_at, m.id))
                counts["scenes_found"] = len(scenes)
                if not scenes and existing_in_window > 0:
                    errors.append(
                        f"sentinel2_empty_anomaly: STAC returned 0 scenes for "
                        f"{scene_start}..{scene_end} despite {existing_in_window} existing scene(s)"
                    )
                else:
                    stac_ok = True
            except Exception as exc:
                msg = sanitize_error_text(
                    f"sentinel2_search_error: {type(exc).__name__}: {exc}",
                    database_url=database_url,
                    max_len=320,
                )
                logger.error("Sentinel-2 STAC search failed: %s", msg)
                errors.append(msg)

            if scenes:
                with session_factory() as session:
                    rain_rows = session.scalars(
                        select(RainDay)
                        .where(RainDay.date <= effective_date)
                        .order_by(RainDay.date.asc())
                    ).all()
                    rain_df = pd.DataFrame([{"date": r.date, "mm": r.mm} for r in rain_rows])
                    rain_by_date = compute_causal_rain_features(rain_df)
                    transects = build_downstream_transects()

                    for meta in scenes:
                        existing_scene = session.get(Scene, meta.id)
                        existing_f3 = session.get(Feature, (meta.id, FEATURE_VERSION_F3))
                        if _scene_has_complete_f3(existing_scene, existing_f3):
                            counts["scenes_skipped_existing"] += 1
                            continue

                        is_new = existing_scene is None
                        if existing_scene is None:
                            scene_row = Scene(
                                id=meta.id,
                                acquired_at=meta.acquired_at,
                                platform=meta.platform,
                                cloud=meta.cloud,
                                orbit=meta.orbit,
                                assets_json=dict(meta.assets),
                                valid=None,
                                reject_reason=None,
                                cache_path=None,
                                ingested_at=now_fn(),
                            )
                            session.add(scene_row)
                        else:
                            scene_row = existing_scene
                            scene_row.acquired_at = meta.acquired_at
                            scene_row.platform = meta.platform
                            scene_row.cloud = meta.cloud
                            scene_row.orbit = meta.orbit
                            scene_row.assets_json = dict(meta.assets)

                        try:
                            dl_result = window_downloader(
                                scene_id=meta.id,
                                assets=meta.assets,
                                cache_dir=scene_cache_dir,
                                bands=F3_REQUIRED_BANDS,
                                bbox=CONFLUENCE_BBOX,
                                out_shape=CONFLUENCE_OUT_SHAPE,
                                timeout_seconds=timeout_seconds,
                                max_retries=max_retries,
                            )
                            scene_row.cache_path = str(dl_result.scene_dir)
                            vec, _, _ = extract_features_for_scene(
                                scene_row,
                                rain_by_date=rain_by_date,
                                transects=transects,
                            )
                            # Ephemeral runner paths must not be persisted into Neon.
                            scene_row.cache_path = None
                            if vec.reject_reason == "ERR":
                                raise RuntimeError(
                                    f"F3 extraction returned ERR for downloaded scene {meta.id}"
                                )
                        except Exception as exc:
                            reason = sanitize_error_text(
                                f"ingest_error: {type(exc).__name__}: {exc}",
                                database_url=database_url,
                                max_len=240,
                            )
                            logger.error("Failed scene ingest/F3 for %s: %s", meta.id, reason)
                            scene_row.valid = False
                            scene_row.reject_reason = reason
                            scene_row.cache_path = None
                            session.commit()
                            counts["scenes_failed"] += 1
                            errors.append(f"scene_failed({meta.id}): {reason}")
                            continue

                        scene_row.valid = vec.valid
                        scene_row.reject_reason = vec.reject_reason
                        session.flush()
                        if existing_f3 is None:
                            session.add(
                                Feature(
                                    scene_id=scene_row.id,
                                    version=FEATURE_VERSION_F3,
                                    values=vec.to_feature_dict(),
                                    computed_at=now_fn(),
                                )
                            )
                        else:
                            existing_f3.values = vec.to_feature_dict()
                            existing_f3.computed_at = now_fn()
                        session.commit()

                        if is_new:
                            counts["scenes_new"] += 1
                        else:
                            counts["scenes_retried"] += 1
                        counts["features_written"] += 1
                        if vec.valid:
                            counts["scenes_valid"] += 1
                        else:
                            counts["scenes_invalid_screened"] += 1

            # ------------------------------------------------------------------
            # Step 3: Causal M1 + F6-F9 state assessment & API precomputation
            # Anti-false-NORMAL guardrail: if any upstream/scene error occurred,
            # NEVER emit or precompute a fresh `NORMAL` assessment for as_of_date.
            # Non-NORMAL states (CHECK_NOW / WATCH / STALE) ARE persisted so real
            # alerts, rain watches, and stale imagery stay immediately visible.
            # ------------------------------------------------------------------
            has_upstream_errors = bool(errors)
            with session_factory() as session:
                status_resp = compute_live_status(
                    session,
                    as_of_date=effective_date,
                )
                computed_state = status_resp.state
                should_persist_state = (not has_upstream_errors) or (
                    computed_state != RiskState.NORMAL.value
                )

                if should_persist_state:
                    reasons = list(status_resp.reasons)
                    if has_upstream_errors and "PARTIAL_RUN_SOURCE_ERROR" not in reasons:
                        reasons.append("PARTIAL_RUN_SOURCE_ERROR")
                    written_assess = _upsert_assessment_if_changed(
                        session,
                        as_of_date=effective_date,
                        state=computed_state,
                        scene_id=status_resp.latest_valid_scene_id,
                        model_run_id=status_resp.model_run_id,
                        reasons=reasons,
                        now_fn=now_fn,
                    )
                    counts["assessment_written"] = written_assess
                    assessment_state = computed_state
                else:
                    logger.warning(
                        "Suppressing NORMAL assessment/snapshot for %s due to upstream error(s).",
                        effective_date.isoformat(),
                    )
                    assessment_state = None

            if should_persist_state:
                try:
                    pre_summary = precompute_all(
                        database_url,
                        preview_cache_dir=preview_cache_dir,
                        as_of_date=effective_date,
                        include_previews=include_previews,
                        force_previews=False,
                        prune_non_curated_previews=prune_non_curated_previews,
                        run_migrations=False,
                        rgb_fetcher=rgb_fetcher,
                    )
                    counts["artifacts_written"] = len(pre_summary.artifacts_written)
                    counts["artifacts_skipped"] = len(pre_summary.artifacts_skipped)
                    counts["previews_written"] = pre_summary.previews_written
                    counts["previews_skipped"] = pre_summary.previews_skipped
                    counts["previews_pruned"] = pre_summary.previews_pruned
                    counts["previews_unavailable"] = pre_summary.previews_unavailable
                except PreviewFetchError as exc:
                    msg = sanitize_error_text(
                        f"preview_precompute_error: {type(exc).__name__}: {exc}",
                        database_url=database_url,
                        max_len=320,
                    )
                    logger.error("Curated preview precompute failed: %s", msg)
                    errors.append(msg)

        except Exception as exc:
            fatal_error = True
            msg = sanitize_error_text(
                f"fatal_pipeline_error: {type(exc).__name__}: {exc}",
                database_url=database_url,
                max_len=480,
            )
            logger.exception("Unhandled fatal error in daily pipeline: %s", msg)
            errors.append(msg)

        finished_at = now_fn()
        if not errors:
            final_status = JOB_STATUS_SUCCESS
            error_reason: str | None = None
        else:
            any_source_ok = rain_archive_ok or rain_recent_ok or stac_ok
            final_status = (
                JOB_STATUS_FAILED
                if (fatal_error or not any_source_ok)
                else JOB_STATUS_PARTIAL_FAILURE
            )
            error_reason = sanitize_error_text(
                "; ".join(errors),
                database_url=database_url,
                max_len=_MAX_ERROR_LEN,
            )

        with session_factory() as session:
            job_row = session.get(JobRun, effective_run_id)
            if job_row is not None:
                job_row.finished_at = finished_at
                job_row.status = final_status
                job_row.assessment_state = assessment_state
                job_row.counts = dict(counts)
                job_row.error_reason = error_reason
                session.commit()

        result = DailyJobResult(
            run_id=effective_run_id,
            job_name=job_name,
            trigger=trigger,
            as_of_date=effective_date,
            started_at=started_at,
            finished_at=finished_at,
            status=final_status,
            assessment_state=assessment_state,
            counts=dict(counts),
            error_reason=error_reason,
        )
        logger.info(
            "Daily pipeline finished run_id=%s status=%s state=%s counts=%s error=%s",
            result.run_id,
            result.status,
            result.assessment_state,
            result.counts,
            result.error_reason,
        )
        return result
    finally:
        engine.dispose()
        if managed_work_dir:
            shutil.rmtree(effective_work_dir, ignore_errors=True)
