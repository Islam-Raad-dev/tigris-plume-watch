"""Read-only FastAPI application (`/api/v1`) for Tigris Plume Watch (T3.2, PRD P7)."""

from __future__ import annotations

import logging
from collections.abc import Callable, Generator
from datetime import date, datetime
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, FastAPI, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from tpw.api.preview import (
    PreviewCacheService,
    PreviewFetchError,
    PreviewUnavailableError,
    RgbFetcher,
    fetch_native_10m_rgb_window,
)
from tpw.api.schemas import (
    ApiErrorResponse,
    AprilReplayResponse,
    EtaResponse,
    HealthResponse,
    ObservationDetailResponse,
    ObservationsListResponse,
    PreviewMetadataResponse,
    RainHistoryResponse,
    RiverGeometryResponse,
    StatusResponse,
)
from tpw.api.services import (
    APP_VERSION,
    build_river_geometry,
    compute_april_2026_replay,
    compute_health,
    compute_live_status,
    compute_rain_history,
    get_observation_detail,
    list_observations,
    serialize_eta_table,
)
from tpw.config import PREVIEW_RESOLUTION_M, get_settings
from tpw.db.models import Scene, utc_now
from tpw.db.session import create_db_engine, make_session_factory

logger = logging.getLogger(__name__)


def _get_db_session(request: Request) -> Generator[Session, None, None]:
    session_factory = request.app.state.session_factory
    with session_factory() as session:
        yield session


DbSession = Annotated[Session, Depends(_get_db_session)]


class ApiHttpError(Exception):
    """Structured HTTP error carrying a machine error_code and Arabic message."""

    def __init__(
        self,
        *,
        status_code: int,
        error_code: str,
        detail: str,
        message_ar: str,
    ) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.error_code = error_code
        self.detail = detail
        self.message_ar = message_ar


