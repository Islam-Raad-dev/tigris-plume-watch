"""Read-only domain service functions backing `/api/v1` endpoints (T3.2/T3.3, PRD P7, F10)."""

from __future__ import annotations

import hashlib
import json
import logging
import math
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from typing import TYPE_CHECKING, Any

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

if TYPE_CHECKING:
    import pandas as pd

    from tpw.model.detector import FittedPlumeDetector, ModelSpec

from tpw.api.preview import PreviewCacheService, has_downloadable_preview_assets
from tpw.api.schemas import (
    AprilReplayResponse,
    ArabicAdvisoryResponse,
    EtaResponse,
    EtaStationResponse,
    GeoJsonFeature,
    GeoJsonPolygonGeometry,
    HealthResponse,
    ObservationDetailResponse,
    ObservationsListResponse,
    ObservationSummaryResponse,
    PreviewMetadataResponse,
    RainDayItem,
    RainFlagStatusResponse,
    RainHistoryResponse,
    RainLocationResponse,
    ReplayDayResponse,
    ReplaySameDaySceneResponse,
    RiverGeometryResponse,
    StatusResponse,
)
from tpw.config import (
    ACTIVE_MODEL_RUN_ID,
    ADOPTED_ADVISORY_HEADING_AR,
    CHECK_NOW_MIN_PLUME_WIDTH,
    CONFLUENCE_BBOX,
    DOWNSTREAM_WATER_POLYGON_WGS84,
    EVAL_EVENT_END_DATE,
    EVAL_EVENT_START_DATE,
    HAMRIN_LAT,
    HAMRIN_LON,
    NORMAL_NON_SAFETY_NOTE_AR,
    RAIN_GATES_IMAGE_ALERTS_DEFAULT,
    RAIN_MAX_STALE_DAYS,
    RAIN_MIN_VALID_FRACTION,
    RAIN_ROLLING_WINDOW_DAYS,
    RAIN_TRIGGER_LOOKBACK_DAYS,
    RAIN_TRIGGER_THRESHOLD_MM,
    STALE_AFTER_DAYS,
    UPSTREAM_WATER_POLYGON_WGS84,
)
from tpw.db.models import (
    Assessment,
    Feature,
    ModelRun,
    PrecomputedArtifact,
    PrecomputedPreview,
    RainDay,
    Scene,
    utc_now,
)
from tpw.rules.advisory import ArabicAdvisory, render_arabic_advisory
from tpw.rules.eta import ETA_EXPIRED_AR, build_eta_table
from tpw.rules.rain_flag import RainFlagStatus, evaluate_rain_flag
from tpw.rules.state_machine import OpticalObservation, RiskState, assess_risk_state

logger = logging.getLogger(__name__)

APP_SERVICE_NAME = "tigris-plume-watch"
APP_VERSION = "0.1.0"
FEATURE_VERSION_F3 = "f3_v1"

ARTIFACT_KEY_HEALTH = "health_summary"
ARTIFACT_KEY_STATUS = "status_snapshot"
ARTIFACT_KEY_APRIL_REPLAY = "april_2026_replay"

_REJECT_REASON_AR_MAP: dict[str, str] = {
    "SKIP_CLOUD_SCL": "غيوم تغطي ممر النهر",
    "SKIP_CLOUD_SHADOW_SCL": "ظلال غيوم فوق ممر النهر",
    "SKIP_GLINT": "انعكاس شمس قوي على سطح المياه",
    "SKIP_GLINT_ASYMMETRIC": "انعكاس شمس غير متماثل على سطح المياه",
    "SKIP_LOW_WATER": "عدد بكسلات المياه الصالحة غير كافٍ",
    "ERR": "تعذّر قراءة بيانات الصورة الفضائية",
}


def fit_plume_detector(train_df: pd.DataFrame, spec: ModelSpec) -> FittedPlumeDetector:
    """Lazy wrapper around `tpw.model.detector.fit_plume_detector` so cold boot skips sklearn."""
    from tpw.model.detector import fit_plume_detector as _fit_plume_detector

    return _fit_plume_detector(train_df, spec)


def _get_adopted_m1_spec() -> ModelSpec:
    from tpw.model.detector import DEFAULT_MODEL_SPECS

    return next(spec for spec in DEFAULT_MODEL_SPECS if spec.run_id == ACTIVE_MODEL_RUN_ID)


def translate_reject_reason_ar(reject_reason: str | None) -> str | None:
    """Deterministic Arabic label for screening/glint/error rejection codes (GAP-09)."""
    if reject_reason is None:
        return None
    cleaned = reject_reason.strip()
    if not cleaned:
        return None
    if cleaned in _REJECT_REASON_AR_MAP:
        return _REJECT_REASON_AR_MAP[cleaned]
    if cleaned.startswith("ERR") or cleaned.startswith("ingest_error:"):
        return _REJECT_REASON_AR_MAP["ERR"]
    return "صورة غير صالحة بصرياً"


def _resolve_scene_validity(
    scene_valid: bool | None,
    scene_reject_reason: str | None,
    f3_values: dict[str, Any] | None,
) -> tuple[bool, str | None]:
    """Use authoritative `f3_v1` screening status when present, else fall back to `scene`."""
    if f3_values is not None:
        is_valid = bool(f3_values.get("valid", False))
        reject_raw = f3_values.get("reject_reason")
        reject_reason = None if is_valid else (str(reject_raw) if reject_raw else "INVALID_SCENE")
        return is_valid, reject_reason
    is_valid = bool(scene_valid)
    reject_reason = None if is_valid else (scene_reject_reason or "INVALID_SCENE")
    return is_valid, reject_reason


def _safe_float(val: Any) -> float | None:
    if val is None:
        return None
    try:
        num = float(val)
    except (TypeError, ValueError):
        return None
    return num if math.isfinite(num) else None


def _iso_or_none(value: date | datetime | None) -> str:
    if value is None:
        return ""
    return value.isoformat()


def _end_of_utc_day(day: date) -> datetime:
    return datetime(day.year, day.month, day.day, 23, 59, 59, 999999, tzinfo=UTC)


def _serialize_optical_obs(obs: OpticalObservation | None) -> dict[str, Any] | None:
    if obs is None:
        return None
    return {
        "scene_id": obs.scene_id,
        "acquired_at": obs.acquired_at.astimezone(UTC).isoformat(),
        "valid": obs.valid,
        "reject_reason": obs.reject_reason,
        "is_anomalous": obs.is_anomalous,
        "anomaly_score": obs.anomaly_score,
        "plume_width_fraction": obs.plume_width_fraction,
        "dn_over_up": obs.dn_over_up,
        "ndti_shift": obs.ndti_shift,
    }


