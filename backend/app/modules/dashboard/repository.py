"""PostgreSQL + PostGIS repository boundary for village-level dashboard analytics."""

from __future__ import annotations

import logging
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Protocol, cast
from uuid import UUID, uuid4

from sqlalchemy import case, func, or_, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.db.base import Base, import_all_models
from app.db.seed_unions import BANGLADESH_DAIRY_UNIONS
from app.modules.advisory.schemas import ScriptId
from app.modules.dashboard.models import AlertDispatch, LabCalibration
from app.modules.dashboard.schemas import (
    AlertDispatchEntry,
    AlertDispatchPersistenceInput,
    LabCalibrationPersistenceInput,
    LabCalibrationRecord,
    UnionAggregateRow,
    UnionMetadata,
)
from app.modules.kinetics.schemas import AssayType

logger = logging.getLogger(__name__)


class DashboardRepositoryProtocol(Protocol):
    """Typed persistence & PostGIS aggregation boundary for dashboard analytics."""

    async def get_union_aggregates(
        self, union_ids: set[str] | None
    ) -> list[UnionAggregateRow]: ...

    async def get_union_metadata(self, union_id: str) -> UnionMetadata | None: ...

    async def list_unions_metadata(
        self, union_ids: Sequence[str]
    ) -> list[UnionMetadata]: ...

    async def create_lab_calibration(
        self,
        record: LabCalibrationPersistenceInput,
        *,
        update_union_baseline: bool = False,
    ) -> LabCalibrationRecord: ...

    async def get_lab_calibration_by_id(
        self,
        record_id: UUID,
        *,
        union_id: str,
        union_ids: set[str] | None,
        org_id: UUID | None,
        filter_by_org: bool,
    ) -> LabCalibrationRecord | None: ...

    async def list_lab_calibrations(
        self,
        *,
        union_ids: set[str] | None,
        org_id: UUID | None,
        filter_by_org: bool,
        target_union_id: str | None = None,
    ) -> list[LabCalibrationRecord]: ...

    async def get_latest_lab_calibrations(
        self,
        *,
        union_ids: set[str] | None,
        org_id: UUID | None,
        filter_by_org: bool,
    ) -> dict[str, LabCalibrationRecord]: ...

    async def create_alert_dispatches(
        self, items: Sequence[AlertDispatchPersistenceInput]
    ) -> list[AlertDispatchEntry]: ...

    async def list_alert_dispatches(
        self,
        *,
        union_ids: set[str] | None,
        org_id: UUID | None,
        filter_by_org: bool,
        target_union_id: str | None = None,
    ) -> list[AlertDispatchEntry]: ...


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _lab_orm_to_record(row: LabCalibration) -> LabCalibrationRecord:
    return LabCalibrationRecord(
        record_id=row.id,
        union_id=row.union_id,
        org_id=row.org_id,
        recorded_by=row.recorded_by,
        assay_type=cast(AssayType, row.assay_type),
        measured_afm1_ng_l=float(row.measured_afm1_ng_l),
        calibration_factor=float(row.calibration_factor),
        notes=row.notes,
        recorded_at_utc=_ensure_utc(row.recorded_at),
    )


def _alert_orm_to_entry(
    row: AlertDispatch,
    *,
    bangla_text: str = "",
    audio_asset_path: str = "",
) -> AlertDispatchEntry:
    return AlertDispatchEntry(
        dispatch_id=row.id,
        union_id=row.union_id,
        org_id=row.org_id,
        dispatched_by=row.dispatched_by,
        script_id=cast(ScriptId, row.script_id),
        recipients_count=int(row.recipients_count),
        bangla_text=bangla_text,
        audio_asset_path=audio_asset_path,
        dispatched_at_utc=_ensure_utc(row.dispatched_at),
    )


