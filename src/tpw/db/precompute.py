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

from sqlalchemy import delete, select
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
    artifacts_skipped: tuple[str, ...] = ()
    previews_pruned: int = 0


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


def _extract_replay_scene_ids_from_payload(payload: dict[str, object]) -> set[str]:
    scene_ids: set[str] = set()
    days = payload.get("days")
    if not isinstance(days, list):
        return scene_ids
    for day_item in days:
        if not isinstance(day_item, dict):
            continue
        lv_id = day_item.get("latest_valid_scene_id")
        if isinstance(lv_id, str) and lv_id:
            scene_ids.add(lv_id)
        same_day = day_item.get("same_day_scene")
        if isinstance(same_day, dict):
            sd_id = same_day.get("scene_id")
            if isinstance(sd_id, str) and sd_id:
                scene_ids.add(sd_id)
    return scene_ids


def precompute_all(
    database_url: str,
    *,
    preview_cache_dir: Path,
    as_of_date: date | None = None,
    include_previews: bool = True,
    force_previews: bool = False,
    prune_non_curated_previews: bool = False,
    run_migrations: bool = False,
    rgb_fetcher: RgbFetcher = fetch_native_10m_rgb_window,
) -> PrecomputeSummary:
    """Compute and upsert health, status, April 2026 replay, and curated native 10 m previews.

    Resumable & idempotent:
    - Skips rewriting unchanged JSON artifacts whose SQL fingerprint and model run already match.
    - Skips already-stored `precomputed_preview` rows unless `force_previews=True`.
    - Optionally prunes superseded non-curated previews (`prune_non_curated_previews=True`) after
      curated previews complete so Neon storage stays bounded (~10-12 PNGs).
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
            artifacts_written: list[str] = []
            artifacts_skipped: list[str] = []

            # 1. Health summary
            health_fp, _, _ = compute_health_sql_fingerprint(session)
            existing_health = session.get(PrecomputedArtifact, ARTIFACT_KEY_HEALTH)
            if (
                existing_health is not None
                and existing_health.fingerprint == health_fp
                and existing_health.model_run_id == model_run_id
                and isinstance(existing_health.payload, dict)
                and "valid_scene_count" in existing_health.payload
            ):
                artifacts_skipped.append(ARTIFACT_KEY_HEALTH)
            else:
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
                artifacts_written.append(ARTIFACT_KEY_HEALTH)

            # 2. Operational status snapshot + causal M1 observation for day-advanced zero-ML hits
            scene_f3_fp, full_status_fp, status_model_run_id, _ = compute_status_sql_fingerprints(
                session,
                as_of_date=effective_date,
            )
            existing_status = session.get(PrecomputedArtifact, ARTIFACT_KEY_STATUS)
            latest_valid_scene_id: str | None
            latest_attempted_scene_id: str | None
            if (
                existing_status is not None
                and existing_status.fingerprint == full_status_fp
                and existing_status.model_run_id == status_model_run_id
                and isinstance(existing_status.payload, dict)
                and existing_status.payload.get("as_of_date") == effective_date.isoformat()
                and "status" in existing_status.payload
                and "latest_valid_obs" in existing_status.payload
                and "latest_attempted_obs" in existing_status.payload
            ):
                artifacts_skipped.append(ARTIFACT_KEY_STATUS)
                raw_lv_obs = existing_status.payload.get("latest_valid_obs")
                raw_la_obs = existing_status.payload.get("latest_attempted_obs")
                latest_valid_scene_id = (
                    str(raw_lv_obs["scene_id"])
                    if isinstance(raw_lv_obs, dict) and raw_lv_obs.get("scene_id")
                    else None
                )
                latest_attempted_scene_id = (
                    str(raw_la_obs["scene_id"])
                    if isinstance(raw_la_obs, dict) and raw_la_obs.get("scene_id")
                    else None
                )
            else:
                status_resp, latest_valid_obs, latest_attempted_obs = (
                    compute_status_with_observations(
                        session,
                        as_of_date=effective_date,
                    )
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
                artifacts_written.append(ARTIFACT_KEY_STATUS)
                latest_valid_scene_id = (
                    None if latest_valid_obs is None else latest_valid_obs.scene_id
                )
                latest_attempted_scene_id = (
                    None if latest_attempted_obs is None else latest_attempted_obs.scene_id
                )

            # 3. Strictly causal April 2026 replay (reuse unchanged snapshot to skip 10 ML fits)
            replay_fp, replay_model_run_id = compute_april_replay_sql_fingerprint(session)
            existing_replay = session.get(PrecomputedArtifact, ARTIFACT_KEY_APRIL_REPLAY)
            replay_scene_ids: set[str]
            if (
                existing_replay is not None
                and existing_replay.fingerprint == replay_fp
                and existing_replay.model_run_id == replay_model_run_id
                and isinstance(existing_replay.payload, dict)
                and isinstance(existing_replay.payload.get("days"), list)
            ):
                artifacts_skipped.append(ARTIFACT_KEY_APRIL_REPLAY)
                replay_scene_ids = _extract_replay_scene_ids_from_payload(existing_replay.payload)
            else:
                replay_resp = compute_april_2026_replay_live(session)
                replay_payload = replay_resp.model_dump(mode="json")
                _upsert_artifact(
                    session,
                    key=ARTIFACT_KEY_APRIL_REPLAY,
                    fingerprint=replay_fp,
                    model_run_id=replay_model_run_id,
                    payload=replay_payload,
                )
                artifacts_written.append(ARTIFACT_KEY_APRIL_REPLAY)
                replay_scene_ids = _extract_replay_scene_ids_from_payload(replay_payload)

            if artifacts_written:
                session.commit()

            target_scene_ids = select_curated_preview_scene_ids(
                session,
                april_replay_scene_ids=replay_scene_ids,
                latest_valid_scene_id=latest_valid_scene_id,
                latest_attempted_scene_id=latest_attempted_scene_id,
            )

            written = 0
            skipped = 0
            unavailable = 0
            pruned = 0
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

                if prune_non_curated_previews and target_scene_ids:
                    target_set = set(target_scene_ids)
                    existing_ids = [
                        str(sid)
                        for sid in session.scalars(select(PrecomputedPreview.scene_id)).all()
                    ]
                    stale_ids = [sid for sid in existing_ids if sid not in target_set]
                    if stale_ids:
                        session.execute(
                            delete(PrecomputedPreview).where(
                                PrecomputedPreview.scene_id.in_(stale_ids)
                            )
                        )
                        session.commit()
                        pruned = len(stale_ids)
                        logger.info(
                            "Pruned %d superseded non-curated precomputed preview(s): %s",
                            pruned,
                            stale_ids,
                        )

            total_preview_bytes = sum(
                int(sz)
                for sz in session.scalars(select(PrecomputedPreview.size_bytes)).all()
            )

        return PrecomputeSummary(
            as_of_date=effective_date,
            artifacts_written=tuple(artifacts_written),
            target_preview_scene_ids=tuple(target_scene_ids),
            previews_written=written,
            previews_skipped=skipped,
            previews_unavailable=unavailable,
            total_preview_bytes=total_preview_bytes,
            artifacts_skipped=tuple(artifacts_skipped),
            previews_pruned=pruned,
        )
    finally:
        engine.dispose()