def _deserialize_optical_obs(raw: dict[str, Any] | None) -> OpticalObservation | None:
    if raw is None:
        return None
    acq = datetime.fromisoformat(str(raw["acquired_at"]))
    acq = acq.replace(tzinfo=UTC) if acq.tzinfo is None else acq.astimezone(UTC)
    return OpticalObservation(
        scene_id=str(raw["scene_id"]),
        acquired_at=acq,
        valid=bool(raw["valid"]),
        reject_reason=None if raw.get("reject_reason") is None else str(raw["reject_reason"]),
        is_anomalous=bool(raw["is_anomalous"]),
        anomaly_score=_safe_float(raw.get("anomaly_score")),
        plume_width_fraction=_safe_float(raw.get("plume_width_fraction")),
        dn_over_up=_safe_float(raw.get("dn_over_up")),
        ndti_shift=_safe_float(raw.get("ndti_shift")),
    )


def _serialize_rain_status(rain_st: RainFlagStatus) -> RainFlagStatusResponse:
    show_values = rain_st.data_available or rain_st.is_active
    return RainFlagStatusResponse(
        as_of_date=rain_st.as_of_date,
        is_active=rain_st.is_active,
        data_available=rain_st.data_available,
        data_unavailable_reason=rain_st.data_unavailable_reason,
        threshold_mm=rain_st.threshold_mm,
        rolling_window_days=rain_st.rolling_window_days,
        lookback_days=rain_st.lookback_days,
        rain_sum_17d_mm=rain_st.rain_sum_17d_mm if show_values else None,
        peak_17d_in_prior_14d_mm=rain_st.peak_17d_in_prior_14d_mm if show_values else None,
        latest_rain_date=rain_st.latest_rain_date,
        rain_age_days=rain_st.rain_age_days,
        valid_days_in_span=rain_st.valid_days_in_span,
        span_days=rain_st.span_days,
        valid_days_in_rolling_window=rain_st.valid_days_in_rolling_window,
        missing_days_in_window=rain_st.missing_days_in_window,
    )


def _serialize_advisory(advisory: ArabicAdvisory) -> ArabicAdvisoryResponse:
    return ArabicAdvisoryResponse(
        state=advisory.state.value,  # type: ignore[arg-type]
        title_ar=advisory.title_ar,
        reason_ar=advisory.reason_ar,
        last_valid_image_ar=advisory.last_valid_image_ar,
        field_check_ar=advisory.field_check_ar,
        eta_summary_ar=advisory.eta_summary_ar,
        disclaimer_ar=advisory.disclaimer_ar,
        message_ar=advisory.message_ar,
    )


def serialize_eta_table(
    *,
    reference_utc: datetime | None = None,
    as_of_date: date | None = None,
) -> EtaResponse:
    """Serialize `build_eta_table` into the typed `/api/v1` ETA contract (PRD F9, GAP-11)."""
    raw = build_eta_table(reference_utc=reference_utc, as_of_date=as_of_date)
    stations = [EtaStationResponse(**row) for row in raw["stations"]]
    return EtaResponse(
        is_approximate=bool(raw["is_approximate"]),
        is_calibrated=bool(raw["is_calibrated"]),
        reference_utc=None
        if raw["reference_utc"] is None
        else datetime.fromisoformat(raw["reference_utc"]),
        as_of_date=None if raw["as_of_date"] is None else date.fromisoformat(raw["as_of_date"]),
        display_timezone=str(raw["display_timezone"]),
        expired_count=int(raw["expired_count"]),
        all_expired=bool(raw["all_expired"]),
        expired_notice_ar=ETA_EXPIRED_AR if raw["all_expired"] else None,
        disclaimer_en=str(raw["disclaimer_en"]),
        disclaimer_ar=str(raw["disclaimer_ar"]),
        stations=stations,
    )


def _load_scene_f3_rows(
    session: Session,
    *,
    max_date: date | None = None,
) -> list[tuple[Scene, dict[str, Any] | None]]:
    """Load `(Scene, f3_v1_values)` pairs chronologically, optionally capped `<= max_date`."""
    stmt = select(Scene).order_by(Scene.acquired_at.asc(), Scene.id.asc())
    if max_date is not None:
        stmt = stmt.where(Scene.acquired_at <= _end_of_utc_day(max_date))
    scenes = list(session.scalars(stmt).all())
    if not scenes:
        return []

    scene_ids = [sc.id for sc in scenes]
    f3_rows = session.scalars(
        select(Feature).where(
            Feature.version == FEATURE_VERSION_F3,
            Feature.scene_id.in_(scene_ids),
        )
    ).all()
    f3_map = {f.scene_id: f.values for f in f3_rows}
    return [(sc, f3_map.get(sc.id)) for sc in scenes]


def _build_m1_dataframe(
    scene_f3_pairs: list[tuple[Scene, dict[str, Any] | None]],
) -> pd.DataFrame:
    import pandas as pd

    records: list[dict[str, Any]] = []
    for sc, f3 in scene_f3_pairs:
        is_valid, reject_reason = _resolve_scene_validity(sc.valid, sc.reject_reason, f3)
        acq_utc = (
            sc.acquired_at.replace(tzinfo=UTC)
            if sc.acquired_at.tzinfo is None
            else sc.acquired_at.astimezone(UTC)
        )
        sc_date = acq_utc.date()
        f3_dict = f3 or {}
        dn_over_up = _safe_float(f3_dict.get("dn_over_up"))
        ndti_shift = _safe_float(f3_dict.get("ndti_shift"))
        has_m1_inputs = is_valid and (dn_over_up is not None) and (ndti_shift is not None)
        records.append(
            {
                "id": sc.id,
                "date": sc_date,
                "acquired_at": sc.acquired_at,
                "valid": has_m1_inputs,
                "screen_valid": is_valid,
                "reject_reason": reject_reason,
                "dn_over_up": dn_over_up,
                "ndti_shift": ndti_shift,
                "plume_width_fraction": _safe_float(f3_dict.get("plume_width_fraction")),
                "month": int(f3_dict.get("month", sc_date.month)),
                "is_orbit_r135": int(f3_dict.get("is_orbit_r135", 1 if sc.orbit == "R135" else 0)),
            }
        )
    return pd.DataFrame(records)


def _score_scene_causally_m1(
    df: pd.DataFrame,
    target_scene_id: str,
) -> tuple[bool, float | None]:
    """Score one scene using adopted M1 trained strictly on valid scenes `date < target_date`."""
    if df.empty:
        return False, None
    target_rows = df[df["id"] == target_scene_id]
    if target_rows.empty:
        return False, None
    target_row = target_rows.iloc[0]
    if not bool(target_row["valid"]):
        return False, None

    target_date: date = target_row["date"]
    train_df = df[(df["valid"]) & (df["date"] < target_date)]
    if len(train_df) < 10:
        logger.warning(
            "Insufficient prior valid scenes (%d < 10) before %s to fit M1 for %s",
            len(train_df),
            target_date,
            target_scene_id,
        )
        return False, None

    import pandas as pd

    fitted = fit_plume_detector(train_df, _get_adopted_m1_spec())
    scored = fitted.score_dataframe(target_rows)
    alert = bool(scored["alert"].iloc[0])
    raw_score = scored["anomaly_score"].iloc[0]
    score = None if pd.isna(raw_score) else float(raw_score)
    return alert, score


