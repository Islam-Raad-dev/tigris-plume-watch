"""Initial schema for Tigris Plume Watch (PRD P8).

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-26 17:15:00+00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial_schema"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "scene",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("acquired_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("platform", sa.String(length=32), nullable=False),
        sa.Column("cloud", sa.Float(), nullable=True),
        sa.Column("valid", sa.Boolean(), nullable=True),
        sa.Column("reject_reason", sa.String(length=255), nullable=True),
        sa.Column("orbit", sa.String(length=32), nullable=True),
        sa.Column("assets_json", sa.JSON(), nullable=True),
        sa.Column("cache_path", sa.String(length=512), nullable=True),
        sa.Column("ingested_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_scene"),
    )
    op.create_index("ix_scene_acquired_at", "scene", ["acquired_at"], unique=False)

    op.create_table(
        "feature",
        sa.Column("scene_id", sa.String(length=64), nullable=False),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("values", sa.JSON(), nullable=False),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["scene_id"],
            ["scene.id"],
            name="fk_feature_scene_id_scene",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("scene_id", "version", name="pk_feature"),
    )

    op.create_table(
        "label",
        sa.Column("scene_id", sa.String(length=64), nullable=False),
        sa.Column("pass", sa.Integer(), nullable=False),
        sa.Column("cls", sa.String(length=32), nullable=False),
        sa.Column("labeled_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["scene_id"],
            ["scene.id"],
            name="fk_label_scene_id_scene",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("scene_id", "pass", name="pk_label"),
    )

    op.create_table(
        "rain_day",
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("mm", sa.Float(), nullable=True),
        sa.Column("source", sa.String(length=64), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("date", name="pk_rain_day"),
    )

    op.create_table(
        "model_run",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("params", sa.JSON(), nullable=False),
        sa.Column("train_range", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_model_run"),
    )

    op.create_table(
        "assessment",
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("state", sa.String(length=32), nullable=False),
        sa.Column("scene_id", sa.String(length=64), nullable=True),
        sa.Column("model_run_id", sa.String(length=64), nullable=True),
        sa.Column("reasons", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["model_run_id"],
            ["model_run.id"],
            name="fk_assessment_model_run_id_model_run",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["scene_id"],
            ["scene.id"],
            name="fk_assessment_scene_id_scene",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("date", name="pk_assessment"),
    )

    op.create_table(
        "subscriber",
        sa.Column("chat_id", sa.String(length=64), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("chat_id", name="pk_subscriber"),
    )

    op.create_table(
        "alert",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("assessment_date", sa.Date(), nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["assessment_date"],
            ["assessment.date"],
            name="fk_alert_assessment_date_assessment",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_alert"),
        sa.UniqueConstraint("assessment_date", name="uq_alert_assessment_date"),
    )


def downgrade() -> None:
    op.drop_table("alert")
    op.drop_table("subscriber")
    op.drop_table("assessment")
    op.drop_table("model_run")
    op.drop_table("rain_day")
    op.drop_table("label")
    op.drop_table("feature")
    op.drop_index("ix_scene_acquired_at", table_name="scene")
    op.drop_table("scene")
