"""Add label provenance source and notes columns (ADR-005 / T1.6).

Revision ID: 0002_add_label_source
Revises: 0001_initial_schema
Create Date: 2026-12-26 21:45:00+00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_add_label_source"
down_revision: str | Sequence[str] | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("label") as batch_op:
        batch_op.add_column(
            sa.Column(
                "source",
                sa.String(length=64),
                nullable=False,
                server_default="owner_manual",
            )
        )
        batch_op.add_column(sa.Column("notes", sa.String(length=512), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("label") as batch_op:
        batch_op.drop_column("notes")
        batch_op.drop_column("source")