def _to_optical_observation(
    row: pd.Series,
    *,
    is_anomalous: bool,
    anomaly_score: float | None,
) -> OpticalObservation:
    import pandas as pd

    pw = _safe_float(row.get("plume_width_fraction"))
    dn = _safe_float(row.get("dn_over_up"))
    ndti = _safe_float(row.get("ndti_shift"))
    rej_raw = row.get("reject_reason")
    rej = None if (rej_raw is None or pd.isna(rej_raw)) else str(rej_raw)
    return OpticalObservation(
        scene_id=str(row["id"]),
        acquired_at=row["acquired_at"],
        valid=bool(row["screen_valid"]),
        reject_reason=rej,
        is_anomalous=is_anomalous,
        anomaly_score=anomaly_score,
        plume_width_fraction=pw,
        dn_over_up=dn,
        ndti_shift=ndti,
    )


def _active_model_run_id(session: Session) -> str:
    row = session.get(ModelRun, ACTIVE_MODEL_RUN_ID)
    if row is not None:
        return row.id
    return ACTIVE_MODEL_RUN_ID


def _compute_last_updated_at(session: Session) -> datetime | None:
    candidates = [
        session.scalar(select(func.max(Assessment.created_at))),
        session.scalar(select(func.max(Scene.ingested_at))),
        session.scalar(select(func.max(RainDay.updated_at))),
    ]
    non_null = [dt for dt in candidates if dt is not None]
    return max(non_null) if non_null else None


def _hash_parts(*parts: Any) -> str:
    hasher = hashlib.sha256()
    for part in parts:
        hasher.update(str(part).encode("utf-8"))
        hasher.update(b"|")
    return hasher.hexdigest()


def compute_health_sql_fingerprint(session: Session) -> tuple[str, int, datetime | None]:
    """Compute a lightweight SQL aggregate fingerprint for `/health` (< 500 B DB transfer)."""
    scene_count, latest_scene_acq, max_scene_ingested = session.execute(
        select(
            func.count(Scene.id),
            func.max(Scene.acquired_at),
            func.max(Scene.ingested_at),
        )
    ).one()
    f3_count, max_f3_computed = session.execute(
        select(func.count(Feature.scene_id), func.max(Feature.computed_at)).where(
            Feature.version == FEATURE_VERSION_F3
        )
    ).one()
    fp = _hash_parts(
        "health_v1",
        int(scene_count or 0),
        _iso_or_none(latest_scene_acq),
        _iso_or_none(max_scene_ingested),
        int(f3_count or 0),
        _iso_or_none(max_f3_computed),
    )
    return fp, int(scene_count or 0), latest_scene_acq


def compute_status_sql_fingerprints(
    session: Session,
    *,
    as_of_date: date,
) -> tuple[str, str, str, datetime | None]:
    """Return `(scene_f3_fp, full_status_fp, model_run_id, last_updated_at)` using tiny SQL."""
    cutoff_dt = _end_of_utc_day(as_of_date)
    model_run_id = _active_model_run_id(session)

    scene_count_le, latest_scene_acq_le, max_scene_ingested_le = session.execute(
        select(
            func.count(Scene.id),
            func.max(Scene.acquired_at),
            func.max(Scene.ingested_at),
        ).where(Scene.acquired_at <= cutoff_dt)
    ).one()
    latest_scene_id_le = session.scalar(
        select(Scene.id)
        .where(Scene.acquired_at <= cutoff_dt)
        .order_by(Scene.acquired_at.desc(), Scene.id.desc())
        .limit(1)
    )
    f3_count_le, max_f3_computed_le = session.execute(
        select(func.count(Feature.scene_id), func.max(Feature.computed_at))
        .select_from(Feature)
        .join(Scene, Scene.id == Feature.scene_id)
        .where(
            Feature.version == FEATURE_VERSION_F3,
            Scene.acquired_at <= cutoff_dt,
        )
    ).one()

    scene_f3_fp = _hash_parts(
        "status_scene_f3_v1",
        model_run_id,
        int(scene_count_le or 0),
        latest_scene_id_le or "",
        _iso_or_none(latest_scene_acq_le),
        _iso_or_none(max_scene_ingested_le),
        int(f3_count_le or 0),
        _iso_or_none(max_f3_computed_le),
    )

    span_days = RAIN_ROLLING_WINDOW_DAYS + RAIN_TRIGGER_LOOKBACK_DAYS - 1
    rain_window_start = as_of_date - timedelta(days=span_days - 1)
    rain_count_win, rain_nonnull_win, latest_rain_win, rain_sum_win, max_rain_upd_win = (
        session.execute(
            select(
                func.count(RainDay.date),
                func.count(RainDay.mm),
                func.max(RainDay.date),
                func.sum(RainDay.mm),
                func.max(RainDay.updated_at),
            ).where(RainDay.date >= rain_window_start, RainDay.date <= as_of_date)
        ).one()
    )
    last_updated_at = _compute_last_updated_at(session)
    rain_sum_str = "" if rain_sum_win is None else f"{float(rain_sum_win):.6f}"
    full_status_fp = _hash_parts(
        "status_full_v1",
        as_of_date.isoformat(),
        scene_f3_fp,
        int(rain_count_win or 0),
        int(rain_nonnull_win or 0),
        _iso_or_none(latest_rain_win),
        rain_sum_str,
        _iso_or_none(max_rain_upd_win),
        _iso_or_none(last_updated_at),
    )
    return scene_f3_fp, full_status_fp, model_run_id, last_updated_at


