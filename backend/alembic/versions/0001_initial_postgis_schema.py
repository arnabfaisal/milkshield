"""Initial PostGIS schema for MilkShield (dairy unions, scans, weather, lab, alerts, passports).

Revision ID: 0001_initial_postgis
Revises:
Create Date: 2026-11-26 21:42:00.000000
"""

from __future__ import annotations

import geoalchemy2
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0001_initial_postgis"
down_revision: str | None = None
branch_labels: tuple[str, ...] | None = None
depends_on: tuple[str, ...] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    op.alter_column(
        "alembic_version",
        "version_num",
        existing_type=sa.String(length=32),
        type_=sa.String(length=128),
        existing_nullable=False,
    )

    op.create_table(
        "dairy_unions",
        sa.Column("union_id", sa.String(length=64), nullable=False),
        sa.Column("name_en", sa.String(length=120), nullable=False),
        sa.Column("district", sa.String(length=120), nullable=False),
        sa.Column("smallholder_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "centroid_geom",
            geoalchemy2.types.Geometry(
                geometry_type="POINT",
                srid=4326,
                from_text="ST_GeomFromEWKT",
                name="geometry",
                spatial_index=False,
            ),
            nullable=False,
        ),
        sa.Column("calibration_factor", sa.Float(), nullable=False, server_default="1.0"),
        sa.PrimaryKeyConstraint("union_id"),
    )
    op.create_index(
        "idx_dairy_unions_centroid_geom",
        "dairy_unions",
        ["centroid_geom"],
        unique=False,
        postgresql_using="gist",
    )

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("identifier", sa.String(length=160), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("union_id", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["union_id"], ["dairy_unions.union_id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("identifier"),
    )
    op.create_index(op.f("ix_users_identifier"), "users", ["identifier"], unique=True)
    op.create_index(op.f("ix_users_role"), "users", ["role"], unique=False)

    op.create_table(
        "weather_cache",
        sa.Column("union_id", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("hourly_series", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("mean_temp_c", sa.Float(), nullable=True),
        sa.Column("mean_rh_pct", sa.Float(), nullable=True),
        sa.Column("fetched_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["union_id"], ["dairy_unions.union_id"]),
        sa.PrimaryKeyConstraint("union_id"),
    )

    op.create_table(
        "feed_scans",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("client_scan_uuid", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("device_client_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("union_id", sa.String(length=64), nullable=False),
        sa.Column("risk_date", sa.Date(), nullable=False),
        sa.Column("feed_type", sa.String(length=32), nullable=False),
        sa.Column("damaged_kernel_pct", sa.Float(), nullable=False),
        sa.Column("days_stored", sa.Integer(), nullable=False),
        sa.Column("intervention", sa.String(length=32), nullable=False),
        sa.Column("projected_afm1_ng_l", sa.Float(), nullable=True),
        sa.Column("risk_tier", sa.String(length=16), nullable=False),
        sa.Column("advisory_script_id", sa.String(length=32), nullable=False),
        sa.Column("share_photo_opt_in", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["union_id"], ["dairy_unions.union_id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("client_scan_uuid"),
    )
    op.create_index(op.f("ix_feed_scans_client_scan_uuid"), "feed_scans", ["client_scan_uuid"], unique=True)
    op.create_index(op.f("ix_feed_scans_device_client_id"), "feed_scans", ["device_client_id"], unique=False)
    op.create_index("ix_feed_scans_union_risk_date", "feed_scans", ["union_id", "risk_date"], unique=False)

    op.create_table(
        "lab_calibrations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("union_id", sa.String(length=64), nullable=False),
        sa.Column("recorded_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("assay_type", sa.String(length=32), nullable=False),
        sa.Column("measured_afm1_ng_l", sa.Float(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["recorded_by"], ["users.id"]),
        sa.ForeignKeyConstraint(["union_id"], ["dairy_unions.union_id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_lab_calibrations_union_id"), "lab_calibrations", ["union_id"], unique=False)

    op.create_table(
        "alert_dispatches",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("union_id", sa.String(length=64), nullable=False),
        sa.Column("dispatched_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("script_id", sa.String(length=32), nullable=False),
        sa.Column("recipients_count", sa.Integer(), nullable=False),
        sa.Column("dispatched_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["dispatched_by"], ["users.id"]),
        sa.ForeignKeyConstraint(["union_id"], ["dairy_unions.union_id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_alert_dispatches_union_id"), "alert_dispatches", ["union_id"], unique=False)

    op.create_table(
        "lot_passports",
        sa.Column("lot_id", sa.String(length=64), nullable=False),
        sa.Column("union_id", sa.String(length=64), nullable=False),
        sa.Column("submitted_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("phash_hex", sa.String(length=32), nullable=False),
        sa.Column("verdict_tier", sa.String(length=16), nullable=False),
        sa.Column("damage_pct", sa.Float(), nullable=False),
        sa.Column("attestation_mode", sa.String(length=32), nullable=False),
        sa.Column("canonical_payload_json", sa.Text(), nullable=False),
        sa.Column("ed25519_signature_b64", sa.Text(), nullable=False),
        sa.Column("ledger_digest_sha256", sa.String(length=64), nullable=False),
        sa.Column("prev_ledger_digest_sha256", sa.String(length=64), nullable=False),
        sa.Column("issued_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["submitted_by"], ["users.id"]),
        sa.ForeignKeyConstraint(["union_id"], ["dairy_unions.union_id"]),
        sa.PrimaryKeyConstraint("lot_id"),
    )
    op.create_index(op.f("ix_lot_passports_phash_hex"), "lot_passports", ["phash_hex"], unique=False)
    op.create_index(op.f("ix_lot_passports_union_id"), "lot_passports", ["union_id"], unique=False)

    op.create_table(
        "security_audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("lot_id", sa.String(length=64), nullable=False),
        sa.Column("event_type", sa.String(length=32), nullable=False),
        sa.Column("hamming_distance", sa.Integer(), nullable=True),
        sa.Column("detail", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["lot_id"], ["lot_passports.lot_id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_security_audit_logs_lot_id"), "security_audit_logs", ["lot_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_security_audit_logs_lot_id"), table_name="security_audit_logs")
    op.drop_table("security_audit_logs")
    op.drop_index(op.f("ix_lot_passports_union_id"), table_name="lot_passports")
    op.drop_index(op.f("ix_lot_passports_phash_hex"), table_name="lot_passports")
    op.drop_table("lot_passports")
    op.drop_index(op.f("ix_alert_dispatches_union_id"), table_name="alert_dispatches")
    op.drop_table("alert_dispatches")
    op.drop_index(op.f("ix_lab_calibrations_union_id"), table_name="lab_calibrations")
    op.drop_table("lab_calibrations")
    op.drop_index("ix_feed_scans_union_risk_date", table_name="feed_scans")
    op.drop_index(op.f("ix_feed_scans_device_client_id"), table_name="feed_scans")
    op.drop_index(op.f("ix_feed_scans_client_scan_uuid"), table_name="feed_scans")
    op.drop_table("feed_scans")
    op.drop_table("weather_cache")
    op.drop_index(op.f("ix_users_role"), table_name="users")
    op.drop_index(op.f("ix_users_identifier"), table_name="users")
    op.drop_table("users")
    op.drop_index("idx_dairy_unions_centroid_geom", table_name="dairy_unions", postgresql_using="gist")
    op.drop_table("dairy_unions")
    op.alter_column(
        "alembic_version",
        "version_num",
        existing_type=sa.String(length=128),
        type_=sa.String(length=32),
        existing_nullable=False,
    )
