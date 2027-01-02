"""Add job_run operational audit log table for daily pipeline automation (PRD F12, T4.1).

Revision ID: 0005_add_job_run_table
Revises: 0004_add_precomputed_tables
Create Date: 2027-01-01 19:00:00+00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_add_job_run_table"
down_revision: str | Sequence[str] | None = "0004_add_precomputed_tables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "job_run",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("job_name", sa.String(length=64), nullable=False),
        sa.Column("trigger", sa.String(length=32), nullable=False),
        sa.Column("as_of_date", sa.Date(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("assessment_state", sa.String(length=32), nullable=True),
        sa.Column("counts", sa.JSON(), nullable=False),
        sa.Column("error_reason", sa.String(length=1024), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_job_run"),
    )
    op.create_index("ix_job_run_job_name", "job_run", ["job_name"], unique=False)
    op.create_index("ix_job_run_as_of_date", "job_run", ["as_of_date"], unique=False)
    op.create_index("ix_job_run_started_at", "job_run", ["started_at"], unique=False)
    op.create_index("ix_job_run_status", "job_run", ["status"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_job_run_status", table_name="job_run")
    op.drop_index("ix_job_run_started_at", table_name="job_run")
    op.drop_index("ix_job_run_as_of_date", table_name="job_run")
    op.drop_index("ix_job_run_job_name", table_name="job_run")
    op.drop_table("job_run")