def compute_april_replay_sql_fingerprint(session: Session) -> tuple[str, str]:
    """Return `(sql_fingerprint, model_run_id)` strictly for `<= 2026-04-30` (< 500 B SQL)."""
    cutoff_dt = _end_of_utc_day(EVAL_EVENT_END_DATE)
    model_run_id = _active_model_run_id(session)

    scene_count, max_scene_acq, max_scene_ingested = session.execute(
        select(
            func.count(Scene.id),
            func.max(Scene.acquired_at),
            func.max(Scene.ingested_at),
        ).where(Scene.acquired_at <= cutoff_dt)
    ).one()
    latest_scene_id = session.scalar(
        select(Scene.id)
        .where(Scene.acquired_at <= cutoff_dt)
        .order_by(Scene.acquired_at.desc(), Scene.id.desc())
        .limit(1)
    )
    f3_count, max_f3_computed = session.execute(
        select(func.count(Feature.scene_id), func.max(Feature.computed_at))
        .select_from(Feature)
        .join(Scene, Scene.id == Feature.scene_id)
        .where(
            Feature.version == FEATURE_VERSION_F3,
            Scene.acquired_at <= cutoff_dt,
        )
    ).one()
    rain_count, rain_nonnull, max_rain_date, rain_sum, max_rain_updated = session.execute(
        select(
            func.count(RainDay.date),
            func.count(RainDay.mm),
            func.max(RainDay.date),
            func.sum(RainDay.mm),
            func.max(RainDay.updated_at),
        ).where(RainDay.date <= EVAL_EVENT_END_DATE)
    ).one()
    rain_sum_str = "" if rain_sum is None else f"{float(rain_sum):.6f}"
    fp = _hash_parts(
        "april_replay_v1",
        model_run_id,
        int(scene_count or 0),
        latest_scene_id or "",
        _iso_or_none(max_scene_acq),
        _iso_or_none(max_scene_ingested),
        int(f3_count or 0),
        _iso_or_none(max_f3_computed),
        int(rain_count or 0),
        int(rain_nonnull or 0),
        _iso_or_none(max_rain_date),
        rain_sum_str,
        _iso_or_none(max_rain_updated),
    )
    return fp, model_run_id


def get_precomputed_preview_sizes(
    session: Session,
    scene_ids: Sequence[str],
) -> dict[str, int]:
    """Fetch `size_bytes` only (never `png_bytes`) for any precomputed previews in DB."""
    if not scene_ids:
        return {}
    rows = session.execute(
        select(PrecomputedPreview.scene_id, PrecomputedPreview.size_bytes).where(
            PrecomputedPreview.scene_id.in_(list(scene_ids))
        )
    ).all()
    return {str(sid): int(size) for sid, size in rows}


def load_precomputed_preview_bytes(session: Session, scene_id: str) -> bytes | None:
    """Return raw PNG bytes for one precomputed preview if present in DB, else `None`."""
    row = session.scalar(
        select(PrecomputedPreview.png_bytes).where(PrecomputedPreview.scene_id == scene_id)
    )
    return bytes(row) if row is not None else None


def compute_authoritative_valid_counts(session: Session) -> tuple[int, datetime | None]:
    """Compute authoritative `f3_v1` valid scene count and latest valid timestamp (no assets)."""
    scene_rows = session.execute(
        select(Scene.id, Scene.acquired_at, Scene.valid, Scene.reject_reason).order_by(
            Scene.acquired_at.asc(), Scene.id.asc()
        )
    ).all()
    if not scene_rows:
        return 0, None
    f3_rows = session.execute(
        select(Feature.scene_id, Feature.values).where(Feature.version == FEATURE_VERSION_F3)
    ).all()
    f3_map = {str(sid): vals for sid, vals in f3_rows}
    valid_count = 0
    latest_valid_acq: datetime | None = None
    for sid, acq, sc_valid, sc_rej in scene_rows:
        is_valid, _ = _resolve_scene_validity(sc_valid, sc_rej, f3_map.get(str(sid)))
        if is_valid:
            valid_count += 1
            latest_valid_acq = acq
    return valid_count, latest_valid_acq


def compute_health(
    session: Session,
    *,
    preview_service: PreviewCacheService,
) -> HealthResponse:
    """Assemble `/api/v1/health` DB connectivity and freshness summary (GAP-14, ADR-018)."""
    session.execute(text("SELECT 1"))
    health_fp, scene_count, latest_scene_acquired_at = compute_health_sql_fingerprint(session)

    valid_scene_count: int
    latest_valid_acquired_at: datetime | None
    artifact = session.get(PrecomputedArtifact, ARTIFACT_KEY_HEALTH)
    if artifact is not None and artifact.fingerprint == health_fp:
        valid_scene_count = int(artifact.payload["valid_scene_count"])
        raw_lv = artifact.payload.get("latest_valid_scene_acquired_at")
        latest_valid_acquired_at = None if raw_lv is None else datetime.fromisoformat(str(raw_lv))
    else:
        valid_scene_count, latest_valid_acquired_at = compute_authoritative_valid_counts(session)

    rain_day_count = int(session.scalar(select(func.count()).select_from(RainDay)) or 0)
    latest_rain_date = session.scalar(select(func.max(RainDay.date)))
    latest_assessment_date = session.scalar(select(func.max(Assessment.date)))
    last_run_at = _compute_last_updated_at(session)

    disk_preview_ids = preview_service.list_cached_scene_ids()
    db_preview_ids = {
        str(sid) for sid in session.scalars(select(PrecomputedPreview.scene_id)).all()
    }
    preview_cache_count = len(disk_preview_ids | db_preview_ids)

    return HealthResponse(
        status="ok",
        service=APP_SERVICE_NAME,
        version=APP_VERSION,
        checked_at=utc_now(),
        database_ok=True,
        scene_count=scene_count,
        valid_scene_count=valid_scene_count,
        rain_day_count=rain_day_count,
        latest_scene_acquired_at=latest_scene_acquired_at,
        latest_valid_scene_acquired_at=latest_valid_acquired_at,
        latest_rain_date=latest_rain_date,
        latest_assessment_date=latest_assessment_date,
        last_run_at=last_run_at,
        active_model_run_id=_active_model_run_id(session),
        preview_cache_count=preview_cache_count,
    )


def _load_rain_window_records(
    session: Session,
    *,
    as_of_date: date,
) -> list[tuple[date, float | None]]:
    span_days = RAIN_ROLLING_WINDOW_DAYS + RAIN_TRIGGER_LOOKBACK_DAYS - 1
    window_start = as_of_date - timedelta(days=span_days - 1)
    rain_rows = session.execute(
        select(RainDay.date, RainDay.mm)
        .where(RainDay.date >= window_start, RainDay.date <= as_of_date)
        .order_by(RainDay.date.asc())
    ).all()
    return [(d, mm) for d, mm in rain_rows]


