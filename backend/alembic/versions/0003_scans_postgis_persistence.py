"""Add PostGIS village-snapped geometry, vision quality telemetry, and countdowns to feed_scans.

Revision ID: 0003_scans_postgis_persistence
Revises: 0002_auth_tenant_scoping
Create Date: 2026-11-27 19:50:00.000000
"""

from __future__ import annotations

import geoalchemy2
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0003_scans_postgis_persistence"
down_revision: str | None = "0002_auth_tenant_scoping"
branch_labels: tuple[str, ...] | None = None
depends_on: tuple[str, ...] | None = None


def upgrade() -> None:
    op.add_column(
        "feed_scans",
        sa.Column(
            "snapped_geom",
            geoalchemy2.types.Geometry(
                geometry_type="POINT",
                srid=4326,
                from_text="ST_GeomFromEWKT",
                name="geometry",
                spatial_index=False,
            ),
            nullable=True,
        ),
    )
    op.execute(
        """
        UPDATE feed_scans fs
        SET snapped_geom = du.centroid_geom
        FROM dairy_unions du
        WHERE fs.union_id = du.union_id AND fs.snapped_geom IS NULL
        """
    )
    op.alter_column("feed_scans", "snapped_geom", nullable=False)
    op.create_index(
        "idx_feed_scans_snapped_geom",
        "feed_scans",
        ["snapped_geom"],
        unique=False,
        postgresql_using="gist",
    )

    op.add_column(
        "feed_scans",
        sa.Column(
            "vision_status",
            sa.String(length=16),
            nullable=False,
            server_default="OK",
        ),
    )
    op.add_column(
        "feed_scans",
        sa.Column(
            "quality_passed",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
    )
    op.add_column("feed_scans", sa.Column("rejection_reason", sa.String(length=32), nullable=True))
    op.add_column("feed_scans", sa.Column("laplacian_variance", sa.Float(), nullable=True))
    op.add_column("feed_scans", sa.Column("mean_luminance", sa.Float(), nullable=True))
    op.add_column("feed_scans", sa.Column("damaged_kernel_count", sa.Integer(), nullable=True))
    op.add_column("feed_scans", sa.Column("total_kernel_count", sa.Integer(), nullable=True))
    op.add_column("feed_scans", sa.Column("vision_confidence_score", sa.Float(), nullable=True))
    op.add_column("feed_scans", sa.Column("risk_score", sa.Float(), nullable=True))
    op.add_column("feed_scans", sa.Column("days_to_high_risk", sa.Integer(), nullable=True))
    op.add_column("feed_scans", sa.Column("opt_in_photo_b64", sa.Text(), nullable=True))
    op.add_column(
        "feed_scans",
        sa.Column("kinetics_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("feed_scans", "kinetics_snapshot")
    op.drop_column("feed_scans", "opt_in_photo_b64")
    op.drop_column("feed_scans", "days_to_high_risk")
    op.drop_column("feed_scans", "risk_score")
    op.drop_column("feed_scans", "vision_confidence_score")
    op.drop_column("feed_scans", "total_kernel_count")
    op.drop_column("feed_scans", "damaged_kernel_count")
    op.drop_column("feed_scans", "mean_luminance")
    op.drop_column("feed_scans", "laplacian_variance")
    op.drop_column("feed_scans", "rejection_reason")
    op.drop_column("feed_scans", "quality_passed")
    op.drop_column("feed_scans", "vision_status")
    op.drop_index("idx_feed_scans_snapped_geom", table_name="feed_scans")
    op.drop_column("feed_scans", "snapped_geom")