class InMemoryDashboardRepository:
    """Deterministic in-memory dashboard store for unit tests and offline dev fallback."""

    def __init__(self) -> None:
        self._unions: dict[str, UnionMetadata] = {}
        self._scans: list[tuple[str, float, float | None]] = []
        self._weather: dict[str, tuple[float, float]] = {}
        self._lab_records: list[LabCalibrationRecord] = []
        self._alert_dispatches: list[AlertDispatchEntry] = []
        self.reset()

    def reset(self) -> None:
        """Reset all in-memory dashboard records and restore seeded union metadata."""
        self._unions = {
            u.union_id: UnionMetadata(
                union_id=u.union_id,
                name_en=u.name_en,
                district=u.district,
                smallholder_count=u.smallholder_count,
                latitude=u.latitude,
                longitude=u.longitude,
                calibration_factor=u.calibration_factor,
            )
            for u in BANGLADESH_DAIRY_UNIONS
        }
        self._scans.clear()
        self._weather.clear()
        self._lab_records.clear()
        self._alert_dispatches.clear()

    def record_synthetic_scan(
        self,
        *,
        union_id: str,
        damaged_kernel_pct: float,
        projected_afm1_ng_l: float | None,
    ) -> None:
        """Register a synthetic scan aggregate input for isolated unit testing."""
        self._scans.append((union_id, damaged_kernel_pct, projected_afm1_ng_l))

    def set_weather_snapshot(
        self,
        *,
        union_id: str,
        mean_temp_c: float,
        mean_rh_pct: float,
    ) -> None:
        """Register union climate averages for isolated unit testing."""
        self._weather[union_id] = (mean_temp_c, mean_rh_pct)

    async def get_union_aggregates(
        self, union_ids: set[str] | None
    ) -> list[UnionAggregateRow]:
        if union_ids is not None and not union_ids:
            return []

        rows: list[UnionAggregateRow] = []
        for uid in sorted(self._unions):
            if union_ids is not None and uid not in union_ids:
                continue
            meta = self._unions[uid]
            union_scans = [s for s in self._scans if s[0] == uid]
            valid_scans = [s for s in union_scans if s[2] is not None]
            avg_dmg = (
                sum(s[1] for s in valid_scans) / len(valid_scans)
                if valid_scans
                else None
            )
            avg_afm1 = (
                sum(float(s[2]) for s in valid_scans if s[2] is not None) / len(valid_scans)
                if valid_scans
                else None
            )
            wx = self._weather.get(uid)
            rows.append(
                UnionAggregateRow(
                    union_id=meta.union_id,
                    name_en=meta.name_en,
                    district=meta.district,
                    smallholder_count=meta.smallholder_count,
                    latitude=meta.latitude,
                    longitude=meta.longitude,
                    union_calibration_factor=meta.calibration_factor,
                    total_scan_count=len(union_scans),
                    valid_scan_count=len(valid_scans),
                    avg_damage_pct=avg_dmg,
                    avg_projected_afm1_ng_l=avg_afm1,
                    cached_temp_c=wx[0] if wx is not None else None,
                    cached_rh_pct=wx[1] if wx is not None else None,
                )
            )
        return rows

    async def get_union_metadata(self, union_id: str) -> UnionMetadata | None:
        return self._unions.get(union_id)

    async def list_unions_metadata(
        self, union_ids: Sequence[str]
    ) -> list[UnionMetadata]:
        return [self._unions[uid] for uid in union_ids if uid in self._unions]

    async def create_lab_calibration(
        self,
        record: LabCalibrationPersistenceInput,
        *,
        update_union_baseline: bool = False,
    ) -> LabCalibrationRecord:
        persisted = LabCalibrationRecord(
            record_id=uuid4(),
            union_id=record.union_id,
            org_id=record.org_id,
            recorded_by=record.recorded_by,
            assay_type=record.assay_type,
            measured_afm1_ng_l=record.measured_afm1_ng_l,
            calibration_factor=record.calibration_factor,
            notes=record.notes,
            recorded_at_utc=_ensure_utc(record.recorded_at_utc),
        )
        self._lab_records.append(persisted)
        if update_union_baseline and record.union_id in self._unions:
            existing_meta = self._unions[record.union_id]
            self._unions[record.union_id] = existing_meta.model_copy(
                update={"calibration_factor": record.calibration_factor}
            )
        return persisted

    async def get_lab_calibration_by_id(
            self,
            record_id: UUID,
            *,
            union_id: str,
            union_ids: set[str] | None,
            org_id: UUID | None,
            filter_by_org: bool,
    ) -> LabCalibrationRecord | None:
            if union_ids is not None and union_id not in union_ids:
                return None

            for record in self._lab_records:
                if record.record_id != record_id or record.union_id != union_id:
                    continue
                if filter_by_org and record.org_id != org_id:
                    continue
                return record
            return None

    async def list_lab_calibrations(
        self,
        *,
        union_ids: set[str] | None,
        org_id: UUID | None,
        filter_by_org: bool,
        target_union_id: str | None = None,
    ) -> list[LabCalibrationRecord]:
        if union_ids is not None and not union_ids:
            return []

        matched: list[LabCalibrationRecord] = []
        for rec in reversed(self._lab_records):
            if target_union_id is not None and rec.union_id != target_union_id:
                continue
            if union_ids is not None and rec.union_id not in union_ids:
                continue
            if filter_by_org and rec.org_id != org_id:
                continue
            matched.append(rec)
        return matched

    async def get_latest_lab_calibrations(
        self,
        *,
        union_ids: set[str] | None,
        org_id: UUID | None,
        filter_by_org: bool,
    ) -> dict[str, LabCalibrationRecord]:
        records = await self.list_lab_calibrations(
            union_ids=union_ids,
            org_id=org_id,
            filter_by_org=filter_by_org,
        )
        latest: dict[str, LabCalibrationRecord] = {}
        for rec in records:
            if rec.union_id not in latest:
                latest[rec.union_id] = rec
        return latest

    async def create_alert_dispatches(
        self, items: Sequence[AlertDispatchPersistenceInput]
    ) -> list[AlertDispatchEntry]:
        created: list[AlertDispatchEntry] = []
        for item in items:
            entry = AlertDispatchEntry(
                dispatch_id=uuid4(),
                union_id=item.union_id,
                org_id=item.org_id,
                dispatched_by=item.dispatched_by,
                script_id=item.script_id,
                recipients_count=item.recipients_count,
                dispatched_at_utc=_ensure_utc(item.dispatched_at_utc),
            )
            self._alert_dispatches.append(entry)
            created.append(entry)
        return created

    async def list_alert_dispatches(
        self,
        *,
        union_ids: set[str] | None,
        org_id: UUID | None,
        filter_by_org: bool,
        target_union_id: str | None = None,
    ) -> list[AlertDispatchEntry]:
        if union_ids is not None and not union_ids:
            return []

        matched: list[AlertDispatchEntry] = []
        for entry in reversed(self._alert_dispatches):
            if target_union_id is not None and entry.union_id != target_union_id:
                continue
            if union_ids is not None and entry.union_id not in union_ids:
                continue
            if filter_by_org and entry.org_id != org_id:
                continue
            matched.append(entry)
        return matched


