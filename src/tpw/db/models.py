"""SQLAlchemy ORM models for Tigris Plume Watch (PRD P8)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    LargeBinary,
    MetaData,
    String,
)
from sqlalchemy.engine import Dialect
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import TypeDecorator

NAMING_CONVENTION: dict[str, str] = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


def utc_now() -> datetime:
    """Return the current timezone-aware UTC timestamp."""
    return datetime.now(UTC)


class UTCDateTime(TypeDecorator[datetime]):
    """Store datetimes normalized to UTC and always return timezone-aware UTC."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)

    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)


class Base(DeclarativeBase):
    """Declarative base with deterministic constraint naming for Alembic."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class Scene(Base):
    """Sentinel-2 L2A scene catalog and quality screening record."""

    __tablename__ = "scene"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    acquired_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, index=True)
    platform: Mapped[str] = mapped_column(String(32), nullable=False)
    cloud: Mapped[float | None] = mapped_column(Float, nullable=True)
    valid: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    reject_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    orbit: Mapped[str | None] = mapped_column(String(32), nullable=True)
    assets_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    cache_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    ingested_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=utc_now)


class Feature(Base):
    """Versioned feature dictionary extracted per scene (PRD F3)."""

    __tablename__ = "feature"

    scene_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("scene.id", ondelete="CASCADE"),
        primary_key=True,
    )
    version: Mapped[str] = mapped_column(String(32), primary_key=True)
    values: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    computed_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=utc_now)


class Label(Base):
    """Visual labels per scene and pass number with provenance (PRD P5, P8, ADR-005)."""

    __tablename__ = "label"

    scene_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("scene.id", ondelete="CASCADE"),
        primary_key=True,
    )
    pass_num: Mapped[int] = mapped_column("pass", Integer, primary_key=True, default=1)
    cls: Mapped[str] = mapped_column(String(32), nullable=False)
    labeled_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    source: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="owner_manual",
        server_default="owner_manual",
    )
    notes: Mapped[str | None] = mapped_column(String(512), nullable=True)


class RainDay(Base):
    """Daily upstream Hamrin basin rainfall record (PRD P5 D2/D3, P8)."""

    __tablename__ = "rain_day"

    date: Mapped[date] = mapped_column(Date, primary_key=True)
    mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    source: Mapped[str] = mapped_column(String(64), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=utc_now)


class ModelRun(Base):
    """Versioned detector/model training metadata (PRD F5, P8)."""

    __tablename__ = "model_run"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    params: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    train_range: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=utc_now)


class Assessment(Base):
    """Daily risk state decision combining rain and satellite evidence (PRD F7, P8)."""

    __tablename__ = "assessment"

    date: Mapped[date] = mapped_column(Date, primary_key=True)
    state: Mapped[str] = mapped_column(String(32), nullable=False)
    scene_id: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("scene.id", ondelete="SET NULL"),
        nullable=True,
    )
    model_run_id: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("model_run.id", ondelete="SET NULL"),
        nullable=True,
    )
    reasons: Mapped[Any] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=utc_now)


class PrecomputedArtifact(Base):
    """Durable precomputed API JSON snapshots for low-CPU stateless hosts (ADR-018, T3.3)."""

    __tablename__ = "precomputed_artifact"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    model_run_id: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    computed_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=utc_now)


class PrecomputedPreview(Base):
    """Curated native 10 m preview PNGs persisted in DB across container restarts (ADR-018)."""

    __tablename__ = "precomputed_preview"

    scene_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("scene.id", ondelete="CASCADE"),
        primary_key=True,
    )
    png_bytes: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    width_px: Mapped[int] = mapped_column(Integer, nullable=False)
    height_px: Mapped[int] = mapped_column(Integer, nullable=False)
    resolution_m: Mapped[int] = mapped_column(Integer, nullable=False)
    bounds_wgs84: Mapped[list[float]] = mapped_column(JSON, nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    rendered_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=utc_now)


class JobRun(Base):
    """Operational audit log for scheduled and manual daily pipeline runs (PRD F12, T4.1)."""

    __tablename__ = "job_run"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    job_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    trigger: Mapped[str] = mapped_column(String(32), nullable=False)
    as_of_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    started_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, index=True)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    assessment_state: Mapped[str | None] = mapped_column(String(32), nullable=True)
    counts: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    error_reason: Mapped[str | None] = mapped_column(String(1024), nullable=True)