def _build_status_response(
    *,
    as_of_date: date,
    latest_valid_obs: OpticalObservation | None,
    latest_attempted_obs: OpticalObservation | None,
    rain_status: RainFlagStatus,
    model_run_id: str,
    last_updated_at: datetime | None,
) -> StatusResponse:
    assessment = assess_risk_state(
        as_of_date=as_of_date,
        latest_valid_scene=latest_valid_obs,
        latest_attempted_scene=latest_attempted_obs,
        rain_status=rain_status,
        min_plume_width=CHECK_NOW_MIN_PLUME_WIDTH,
        stale_after_days=STALE_AFTER_DAYS,
        rain_gates_image_alerts=RAIN_GATES_IMAGE_ALERTS_DEFAULT,
    )
    advisory = render_arabic_advisory(assessment)
    eta = (
        serialize_eta_table(
            reference_utc=assessment.latest_valid_acquired_at,
            as_of_date=as_of_date,
        )
        if assessment.state == RiskState.CHECK_NOW
        else None
    )

    return StatusResponse(
        mode="live",
        as_of_date=as_of_date,
        last_updated_at=last_updated_at,
        model_run_id=model_run_id,
        state=assessment.state.value,  # type: ignore[arg-type]
        is_safe_claim=False,
        non_safety_note_ar=(
            NORMAL_NON_SAFETY_NOTE_AR if assessment.state == RiskState.NORMAL else None
        ),
        is_stale=assessment.is_stale,
        rain_flag_active=assessment.rain_flag_active,
        rain_data_available=assessment.rain_data_available,
        rain_gated_mode=assessment.rain_gated_mode,
        latest_valid_scene_id=assessment.latest_valid_scene_id,
        latest_valid_acquired_at=assessment.latest_valid_acquired_at,
        image_age_days=assessment.image_age_days,
        latest_attempted_scene_id=assessment.latest_attempted_scene_id,
        latest_attempted_reject_reason=assessment.latest_attempted_reject_reason,
        latest_attempted_reject_reason_ar=translate_reject_reason_ar(
            assessment.latest_attempted_reject_reason
        ),
        plume_width_fraction=assessment.plume_width_fraction,
        plume_width_threshold=assessment.plume_width_threshold,
        is_anomalous=assessment.is_anomalous,
        is_wide=assessment.is_wide,
        rain_sum_17d_mm=assessment.rain_sum_17d_mm,
        rain_peak_17d_in_prior_14d_mm=assessment.rain_peak_17d_in_prior_14d_mm,
        rain_threshold_mm=RAIN_TRIGGER_THRESHOLD_MM,
        rain_status=_serialize_rain_status(rain_status),
        reasons=list(assessment.reasons),
        advisory_heading_ar=ADOPTED_ADVISORY_HEADING_AR,
        advisory=_serialize_advisory(advisory),
        eta=eta,
    )


def compute_status_with_observations(
    session: Session,
    *,
    as_of_date: date,
) -> tuple[StatusResponse, OpticalObservation | None, OpticalObservation | None]:
    """Run exact causal M1 + rules status computation and return `(status, valid_obs, att_obs)`."""
    pairs = _load_scene_f3_rows(session, max_date=as_of_date)
    df = _build_m1_dataframe(pairs)
    rain_records = _load_rain_window_records(session, as_of_date=as_of_date)
    rain_status = evaluate_rain_flag(rain_records, as_of_date)

    latest_valid_obs: OpticalObservation | None = None
    latest_attempted_obs: OpticalObservation | None = None

    if not df.empty:
        valid_df = df[df["screen_valid"]]
        if not valid_df.empty:
            latest_valid_row = valid_df.iloc[-1]
            is_anom, score = _score_scene_causally_m1(df, str(latest_valid_row["id"]))
            latest_valid_obs = _to_optical_observation(
                latest_valid_row,
                is_anomalous=is_anom,
                anomaly_score=score,
            )

        latest_row = df.iloc[-1]
        if latest_valid_obs is not None and str(latest_row["id"]) == latest_valid_obs.scene_id:
            latest_attempted_obs = latest_valid_obs
        else:
            latest_attempted_obs = _to_optical_observation(
                latest_row,
                is_anomalous=False,
                anomaly_score=None,
            )

    status = _build_status_response(
        as_of_date=as_of_date,
        latest_valid_obs=latest_valid_obs,
        latest_attempted_obs=latest_attempted_obs,
        rain_status=rain_status,
        model_run_id=_active_model_run_id(session),
        last_updated_at=_compute_last_updated_at(session),
    )
    return status, latest_valid_obs, latest_attempted_obs


def compute_live_status(
    session: Session,
    *,
    as_of_date: date,
    cache: dict[str, StatusResponse] | None = None,
) -> StatusResponse:
    """Serve precomputed operational status (0 ML fits) or compute strictly causally on demand.

    Zero-ML fast paths (ADR-018):
    1. Exact snapshot match (`as_of_date` + full SQL fingerprint) -> returns stored snapshot.
    2. Day-advanced match (scenes/f3 unchanged on a later calendar date) -> reuses stored causal
       `M1` score for `latest_valid_obs`, queries only the 30-day `rain_day` window, and runs pure
       Python rules so `STALE` after 7 days, rain staleness, and ETA expiry stay 100% exact.
    3. Fallback when DB has no precomputed snapshot or scenes changed -> exact live computation.
    """
    scene_f3_fp, full_status_fp, model_run_id, last_updated_at = compute_status_sql_fingerprints(
        session,
        as_of_date=as_of_date,
    )

    if cache is not None and full_status_fp in cache:
        return cache[full_status_fp]

    artifact = session.get(PrecomputedArtifact, ARTIFACT_KEY_STATUS)
    if artifact is not None and artifact.model_run_id == model_run_id:
        if (
            artifact.fingerprint == full_status_fp
            and artifact.payload.get("as_of_date") == as_of_date.isoformat()
            and "status" in artifact.payload
        ):
            status = StatusResponse.model_validate(artifact.payload["status"])
            if cache is not None:
                cache.clear()
                cache[full_status_fp] = status
            return status

        if artifact.payload.get("scene_f3_fingerprint") == scene_f3_fp:
            latest_valid_obs = _deserialize_optical_obs(artifact.payload.get("latest_valid_obs"))
            latest_attempted_obs = _deserialize_optical_obs(
                artifact.payload.get("latest_attempted_obs")
            )
            rain_records = _load_rain_window_records(session, as_of_date=as_of_date)
            rain_status = evaluate_rain_flag(rain_records, as_of_date)
            status = _build_status_response(
                as_of_date=as_of_date,
                latest_valid_obs=latest_valid_obs,
                latest_attempted_obs=latest_attempted_obs,
                rain_status=rain_status,
                model_run_id=model_run_id,
                last_updated_at=last_updated_at,
            )
            if cache is not None:
                cache.clear()
                cache[full_status_fp] = status
            return status

    status, _, _ = compute_status_with_observations(session, as_of_date=as_of_date)
    if cache is not None:
        cache.clear()
        cache[full_status_fp] = status
    return status


