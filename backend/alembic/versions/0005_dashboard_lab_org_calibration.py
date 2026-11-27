"""Add org_id, calibration_factor, and notes columns to lab_calibrations and alert_dispatches.

Revision ID: 0005_dashboard_lab_org_calibration
Revises: 0004_verification_lot_passports
Create Date: 2026-11-28 00:55:00.000000
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0005_dashboard_lab_org_calibration"
down_revision: str | None = "0004_verification_lot_passports"
branch_labels: tuple[str, ...] | None = None
depends_on: tuple[str, ...] | None = None


def upgrade() -> None:
    op.add_column(
        "lab_calibrations",
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "lab_calibrations",
        sa.Column("calibration_factor", sa.Float(), nullable=False, server_default="1.0"),
    )
    op.add_column(
        "lab_calibrations",
        sa.Column("notes", sa.String(length=280), nullable=True),
    )
    op.create_index(
        op.f("ix_lab_calibrations_org_id"),
        "lab_calibrations",
        ["org_id"],
        unique=False,
    )
    op.create_index(
        "ix_lab_calibrations_union_org_recorded",
        "lab_calibrations",
        ["union_id", "org_id", "recorded_at"],
        unique=False,
    )

    op.add_column(
        "alert_dispatches",
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_index(
        op.f("ix_alert_dispatches_org_id"),
        "alert_dispatches",
        ["org_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_alert_dispatches_org_id"), table_name="alert_dispatches")
    op.drop_column("alert_dispatches", "org_id")

    op.drop_index("ix_lab_calibrations_union_org_recorded", table_name="lab_calibrations")
    op.drop_index(op.f("ix_lab_calibrations_org_id"), table_name="lab_calibrations")
    op.drop_column("lab_calibrations", "notes")
    op.drop_column("lab_calibrations", "calibration_factor")
    op.drop_column("lab_calibrations", "org_id")
