"""Precompute status, April 2026 replay, health summary, and curated previews in DB (ADR-018).

Stores precomputed JSON artifacts (`precomputed_artifact`) and curated native 10 m preview PNGs
(`precomputed_preview`: April 2026 scenes + pre-April carry scene + latest scene) inside the
database so Render Free's 0.1 CPU / ephemeral disk serves core routes with zero ML fits, zero
live S3 COG warps, and zero data files committed to Git.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from tpw.api.preview import (
    PreviewCacheService,
    PreviewUnavailableError,
    RgbFetcher,
    fetch_native_10m_rgb_window,
)
from tpw.api.services import (
    ARTIFACT_KEY_APRIL_REPLAY,
    ARTIFACT_KEY_HEALTH,
    ARTIFACT_KEY_STATUS,
    _active_model_run_id,
    _end_of_utc_day,
    _serialize_optical_obs,
    compute_april_2026_replay_live,
    compute_april_replay_sql_fingerprint,
    compute_authoritative_valid_counts,
    compute_health_sql_fingerprint,
    compute_status_sql_fingerprints,
    compute_status_with_observations,
)
from tpw.config import (
    EVAL_EVENT_END_DATE,
    EVAL_EVENT_START_DATE,
    PREVIEW_RESOLUTION_M,
)
from tpw.db.models import PrecomputedArtifact, PrecomputedPreview, Scene, utc_now
from tpw.db.session import create_db_engine, make_session_factory, upgrade_database

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class PrecomputeSummary:
    """Counts and byte totals written by a precompute pass."""

    as_of_date: date
    artifacts_written: tuple[str, ...]
    target_preview_scene_ids: tuple[str, ...]
    previews_written: int
    previews_skipped: int
    previews_unavailable: int
    total_preview_bytes: int


def _upsert_artifact(
    session: Session,
    *,
    key: str,
    fingerprint: str,
    model_run_id: str,
    payload: dict[str, object],
) -> None:
    existing = session.get(PrecomputedArtifact, key)
    now = utc_now()
    if existing is None:
        session.add(
            PrecomputedArtifact(
                key=key,
                fingerprint=fingerprint,
                model_run_id=model_run_id,
                payload=payload,
                computed_at=now,
            )
        )
    else:
        existing.fingerprint = fingerprint
        existing.model_run_id = model_run_id
        existing.payload = payload
        existing.computed_at = now


def select_curated_preview_scene_ids(
    session: Session,
    *,
    april_replay_scene_ids: set[str],
    latest_valid_scene_id: str | None,
    latest_attempted_scene_id: str | None,
) -> list[str]:
    """Select the exact curated scene IDs to persist in `precomputed_preview` (chronological)."""
    start_dt = datetime(
        EVAL_EVENT_START_DATE.year,
        EVAL_EVENT_START_DATE.month,
        EVAL_EVENT_START_DATE.day,
        0,
        0,
        0,
        tzinfo=UTC,
    )
    end_dt = _end_of_utc_day(EVAL_EVENT_END_DATE)
    april_ids = set(
        session.scalars(
            select(Scene.id).where(Scene.acquired_at >= start_dt, Scene.acquired_at <= end_dt)
        ).all()
    )

    wanted: set[str] = set(april_ids) | set(april_replay_scene_ids)
    if latest_valid_scene_id:
        wanted.add(latest_valid_scene_id)
    if latest_attempted_scene_id:
        wanted.add(latest_attempted_scene_id)

    if not wanted:
        return []

    ordered = list(
        session.scalars(
            select(Scene.id)
            .where(Scene.id.in_(wanted))
            .order_by(Scene.acquired_at.asc(), Scene.id.asc())
        ).all()
    )
    return [str(sid) for sid in ordered]


def precompute_all(
    database_url: str,
    *,
    preview_cache_dir: Path,
    as_of_date: date | None = None,
    include_previews: bool = True,
    force_previews: bool = False,
    run_migrations: bool = False,
    rgb_fetcher: RgbFetcher = fetch_native_10m_rgb_window,
) -> PrecomputeSummary:
    """Compute and upsert health, status, April 2026 replay, and curated native 10 m previews.

    Resumable & idempotent:
    - Re-running updates JSON artifacts and skips already-stored `precomputed_preview` rows unless
      `force_previews=True`.
    - Strictly isolated from `data/sentinel2_cache/` and `f3_v1` features.
    """
    if run_migrations:
        upgrade_database(database_url, revision="head")

    effective_date = as_of_date or utc_now().date()
    engine = create_db_engine(database_url, use_null_pool=True)
    session_factory = make_session_factory(engine)
    preview_service = PreviewCacheService(
        preview_cache_dir,
        rgb_fetcher=rgb_fetcher,
    )

    try:
        with session_factory() as session:
            model_run_id = _active_model_run_id(session)

            # 1. Health summary
            health_fp, _, _ = compute_health_sql_fingerprint(session)
            valid_count, latest_valid_acq = compute_authoritative_valid_counts(session)
            _upsert_artifact(
                session,
                key=ARTIFACT_KEY_HEALTH,
                fingerprint=health_fp,
                model_run_id=model_run_id,
                payload={
                    "valid_scene_count": valid_count,
                    "latest_valid_scene_acquired_at": (
                        None if latest_valid_acq is None else latest_valid_acq.isoformat()
                    ),
                },
            )

            # 2. Operational status snapshot + causal M1 observation for day-advanced zero-ML hits
            scene_f3_fp, full_status_fp, status_model_run_id, _ = compute_status_sql_fingerprints(
                session,
                as_of_date=effective_date,
            )
            status_resp, latest_valid_obs, latest_attempted_obs = compute_status_with_observations(
                session,
                as_of_date=effective_date,
            )
            _upsert_artifact(
                session,
                key=ARTIFACT_KEY_STATUS,
                fingerprint=full_status_fp,
                model_run_id=status_model_run_id,
                payload={
                    "as_of_date": effective_date.isoformat(),
                    "scene_f3_fingerprint": scene_f3_fp,
                    "latest_valid_obs": _serialize_optical_obs(latest_valid_obs),
                    "latest_attempted_obs": _serialize_optical_obs(latest_attempted_obs),
                    "status": status_resp.model_dump(mode="json"),
                },
            )

            # 3. Strictly causal April 2026 replay
            replay_fp, replay_model_run_id = compute_april_replay_sql_fingerprint(session)
            replay_resp = compute_april_2026_replay_live(session)
            _upsert_artifact(
                session,
                key=ARTIFACT_KEY_APRIL_REPLAY,
                fingerprint=replay_fp,
                model_run_id=replay_model_run_id,
                payload=replay_resp.model_dump(mode="json"),
            )
            session.commit()

            # Collect all scene IDs referenced across April 2026 replay + latest status
            replay_scene_ids: set[str] = set()
            for day_item in replay_resp.days:
                if day_item.latest_valid_scene_id:
                    replay_scene_ids.add(day_item.latest_valid_scene_id)
                if day_item.same_day_scene is not None:
                    replay_scene_ids.add(day_item.same_day_scene.scene_id)

            target_scene_ids = select_curated_preview_scene_ids(
                session,
                april_replay_scene_ids=replay_scene_ids,
                latest_valid_scene_id=(
                    None if latest_valid_obs is None else latest_valid_obs.scene_id
                ),
                latest_attempted_scene_id=(
                    None if latest_attempted_obs is None else latest_attempted_obs.scene_id
                ),
            )

            written = 0
            skipped = 0
            unavailable = 0
            if include_previews:
                for sid in target_scene_ids:
                    existing_prev = session.get(PrecomputedPreview, sid)
                    if existing_prev is not None and not force_previews:
                        skipped += 1
                        continue

                    scene = session.get(Scene, sid)
                    if scene is None:
                        unavailable += 1
                        continue

                    try:
                        rendered = preview_service.get_or_render_preview(
                            scene_id=scene.id,
                            assets=scene.assets_json,
                        )
                    except PreviewUnavailableError:
                        logger.warning("Skipping unavailable preview for %s", sid)
                        unavailable += 1
                        continue

                    now = utc_now()
                    if existing_prev is None:
                        session.add(
                            PrecomputedPreview(
                                scene_id=scene.id,
                                png_bytes=rendered.png_bytes,
                                width_px=rendered.width_px,
                                height_px=rendered.height_px,
                                resolution_m=PREVIEW_RESOLUTION_M,
                                bounds_wgs84=list(rendered.bounds_wgs84),
                                size_bytes=len(rendered.png_bytes),
                                rendered_at=now,
                            )
                        )
                    else:
                        existing_prev.png_bytes = rendered.png_bytes
                        existing_prev.width_px = rendered.width_px
                        existing_prev.height_px = rendered.height_px
                        existing_prev.resolution_m = PREVIEW_RESOLUTION_M
                        existing_prev.bounds_wgs84 = list(rendered.bounds_wgs84)
                        existing_prev.size_bytes = len(rendered.png_bytes)
                        existing_prev.rendered_at = now

                    # Commit per preview so long network runs are cleanly resumable.
                    session.commit()
                    written += 1
                    logger.info(
                        "Stored precomputed preview %s (%d bytes, cache=%s)",
                        sid,
                        len(rendered.png_bytes),
                        rendered.cache_status,
                    )

            total_preview_bytes = sum(
                int(sz)
                for sz in session.scalars(select(PrecomputedPreview.size_bytes)).all()
            )

        return PrecomputeSummary(
            as_of_date=effective_date,
            artifacts_written=(
                ARTIFACT_KEY_HEALTH,
                ARTIFACT_KEY_STATUS,
                ARTIFACT_KEY_APRIL_REPLAY,
            ),
            target_preview_scene_ids=tuple(target_scene_ids),
            previews_written=written,
            previews_skipped=skipped,
            previews_unavailable=unavailable,
            total_preview_bytes=total_preview_bytes,
        )
    finally:
        engine.dispose()