def _scene_to_observation_summary(
    scene: Scene,
    f3_values: dict[str, Any] | None,
    preview_service: PreviewCacheService,
    *,
    precomputed_size_bytes: int | None = None,
) -> ObservationSummaryResponse:
    is_valid, reject_reason = _resolve_scene_validity(scene.valid, scene.reject_reason, f3_values)
    f3 = f3_values or {}
    pw = _safe_float(f3.get("plume_width_fraction")) if is_valid else None
    is_wide = None if pw is None else bool(pw >= CHECK_NOW_MIN_PLUME_WIDTH)
    b1_raw = f3.get("b1_rain_alert")
    cached, _ = preview_service.get_cache_info(
        scene.id,
        precomputed_size_bytes=precomputed_size_bytes,
    )
    preview_available = cached or has_downloadable_preview_assets(scene.assets_json)
    return ObservationSummaryResponse(
        scene_id=scene.id,
        acquired_at=scene.acquired_at,
        acquired_date=scene.acquired_at.date(),
        platform=scene.platform,
        orbit=scene.orbit,
        cloud=scene.cloud,
        valid=is_valid,
        reject_reason=reject_reason,
        reject_reason_ar=translate_reject_reason_ar(reject_reason),
        dn_over_up=_safe_float(f3.get("dn_over_up")) if is_valid else None,
        darkening_pct=_safe_float(f3.get("darkening_pct")) if is_valid else None,
        ndti_shift=_safe_float(f3.get("ndti_shift")) if is_valid else None,
        plume_width_fraction=pw,
        plume_width_threshold=CHECK_NOW_MIN_PLUME_WIDTH,
        is_wide=is_wide,
        b1_rain_alert=None if b1_raw is None else bool(b1_raw),
        preview_url=f"/api/v1/observations/{scene.id}/preview",
        preview_available=preview_available,
    )


def list_observations(
    session: Session,
    *,
    preview_service: PreviewCacheService,
    from_date: date | None = None,
    to_date: date | None = None,
    limit: int = 50,
    valid: bool | None = None,
) -> ObservationsListResponse:
    """List newest-first observations with optional date range & authoritative validity filter."""
    filters = []
    if from_date is not None:
        start_dt = datetime(from_date.year, from_date.month, from_date.day, 0, 0, 0, tzinfo=UTC)
        filters.append(Scene.acquired_at >= start_dt)
    if to_date is not None:
        filters.append(Scene.acquired_at <= _end_of_utc_day(to_date))

    if valid is None:
        total = int(
            session.scalar(select(func.count(Scene.id)).where(*filters)) or 0
        )
        if total == 0:
            return ObservationsListResponse(total=0, limit=limit, items=[])
        scenes = list(
            session.scalars(
                select(Scene)
                .where(*filters)
                .order_by(Scene.acquired_at.desc(), Scene.id.desc())
                .limit(limit)
            ).all()
        )
        scene_ids = [sc.id for sc in scenes]
        f3_rows = session.scalars(
            select(Feature).where(
                Feature.version == FEATURE_VERSION_F3,
                Feature.scene_id.in_(scene_ids),
            )
        ).all()
        f3_map = {f.scene_id: f.values for f in f3_rows}
        precomputed_sizes = get_precomputed_preview_sizes(session, scene_ids)
        items = [
            _scene_to_observation_summary(
                sc,
                f3_map.get(sc.id),
                preview_service,
                precomputed_size_bytes=precomputed_sizes.get(sc.id),
            )
            for sc in scenes
        ]
        return ObservationsListResponse(total=total, limit=limit, items=items)

    scenes = list(
        session.scalars(
            select(Scene).where(*filters).order_by(Scene.acquired_at.desc(), Scene.id.desc())
        ).all()
    )
    if not scenes:
        return ObservationsListResponse(total=0, limit=limit, items=[])

    f3_rows = session.scalars(
        select(Feature).where(
            Feature.version == FEATURE_VERSION_F3,
            Feature.scene_id.in_([sc.id for sc in scenes]),
        )
    ).all()
    f3_map = {f.scene_id: f.values for f in f3_rows}

    matched_scenes: list[tuple[Scene, dict[str, Any] | None]] = []
    for sc in scenes:
        f3_vals = f3_map.get(sc.id)
        is_valid, _ = _resolve_scene_validity(sc.valid, sc.reject_reason, f3_vals)
        if is_valid != valid:
            continue
        matched_scenes.append((sc, f3_vals))

    top_scenes = matched_scenes[:limit]
    precomputed_sizes = get_precomputed_preview_sizes(session, [sc.id for sc, _ in top_scenes])
    items = [
        _scene_to_observation_summary(
            sc,
            f3_vals,
            preview_service,
            precomputed_size_bytes=precomputed_sizes.get(sc.id),
        )
        for sc, f3_vals in top_scenes
    ]
    return ObservationsListResponse(total=len(matched_scenes), limit=limit, items=items)


def get_observation_detail(
    session: Session,
    *,
    scene_id: str,
    preview_service: PreviewCacheService,
) -> ObservationDetailResponse | None:
    """Return full detail for one observation including F3 features and preview metadata."""
    scene = session.get(Scene, scene_id)
    if scene is None:
        return None
    f3_row = session.get(Feature, (scene.id, FEATURE_VERSION_F3))
    f3_vals = None if f3_row is None else dict(f3_row.values)
    precomputed_size = get_precomputed_preview_sizes(session, [scene.id]).get(scene.id)
    summary = _scene_to_observation_summary(
        scene,
        f3_vals,
        preview_service,
        precomputed_size_bytes=precomputed_size,
    )
    meta = preview_service.build_bounds_metadata(
        scene_id=scene.id,
        acquired_at=scene.acquired_at,
        image_url=f"/api/v1/observations/{scene.id}/preview",
        assets=scene.assets_json,
        precomputed_size_bytes=precomputed_size,
    )
    return ObservationDetailResponse(
        **summary.model_dump(),
        feature_version=FEATURE_VERSION_F3 if f3_row is not None else None,
        features=f3_vals,
        model_run_id=_active_model_run_id(session),
        preview=PreviewMetadataResponse(**meta),
    )