def create_app(
    *,
    database_url: str | None = None,
    preview_cache_dir: Path | None = None,
    today_fn: Callable[[], date] | None = None,
    rgb_fetcher: RgbFetcher = fetch_native_10m_rgb_window,
) -> FastAPI:
    """Create a configured read-only FastAPI app with injectable storage, clock, and preview IO."""
    settings = get_settings()
    resolved_db_url = database_url or settings.database_url
    resolved_preview_dir = (
        Path(preview_cache_dir) if preview_cache_dir is not None else settings.preview_cache_dir
    )
    resolved_today_fn = today_fn or (lambda: utc_now().date())

    engine = create_db_engine(resolved_db_url)
    session_factory = make_session_factory(engine)
    preview_service = PreviewCacheService(
        resolved_preview_dir,
        rgb_fetcher=rgb_fetcher,
        timeout_seconds=settings.http_timeout_seconds,
        max_retries=settings.http_max_retries,
    )
    replay_cache: dict[str, AprilReplayResponse] = {}

    app = FastAPI(
        title="Tigris Plume Watch API",
        version=APP_VERSION,
        description=(
            "Read-only specialist monitoring API for pollution plumes at the Diyala-Tigris "
            "confluence (PRD P7, ADR-015, ADR-016, ADR-017). ISO-8601 UTC timestamps, "
            "deterministic Arabic fields (`_ar`), and on-demand native 10 m true-color previews."
        ),
    )
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.preview_service = preview_service
    app.state.replay_cache = replay_cache

    @app.exception_handler(ApiHttpError)
    async def _handle_api_error(_request: Request, exc: ApiHttpError) -> JSONResponse:
        payload = ApiErrorResponse(
            error_code=exc.error_code,
            detail=exc.detail,
            message_ar=exc.message_ar,
        )
        return JSONResponse(status_code=exc.status_code, content=payload.model_dump())

    @app.exception_handler(RequestValidationError)
    async def _handle_validation_error(
        _request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        payload = ApiErrorResponse(
            error_code="VALIDATION_ERROR",
            detail=str(exc.errors()),
            message_ar="معاملات الطلب غير صالحة؛ يُرجى التحقق من صيغة التاريخ أو القيم المدخلة.",
        )
        return JSONResponse(status_code=422, content=payload.model_dump())

    @app.exception_handler(Exception)
    async def _handle_unexpected_error(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled API error: %s", exc)
        payload = ApiErrorResponse(
            error_code="INTERNAL_SERVER_ERROR",
            detail="Internal server error.",
            message_ar=(
                "تعذّر إتمام الطلب مؤقتاً بسبب خطأ داخلي في الخادم؛ "
                "لا تعتمد على غياب البيانات كدليل أمان وافحص المياه ميدانياً عند الحاجة."
            ),
        )
        return JSONResponse(status_code=500, content=payload.model_dump())

    router = APIRouter(prefix="/api/v1")

    @router.get(
        "/health",
        response_model=HealthResponse,
        summary="Service and database freshness health check",
    )
    def get_health(session: DbSession) -> HealthResponse:
        return compute_health(session, preview_service=preview_service)

    @router.get(
        "/status",
        response_model=StatusResponse,
        summary="Current operational risk state, rainfall availability, and Arabic advisory",
    )
    def get_status(session: DbSession) -> StatusResponse:
        return compute_live_status(session, as_of_date=resolved_today_fn())

    @router.get(
        "/observations",
        response_model=ObservationsListResponse,
        responses={422: {"model": ApiErrorResponse}},
        summary="Newest-first list of Sentinel-2 observations for Evidence and rejected log",
    )
    def get_observations(
        session: DbSession,
        from_date: Annotated[date | None, Query(alias="from")] = None,
        to_date: Annotated[date | None, Query(alias="to")] = None,
        limit: Annotated[int, Query(ge=1, le=500)] = 50,
        valid: Annotated[bool | None, Query()] = None,
    ) -> ObservationsListResponse:
        if from_date is not None and to_date is not None and from_date > to_date:
            raise ApiHttpError(
                status_code=422,
                error_code="INVALID_DATE_RANGE",
                detail="`from` date must be less than or equal to `to` date.",
                message_ar="تاريخ البداية يجب أن يكون أقدم من أو مساوياً لتاريخ النهاية.",
            )
        return list_observations(
            session,
            preview_service=preview_service,
            from_date=from_date,
            to_date=to_date,
            limit=limit,
            valid=valid,
        )

    @router.get(
        "/observations/{scene_id}",
        response_model=ObservationDetailResponse,
        responses={404: {"model": ApiErrorResponse}},
        summary="Full scene details, F3 feature values, and georeferenced preview metadata",
    )
    def get_observation(
        scene_id: str,
        session: DbSession,
    ) -> ObservationDetailResponse:
        detail = get_observation_detail(
            session,
            scene_id=scene_id,
            preview_service=preview_service,
        )
        if detail is None:
            raise ApiHttpError(
                status_code=404,
                error_code="OBSERVATION_NOT_FOUND",
                detail=f"Observation '{scene_id}' not found.",
                message_ar="المشهد الفضائي المطلوب غير موجود في السجل.",
            )
        return detail

    @router.get(
        "/observations/{scene_id}/preview",
        response_model=PreviewMetadataResponse,
        responses={
            200: {
                "description": (
                    "Native 10 m true-color PNG image (default `format=png`) with WGS84 bounds "
                    "headers, or JSON georeferencing metadata when `format=json`."
                ),
                "content": {
                    "image/png": {"schema": {"type": "string", "format": "binary"}},
                    "application/json": {},
                },
            },
            404: {"model": ApiErrorResponse},
            503: {"model": ApiErrorResponse},
        },
        summary="On-demand native 10 m true-color RGB preview PNG or georeferencing metadata",
    )
    def get_observation_preview(
        scene_id: str,
        session: DbSession,
        format: Annotated[Literal["png", "json"], Query()] = "png",
    ) -> Response:
        scene = session.get(Scene, scene_id)
        if scene is None:
            raise ApiHttpError(
                status_code=404,
                error_code="OBSERVATION_NOT_FOUND",
                detail=f"Observation '{scene_id}' not found.",
                message_ar="المشهد الفضائي المطلوب غير موجود في السجل.",
            )

        if format == "json":
            meta = PreviewMetadataResponse(
                **preview_service.build_bounds_metadata(
                    scene_id=scene.id,
                    acquired_at=scene.acquired_at,
                    image_url=f"/api/v1/observations/{scene.id}/preview",
                    assets=scene.assets_json,
                )
            )
            return JSONResponse(content=meta.model_dump(mode="json"))

        try:
            rendered = preview_service.get_or_render_preview(
                scene_id=scene.id,
                assets=scene.assets_json,
            )
        except PreviewUnavailableError as exc:
            raise ApiHttpError(
                status_code=404,
                error_code="PREVIEW_UNAVAILABLE",
                detail=str(exc),
                message_ar="تعذّر توفير معاينة الألوان الحقيقية لهذا المشهد لعدم توفر ملفاته.",
            ) from exc
        except PreviewFetchError as exc:
            raise ApiHttpError(
                status_code=503,
                error_code="PREVIEW_FETCH_FAILED",
                detail=str(exc),
                message_ar=(
                    "تعذّر تحميل صورة المعاينة الفضائية من المصدر الخارجي مؤقتاً؛ "
                    "يُرجى المحاولة لاحقاً."
                ),
            ) from exc

        bounds_header = ",".join(str(v) for v in rendered.bounds_wgs84)
        return Response(
            content=rendered.png_bytes,
            media_type="image/png",
            headers={
                "Cache-Control": "public, max-age=86400",
                "X-TPW-Bounds-WGS84": bounds_header,
                "X-TPW-Width-Px": str(rendered.width_px),
                "X-TPW-Height-Px": str(rendered.height_px),
                "X-TPW-Resolution-M": str(PREVIEW_RESOLUTION_M),
                "X-TPW-Band-Composition": "true_color_rgb",
                "X-TPW-Cache-Status": rendered.cache_status,
            },
        )

    @router.get(
        "/geometry/river",
        response_model=RiverGeometryResponse,
        summary="Static pre-2026 Tigris river corridor polygons and AOI bounds (no plume outline)",
    )
    def get_river_geometry() -> RiverGeometryResponse:
        return build_river_geometry()

    @router.get(
        "/rain",
        response_model=RainHistoryResponse,
        responses={422: {"model": ApiErrorResponse}},
        summary="Daily Hamrin rainfall history, causal 17-day rolling sums, and flag availability",
    )
    def get_rain(
        session: DbSession,
        from_date: Annotated[date | None, Query(alias="from")] = None,
        to_date: Annotated[date | None, Query(alias="to")] = None,
    ) -> RainHistoryResponse:
        if from_date is not None and to_date is not None and from_date > to_date:
            raise ApiHttpError(
                status_code=422,
                error_code="INVALID_DATE_RANGE",
                detail="`from` date must be less than or equal to `to` date.",
                message_ar="تاريخ البداية يجب أن يكون أقدم من أو مساوياً لتاريخ النهاية.",
            )
        return compute_rain_history(
            session,
            from_date=from_date,
            to_date=to_date,
            today_utc=resolved_today_fn(),
        )

    @router.get(
        "/replay/april-2026",
        response_model=AprilReplayResponse,
        summary="Strictly causal day-by-day April 2026 event replay (PRD F10)",
    )
    def get_april_2026_replay(session: DbSession) -> AprilReplayResponse:
        return compute_april_2026_replay(session, cache=replay_cache)

    @router.get(
        "/eta",
        response_model=EtaResponse,
        summary="Approximate downstream travel-time table (hours-only default or expiry-filtered)",
    )
    def get_eta(
        reference_utc: Annotated[datetime | None, Query()] = None,
        as_of_date: Annotated[date | None, Query()] = None,
    ) -> EtaResponse:
        return serialize_eta_table(reference_utc=reference_utc, as_of_date=as_of_date)

    app.include_router(router)
    return app


app = create_app()
