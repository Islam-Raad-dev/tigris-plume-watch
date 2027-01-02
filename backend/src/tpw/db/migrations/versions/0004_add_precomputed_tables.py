"""Add precomputed_artifact and precomputed_preview tables for 0.1 CPU stateless hosting (ADR-018).

Revision ID: 0004_add_precomputed_tables
Revises: 0003_drop_telegram_tables
Create Date: 2026-12-28 02:30:00+00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_add_precomputed_tables"
down_revision: str | Sequence[str] | None = "0003_drop_telegram_tables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "precomputed_artifact",
        sa.Column("key", sa.String(length=64), nullable=False),
        sa.Column("fingerprint", sa.String(length=64), nullable=False),
        sa.Column("model_run_id", sa.String(length=64), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("key", name="pk_precomputed_artifact"),
    )

    op.create_table(
        "precomputed_preview",
        sa.Column("scene_id", sa.String(length=64), nullable=False),
        sa.Column("png_bytes", sa.LargeBinary(), nullable=False),
        sa.Column("width_px", sa.Integer(), nullable=False),
        sa.Column("height_px", sa.Integer(), nullable=False),
        sa.Column("resolution_m", sa.Integer(), nullable=False),
        sa.Column("bounds_wgs84", sa.JSON(), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("rendered_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["scene_id"],
            ["scene.id"],
            name="fk_precomputed_preview_scene_id_scene",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("scene_id", name="pk_precomputed_preview"),
    )


def downgrade() -> None:
    op.drop_table("precomputed_preview")
    op.drop_table("precomputed_artifact")