def compute_rain_history(
    session: Session,
    *,
    from_date: date | None,
    to_date: date | None,
    today_utc: date,
) -> RainHistoryResponse:
    """Return Hamrin daily rainfall with causal 17d rolling sums and availability summary."""
    explicit_to = to_date is not None
    if to_date is None:
        latest_db_date = session.scalar(
            select(func.max(RainDay.date)).where(RainDay.date <= today_utc)
        )
        effective_to = latest_db_date if latest_db_date is not None else today_utc
    else:
        effective_to = to_date

    effective_from = (
        from_date if from_date is not None else effective_to - timedelta(days=29)
    )
    summary_as_of = effective_to if explicit_to else today_utc
    span_days = RAIN_ROLLING_WINDOW_DAYS + RAIN_TRIGGER_LOOKBACK_DAYS - 1
    query_start = min(effective_from, summary_as_of) - timedelta(days=span_days - 1)
    query_end = max(effective_to, summary_as_of)

    rows = session.scalars(
        select(RainDay)
        .where(RainDay.date >= query_start, RainDay.date <= query_end)
        .order_by(RainDay.date.asc())
    ).all()

    mm_by_date: dict[date, float | None] = {}
    for row in rows:
        mm_by_date[row.date] = _safe_float(row.mm)

    rain_records_for_summary = [
        (row.date, mm_by_date[row.date]) for row in rows if row.date <= summary_as_of
    ]
    summary = evaluate_rain_flag(rain_records_for_summary, summary_as_of)

    min_rolling_valid = math.ceil(RAIN_ROLLING_WINDOW_DAYS * RAIN_MIN_VALID_FRACTION)
    day_items: list[RainDayItem] = []
    for row in rows:
        if effective_from <= row.date <= effective_to:
            window_sum = 0.0
            valid_in_window = 0
            newest_valid_date: date | None = None
            for offset in range(RAIN_ROLLING_WINDOW_DAYS):
                d_prev = row.date - timedelta(days=offset)
                val = mm_by_date.get(d_prev)
                if val is not None:
                    window_sum += val
                    valid_in_window += 1
                    if newest_valid_date is None or d_prev > newest_valid_date:
                        newest_valid_date = d_prev

            rounded_sum = round(window_sum, 3)
            has_coverage = valid_in_window >= min_rolling_valid
            is_fresh = (
                newest_valid_date is not None
                and (row.date - newest_valid_date).days <= RAIN_MAX_STALE_DAYS
            )
            is_triggered = rounded_sum >= RAIN_TRIGGER_THRESHOLD_MM
            rolling_17d: float | None = (
                rounded_sum if ((has_coverage and is_fresh) or is_triggered) else None
            )
            day_items.append(
                RainDayItem(
                    date=row.date,
                    mm=mm_by_date[row.date],
                    source=row.source,
                    rolling_17d_mm=rolling_17d,
                )
            )

    return RainHistoryResponse(
        location=RainLocationResponse(
            name_en="Hamrin Basin",
            name_ar="حوض حمرين",
            lat=HAMRIN_LAT,
            lon=HAMRIN_LON,
        ),
        from_date=effective_from,
        to_date=effective_to,
        threshold_mm=RAIN_TRIGGER_THRESHOLD_MM,
        rolling_window_days=RAIN_ROLLING_WINDOW_DAYS,
        lookback_days=RAIN_TRIGGER_LOOKBACK_DAYS,
        summary=_serialize_rain_status(summary),
        days=day_items,
    )


def _april_replay_content_fingerprint(
    pairs: list[tuple[Scene, dict[str, Any] | None]],
    rain_records: list[tuple[date, float | None]],
    model_run_id: str,
) -> str:
    hasher = hashlib.sha256()
    hasher.update(model_run_id.encode("utf-8"))
    for sc, f3 in pairs:
        payload = json.dumps(
            {
                "id": sc.id,
                "acq": sc.acquired_at.isoformat(),
                "valid": sc.valid,
                "rej": sc.reject_reason,
                "f3": f3,
            },
            sort_keys=True,
            default=str,
        )
        hasher.update(payload.encode("utf-8"))
    for d, mm in rain_records:
        hasher.update(f"{d.isoformat()}:{mm}|".encode())
    return hasher.hexdigest()


def compute_april_2026_replay_live(session: Session) -> AprilReplayResponse:
    """Always compute strictly causal April 2026 replay directly from DB rows (zero cache)."""
    pairs = _load_scene_f3_rows(session, max_date=EVAL_EVENT_END_DATE)
    rain_rows = session.scalars(
        select(RainDay)
        .where(RainDay.date <= EVAL_EVENT_END_DATE)
        .order_by(RainDay.date.asc())
    ).all()
    rain_records: list[tuple[date, float | None]] = [(r.date, r.mm) for r in rain_rows]
    model_run_id = _active_model_run_id(session)
    return _compute_april_2026_replay_from_rows(pairs, rain_records, model_run_id)


def _compute_april_2026_replay_from_rows(
    pairs: list[tuple[Scene, dict[str, Any] | None]],
    rain_records: list[tuple[date, float | None]],
    model_run_id: str,
) -> AprilReplayResponse:
    df = _build_m1_dataframe(pairs)
    pre_apr_df = df[df["date"] < EVAL_EVENT_START_DATE] if not df.empty else df
    apr_df = (
        df[(df["date"] >= EVAL_EVENT_START_DATE) & (df["date"] <= EVAL_EVENT_END_DATE)]
        if not df.empty
        else df
    )

    cur_valid: OpticalObservation | None = None
    cur_attempted: OpticalObservation | None = None

    if not pre_apr_df.empty:
        valid_pre = pre_apr_df[pre_apr_df["screen_valid"]]
        if not valid_pre.empty:
            r0 = valid_pre.iloc[-1]
            is_anom0, score0 = _score_scene_causally_m1(pre_apr_df, str(r0["id"]))
            cur_valid = _to_optical_observation(r0, is_anomalous=is_anom0, anomaly_score=score0)
        last_pre = pre_apr_df.iloc[-1]
        if cur_valid is not None and str(last_pre["id"]) == cur_valid.scene_id:
            cur_attempted = cur_valid
        else:
            cur_attempted = _to_optical_observation(
                last_pre, is_anomalous=False, anomaly_score=None
            )

    apr_by_date: dict[date, pd.Series] = {}
    if not apr_df.empty:
        for _, row in apr_df.iterrows():
            apr_by_date[row["date"]] = row

    day_responses: list[ReplayDayResponse] = []
    n_days = (EVAL_EVENT_END_DATE - EVAL_EVENT_START_DATE).days + 1
    for offset in range(n_days):
        day = EVAL_EVENT_START_DATE + timedelta(days=offset)
        rain_st = evaluate_rain_flag(rain_records, day)
        scene_row = apr_by_date.get(day)
        same_day_schema: ReplaySameDaySceneResponse | None = None

        if scene_row is not None:
            causal_df = df[df["date"] <= day]
            is_anom, score = _score_scene_causally_m1(causal_df, str(scene_row["id"]))
            obs_today = _to_optical_observation(
                scene_row,
                is_anomalous=is_anom,
                anomaly_score=score,
            )
            cur_attempted = obs_today
            if obs_today.valid:
                cur_valid = obs_today
            same_day_schema = ReplaySameDaySceneResponse(
                scene_id=obs_today.scene_id,
                acquired_at=obs_today.acquired_at,
                valid=obs_today.valid,
                reject_reason=obs_today.reject_reason,
                reject_reason_ar=translate_reject_reason_ar(obs_today.reject_reason),
                plume_width_fraction=obs_today.plume_width_fraction if obs_today.valid else None,
                is_anomalous=obs_today.is_anomalous,
            )

        assessment = assess_risk_state(
            as_of_date=day,
            latest_valid_scene=cur_valid,
            latest_attempted_scene=cur_attempted,
            rain_status=rain_st,
            min_plume_width=CHECK_NOW_MIN_PLUME_WIDTH,
            stale_after_days=STALE_AFTER_DAYS,
            rain_gates_image_alerts=RAIN_GATES_IMAGE_ALERTS_DEFAULT,
        )
        advisory = render_arabic_advisory(assessment)
        eta = (
            serialize_eta_table(
                reference_utc=assessment.latest_valid_acquired_at,
                as_of_date=day,
            )
            if assessment.state == RiskState.CHECK_NOW
            else None
        )

        is_new_valid = assessment.image_age_days == 0 and not assessment.is_stale
        is_carried = (
            not assessment.is_stale
            and assessment.image_age_days is not None
            and assessment.image_age_days > 0
        )

        if same_day_schema is not None and same_day_schema.valid:
            obs_kind = "new_valid_scene"
        elif assessment.is_stale:
            obs_kind = (
                "stale_with_rejected_scene"
                if same_day_schema is not None
                else "stale_no_overpass"
            )
        else:
            obs_kind = (
                "carried_with_rejected_scene"
                if same_day_schema is not None
                else "carried_no_overpass"
            )

        day_responses.append(
            ReplayDayResponse(
                date=day,
                state=assessment.state.value,  # type: ignore[arg-type]
                is_safe_claim=False,
                non_safety_note_ar=(
                    NORMAL_NON_SAFETY_NOTE_AR if assessment.state == RiskState.NORMAL else None
                ),
                is_stale=assessment.is_stale,
                is_new_valid_image=is_new_valid,
                is_carried_state=is_carried,
                day_observation_kind=obs_kind,  # type: ignore[arg-type]
                same_day_scene=same_day_schema,
                latest_valid_scene_id=assessment.latest_valid_scene_id,
                latest_valid_acquired_at=assessment.latest_valid_acquired_at,
                image_age_days=assessment.image_age_days,
                plume_width_fraction=assessment.plume_width_fraction,
                plume_width_threshold=assessment.plume_width_threshold,
                is_anomalous=assessment.is_anomalous,
                is_wide=assessment.is_wide,
                rain_flag_active=assessment.rain_flag_active,
                rain_data_available=assessment.rain_data_available,
                rain_sum_17d_mm=assessment.rain_sum_17d_mm,
                rain_peak_17d_in_prior_14d_mm=assessment.rain_peak_17d_in_prior_14d_mm,
                rain_status=_serialize_rain_status(rain_st),
                reasons=list(assessment.reasons),
                advisory_heading_ar=ADOPTED_ADVISORY_HEADING_AR,
                advisory=_serialize_advisory(advisory),
                eta=eta,
            )
        )

    return AprilReplayResponse(
        event_id="april-2026",
        start_date=EVAL_EVENT_START_DATE,
        end_date=EVAL_EVENT_END_DATE,
        strictly_causal=True,
        model_run_id=model_run_id,
        rain_gated_mode=RAIN_GATES_IMAGE_ALERTS_DEFAULT,
        total_days=len(day_responses),
        days=day_responses,
    )


