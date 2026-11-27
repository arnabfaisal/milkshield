"""Add feed_mill_id, snapped_geom PostGIS geometry, and captured_at_utc to lot_passports.

Revision ID: 0004_verification_lot_passports
Revises: 0003_scans_postgis_persistence
Create Date: 2026-11-28 00:45:00.000000
"""

from __future__ import annotations

import geoalchemy2
import sqlalchemy as sa

from alembic import op

revision: str = "0004_verification_lot_passports"
down_revision: str | None = "0003_scans_postgis_persistence"
branch_labels: tuple[str, ...] | None = None
depends_on: tuple[str, ...] | None = None


def upgrade() -> None:
    op.add_column(
        "lot_passports",
        sa.Column(
            "feed_mill_id",
            sa.String(length=64),
            nullable=False,
            server_default="unknown-mill",
        ),
    )
    op.add_column(
        "lot_passports",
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
        UPDATE lot_passports lp
        SET snapped_geom = du.centroid_geom
        FROM dairy_unions du
        WHERE lp.union_id = du.union_id AND lp.snapped_geom IS NULL
        """
    )
    op.alter_column("lot_passports", "snapped_geom", nullable=False)
    op.create_index(
        "idx_lot_passports_snapped_geom",
        "lot_passports",
        ["snapped_geom"],
        unique=False,
        postgresql_using="gist",
    )
    op.add_column(
        "lot_passports",
        sa.Column("captured_at_utc", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("lot_passports", "captured_at_utc")
    op.drop_index("idx_lot_passports_snapped_geom", table_name="lot_passports")
    op.drop_column("lot_passports", "snapped_geom")
    op.drop_column("lot_passports", "feed_mill_id")