class PostgresDashboardRepository:
    """Async SQLAlchemy 2.0 + GeoAlchemy2 PostGIS repository for village-only analytics."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession] | None = None,
        *,
        fallback_store: InMemoryDashboardRepository | None = None,
    ) -> None:
        import_all_models()
        self._session_factory = session_factory or get_session_factory()
        self._fallback_store = fallback_store or InMemoryDashboardRepository()

    @property
    def fallback_store(self) -> InMemoryDashboardRepository:
        return self._fallback_store

    def reset_fallback(self) -> None:
        self._fallback_store.reset()

    def _allow_dev_fallback(self) -> bool:
        settings = get_settings()
        return (
            settings.use_mock_services
            and settings.environment.lower() in {"development", "test", "local"}
        )

    async def get_union_aggregates(
        self, union_ids: set[str] | None
    ) -> list[UnionAggregateRow]:
        if union_ids is not None and not union_ids:
            return []

        try:
            async with self._session_factory() as session:
                du = Base.metadata.tables["dairy_unions"]
                fs = Base.metadata.tables["feed_scans"]
                wc = Base.metadata.tables["weather_cache"]

                # Aggregate strictly by union centroid via PostGIS ST_Collect/ST_Centroid;
                # zero device_client_id, raw GPS, or photo columns ever leave SQL.
                aggregated_geom = func.coalesce(
                    func.ST_Centroid(func.ST_Collect(fs.c.snapped_geom)),
                    du.c.centroid_geom,
                )
                stmt = (
                    select(
                        du.c.union_id,
                        du.c.name_en,
                        du.c.district,
                        du.c.smallholder_count,
                        du.c.calibration_factor,
                        func.ST_Y(aggregated_geom).label("latitude"),
                        func.ST_X(aggregated_geom).label("longitude"),
                        func.count(fs.c.id).label("total_scan_count"),
                        func.count(fs.c.projected_afm1_ng_l).label("valid_scan_count"),
                        func.avg(
                            case(
                                (
                                    fs.c.projected_afm1_ng_l.is_not(None),
                                    fs.c.damaged_kernel_pct,
                                ),
                                else_=None,
                            )
                        ).label("avg_damage_pct"),
                        func.avg(fs.c.projected_afm1_ng_l).label(
                            "avg_projected_afm1_ng_l"
                        ),
                        wc.c.mean_temp_c,
                        wc.c.mean_rh_pct,
                    )
                    .select_from(
                        du.outerjoin(fs, fs.c.union_id == du.c.union_id).outerjoin(
                            wc, wc.c.union_id == du.c.union_id
                        )
                    )
                    .group_by(
                        du.c.union_id,
                        du.c.name_en,
                        du.c.district,
                        du.c.smallholder_count,
                        du.c.centroid_geom,
                        du.c.calibration_factor,
                        wc.c.mean_temp_c,
                        wc.c.mean_rh_pct,
                    )
                    # District areas (dist_*) have no demo baseline, so they appear only
                    # once real farmer scans exist; nothing is shown for an empty district.
                    .having(
                        or_(
                            ~du.c.union_id.like(r"dist\_%", escape="\\"),
                            func.count(fs.c.id) > 0,
                        )
                    )
                    .order_by(du.c.union_id.asc())
                )
                if union_ids is not None:
                    stmt = stmt.where(du.c.union_id.in_(sorted(union_ids)))

                rows = (await session.execute(stmt)).all()
                return [
                    UnionAggregateRow(
                        union_id=str(row.union_id),
                        name_en=str(row.name_en),
                        district=str(row.district),
                        smallholder_count=int(row.smallholder_count),
                        latitude=float(row.latitude),
                        longitude=float(row.longitude),
                        union_calibration_factor=float(row.calibration_factor),
                        total_scan_count=int(row.total_scan_count or 0),
                        valid_scan_count=int(row.valid_scan_count or 0),
                        avg_damage_pct=(
                            float(row.avg_damage_pct)
                            if row.avg_damage_pct is not None
                            else None
                        ),
                        avg_projected_afm1_ng_l=(
                            float(row.avg_projected_afm1_ng_l)
                            if row.avg_projected_afm1_ng_l is not None
                            else None
                        ),
                        cached_temp_c=(
                            float(row.mean_temp_c)
                            if row.mean_temp_c is not None
                            else None
                        ),
                        cached_rh_pct=(
                            float(row.mean_rh_pct)
                            if row.mean_rh_pct is not None
                            else None
                        ),
                    )
                    for row in rows
                ]
        except (SQLAlchemyError, OSError) as exc:
            if not self._allow_dev_fallback():
                raise
            logger.warning(
                "PostgreSQL dashboard aggregation failed (%s); using dev/test fallback store",
                exc,
            )
            return await self._fallback_store.get_union_aggregates(union_ids)

    async def get_union_metadata(self, union_id: str) -> UnionMetadata | None:
        try:
            async with self._session_factory() as session:
                du = Base.metadata.tables["dairy_unions"]
                stmt = select(
                    du.c.union_id,
                    du.c.name_en,
                    du.c.district,
                    du.c.smallholder_count,
                    du.c.calibration_factor,
                    func.ST_Y(du.c.centroid_geom).label("latitude"),
                    func.ST_X(du.c.centroid_geom).label("longitude"),
                ).where(du.c.union_id == union_id)
                row = (await session.execute(stmt)).first()
                if row is None:
                    return None
                return UnionMetadata(
                    union_id=str(row.union_id),
                    name_en=str(row.name_en),
                    district=str(row.district),
                    smallholder_count=int(row.smallholder_count),
                    latitude=float(row.latitude),
                    longitude=float(row.longitude),
                    calibration_factor=float(row.calibration_factor),
                )
        except (SQLAlchemyError, OSError) as exc:
            if not self._allow_dev_fallback():
                raise
            logger.warning(
                "PostgreSQL union lookup failed for %s (%s); using dev/test fallback store",
                union_id,
                exc,
            )
            return await self._fallback_store.get_union_metadata(union_id)

    async def list_unions_metadata(
        self, union_ids: Sequence[str]
    ) -> list[UnionMetadata]:
        if not union_ids:
            return []
        try:
            async with self._session_factory() as session:
                du = Base.metadata.tables["dairy_unions"]
                stmt = select(
                    du.c.union_id,
                    du.c.name_en,
                    du.c.district,
                    du.c.smallholder_count,
                    du.c.calibration_factor,
                    func.ST_Y(du.c.centroid_geom).label("latitude"),
                    func.ST_X(du.c.centroid_geom).label("longitude"),
                ).where(du.c.union_id.in_(list(union_ids)))
                rows = (await session.execute(stmt)).all()
                return [
                    UnionMetadata(
                        union_id=str(row.union_id),
                        name_en=str(row.name_en),
                        district=str(row.district),
                        smallholder_count=int(row.smallholder_count),
                        latitude=float(row.latitude),
                        longitude=float(row.longitude),
                        calibration_factor=float(row.calibration_factor),
                    )
                    for row in rows
                ]
        except (SQLAlchemyError, OSError) as exc:
            if not self._allow_dev_fallback():
                raise
            logger.warning(
                "PostgreSQL union batch lookup failed (%s); using dev/test fallback store",
                exc,
            )
            return await self._fallback_store.list_unions_metadata(union_ids)

    async def create_lab_calibration(
        self,
        record: LabCalibrationPersistenceInput,
        *,
        update_union_baseline: bool = False,
    ) -> LabCalibrationRecord:
        try:
            async with self._session_factory() as session:
                orm_row = LabCalibration(
                    id=uuid4(),
                    union_id=record.union_id,
                    org_id=record.org_id,
                    recorded_by=record.recorded_by,
                    assay_type=record.assay_type,
                    measured_afm1_ng_l=record.measured_afm1_ng_l,
                    calibration_factor=record.calibration_factor,
                    notes=record.notes,
                    recorded_at=_ensure_utc(record.recorded_at_utc),
                )
                session.add(orm_row)
                if update_union_baseline:
                    du = Base.metadata.tables["dairy_unions"]
                    await session.execute(
                        update(du)
                        .where(du.c.union_id == record.union_id)
                        .values(calibration_factor=record.calibration_factor)
                    )
                await session.commit()
                return _lab_orm_to_record(orm_row)
        except (SQLAlchemyError, OSError) as exc:
            if not self._allow_dev_fallback():
                raise
            logger.warning(
                "PostgreSQL lab calibration insert failed for %s (%s); using dev/test fallback store",
                record.union_id,
                exc,
            )
            return await self._fallback_store.create_lab_calibration(
                record,
                update_union_baseline=update_union_baseline,
            )

    async def get_lab_calibration_by_id(
        self,
        record_id: UUID,
        *,
        union_id: str,
        union_ids: set[str] | None,
        org_id: UUID | None,
        filter_by_org: bool,
    ) -> LabCalibrationRecord | None:
        if union_ids is not None and union_id not in union_ids:
            return None

        try:
            async with self._session_factory() as session:
                stmt = select(LabCalibration).where(
                    LabCalibration.id == record_id,
                    LabCalibration.union_id == union_id,
                )
                if filter_by_org:
                    if org_id is None:
                        stmt = stmt.where(LabCalibration.org_id.is_(None))
                    else:
                        stmt = stmt.where(LabCalibration.org_id == org_id)

                records = list((await session.scalars(stmt)).all())
                if not records:
                    return None
                return _lab_orm_to_record(records[0])
        except (SQLAlchemyError, OSError) as exc:
            if not self._allow_dev_fallback():
                raise
            logger.warning(
                "PostgreSQL lab calibration lookup failed for %s (%s); using dev/test fallback store",
                record_id,
                exc,
            )
            return await self._fallback_store.get_lab_calibration_by_id(
                record_id,
                union_id=union_id,
                union_ids=union_ids,
                org_id=org_id,
                filter_by_org=filter_by_org,
            )

    async def list_lab_calibrations(
        self,
        *,
        union_ids: set[str] | None,
        org_id: UUID | None,
        filter_by_org: bool,
        target_union_id: str | None = None,
    ) -> list[LabCalibrationRecord]:
        if union_ids is not None and not union_ids:
            return []

        try:
            async with self._session_factory() as session:
                stmt = select(LabCalibration).order_by(
                    LabCalibration.recorded_at.desc()
                )
                if target_union_id is not None:
                    stmt = stmt.where(LabCalibration.union_id == target_union_id)
                if union_ids is not None:
                    stmt = stmt.where(LabCalibration.union_id.in_(sorted(union_ids)))
                if filter_by_org:
                    if org_id is None:
                        stmt = stmt.where(LabCalibration.org_id.is_(None))
                    else:
                        stmt = stmt.where(LabCalibration.org_id == org_id)

                rows = list((await session.scalars(stmt)).all())
                return [_lab_orm_to_record(row) for row in rows]
        except (SQLAlchemyError, OSError) as exc:
            if not self._allow_dev_fallback():
                raise
            logger.warning(
                "PostgreSQL lab calibration listing failed (%s); using dev/test fallback store",
                exc,
            )
            return await self._fallback_store.list_lab_calibrations(
                union_ids=union_ids,
                org_id=org_id,
                filter_by_org=filter_by_org,
                target_union_id=target_union_id,
            )

    async def get_latest_lab_calibrations(
        self,
        *,
        union_ids: set[str] | None,
        org_id: UUID | None,
        filter_by_org: bool,
    ) -> dict[str, LabCalibrationRecord]:
        records = await self.list_lab_calibrations(
            union_ids=union_ids,
            org_id=org_id,
            filter_by_org=filter_by_org,
        )
        latest: dict[str, LabCalibrationRecord] = {}
        for rec in records:
            if rec.union_id not in latest:
                latest[rec.union_id] = rec
        return latest

    async def create_alert_dispatches(
        self, items: Sequence[AlertDispatchPersistenceInput]
    ) -> list[AlertDispatchEntry]:
        if not items:
            return []
        try:
            async with self._session_factory() as session:
                orm_rows = [
                    AlertDispatch(
                        id=uuid4(),
                        union_id=item.union_id,
                        org_id=item.org_id,
                        dispatched_by=item.dispatched_by,
                        script_id=item.script_id,
                        recipients_count=item.recipients_count,
                        dispatched_at=_ensure_utc(item.dispatched_at_utc),
                    )
                    for item in items
                ]
                session.add_all(orm_rows)
                await session.commit()
                return [_alert_orm_to_entry(row) for row in orm_rows]
        except (SQLAlchemyError, OSError) as exc:
            if not self._allow_dev_fallback():
                raise
            logger.warning(
                "PostgreSQL alert dispatch insert failed (%s); using dev/test fallback store",
                exc,
            )
            return await self._fallback_store.create_alert_dispatches(items)

    async def list_alert_dispatches(
        self,
        *,
        union_ids: set[str] | None,
        org_id: UUID | None,
        filter_by_org: bool,
        target_union_id: str | None = None,
    ) -> list[AlertDispatchEntry]:
        if union_ids is not None and not union_ids:
            return []

        try:
            async with self._session_factory() as session:
                stmt = select(AlertDispatch).order_by(
                    AlertDispatch.dispatched_at.desc()
                )
                if target_union_id is not None:
                    stmt = stmt.where(AlertDispatch.union_id == target_union_id)
                if union_ids is not None:
                    stmt = stmt.where(AlertDispatch.union_id.in_(sorted(union_ids)))
                if filter_by_org:
                    if org_id is None:
                        stmt = stmt.where(AlertDispatch.org_id.is_(None))
                    else:
                        stmt = stmt.where(AlertDispatch.org_id == org_id)

                rows = list((await session.scalars(stmt)).all())
                return [_alert_orm_to_entry(row) for row in rows]
        except (SQLAlchemyError, OSError) as exc:
            if not self._allow_dev_fallback():
                raise
            logger.warning(
                "PostgreSQL alert dispatch listing failed (%s); using dev/test fallback store",
                exc,
            )
            return await self._fallback_store.list_alert_dispatches(
                union_ids=union_ids,
                org_id=org_id,
                filter_by_org=filter_by_org,
                target_union_id=target_union_id,
            )