def compute_april_2026_replay(
    session: Session,
    *,
    cache: dict[str, AprilReplayResponse] | None = None,
) -> AprilReplayResponse:
    """Serve precomputed strictly causal April 2026 replay (0 ML fits) or compute on demand.

    Strict causality guarantees:
    - Never queries scenes or rainfall rows after `2026-04-30`.
    - Never queries `label` rows.
    - Every scored scene uses adopted `M1` fitted strictly on valid scenes `date < scene_date`.
    """
    sql_fp, model_run_id = compute_april_replay_sql_fingerprint(session)
    mem_precomputed_key = f"precomputed:{sql_fp}"
    if cache is not None and mem_precomputed_key in cache:
        return cache[mem_precomputed_key]

    artifact = session.get(PrecomputedArtifact, ARTIFACT_KEY_APRIL_REPLAY)
    if (
        artifact is not None
        and artifact.fingerprint == sql_fp
        and artifact.model_run_id == model_run_id
    ):
        result = AprilReplayResponse.model_validate(artifact.payload)
        if cache is not None:
            cache.clear()
            cache[mem_precomputed_key] = result
        return result

    pairs = _load_scene_f3_rows(session, max_date=EVAL_EVENT_END_DATE)
    rain_rows = session.scalars(
        select(RainDay)
        .where(RainDay.date <= EVAL_EVENT_END_DATE)
        .order_by(RainDay.date.asc())
    ).all()
    rain_records: list[tuple[date, float | None]] = [(r.date, r.mm) for r in rain_rows]

    content_fp = _april_replay_content_fingerprint(pairs, rain_records, model_run_id)
    if cache is not None and content_fp in cache:
        return cache[content_fp]

    result = _compute_april_2026_replay_from_rows(pairs, rain_records, model_run_id)
    if cache is not None:
        cache.clear()
        cache[content_fp] = result
    return result


def build_river_geometry() -> RiverGeometryResponse:
    """Return static pre-2026 Tigris river corridor polygons & AOI bbox (no plume outline)."""
    min_lon, min_lat, max_lon, max_lat = CONFLUENCE_BBOX
    aoi_ring = [
        [min_lon, min_lat],
        [max_lon, min_lat],
        [max_lon, max_lat],
        [min_lon, max_lat],
        [min_lon, min_lat],
    ]
    up_ring = [[float(lon), float(lat)] for lon, lat in UPSTREAM_WATER_POLYGON_WGS84]
    dn_ring = [[float(lon), float(lat)] for lon, lat in DOWNSTREAM_WATER_POLYGON_WGS84]

    return RiverGeometryResponse(
        type="FeatureCollection",
        crs="EPSG:4326",
        bbox=[min_lon, min_lat, max_lon, max_lat],
        plume_outline_included=False,
        note_ar=(
            "مضلعات ممر نهر دجلة الثابتة ومنطقة الدراسة عند ملتقى ديالى ودجلة "
            "دون رسم حدود البقعة."
        ),
        features=[
            GeoJsonFeature(
                id="aoi_bbox",
                properties={
                    "role": "aoi_bbox",
                    "name_en": "Diyala-Tigris Confluence AOI",
                    "name_ar": "منطقة الدراسة عند ملتقى ديالى ودجلة",
                },
                geometry=GeoJsonPolygonGeometry(coordinates=[aoi_ring]),
            ),
            GeoJsonFeature(
                id="upstream_tigris",
                properties={
                    "role": "upstream_reference",
                    "name_en": "Upstream Tigris Reference Corridor",
                    "name_ar": "ممر دجلة المرجعي أعلى المصب",
                },
                geometry=GeoJsonPolygonGeometry(coordinates=[up_ring]),
            ),
            GeoJsonFeature(
                id="downstream_tigris",
                properties={
                    "role": "downstream_monitored",
                    "name_en": "Downstream Tigris Monitored Corridor",
                    "name_ar": "ممر دجلة المرصود أسفل مصب ديالى",
                },
                geometry=GeoJsonPolygonGeometry(coordinates=[dn_ring]),
            ),
        ],
    )
