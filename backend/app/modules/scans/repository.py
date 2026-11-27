"""PostgreSQL + PostGIS repository boundary for farmer feed scans."""

from __future__ import annotations

import logging
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Literal, Protocol, cast
from uuid import UUID, uuid4

from geoalchemy2.elements import WKTElement
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.core.exceptions import DomainConflictError
from app.modules.advisory.schemas import AdvisoryTier, ScriptId
from app.modules.kinetics.constants import EU_AFM1_LIMIT_NG_L
from app.modules.kinetics.schemas import FeedType, InterventionType, KineticsResult
from app.modules.scans.models import FeedScan
from app.modules.scans.schemas import (
    PersistedScanRecord,
    ScanPersistenceRecord,
    VisionRejectionReason,
)

logger = logging.getLogger(__name__)


class ScanRepositoryProtocol(Protocol):
    """Typed persistence boundary for village-snapped farmer feed scans."""

    async def get_by_client_scan_uuid(
        self, client_scan_uuid: UUID
    ) -> PersistedScanRecord | None: ...

    async def get_by_client_scan_uuids(
        self, client_scan_uuids: Sequence[UUID]
    ) -> dict[UUID, PersistedScanRecord]: ...

    async def save_scan(self, record: ScanPersistenceRecord) -> PersistedScanRecord: ...

    async def save_scans_batch(
        self, records: Sequence[ScanPersistenceRecord]
    ) -> list[PersistedScanRecord]: ...

    async def list_scans_by_union(
        self, union_id: str, *, limit: int = 100
    ) -> list[PersistedScanRecord]: ...


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _sanitize_opt_in_photo(
    share_photo_opt_in: bool,
    opt_in_photo_b64: str | None,
) -> tuple[str | None, bool]:
    if not share_photo_opt_in or not opt_in_photo_b64:
        return None, False
    stripped = opt_in_photo_b64.strip()
    if not stripped:
        return None, False
    return stripped, True


def _ensure_consistent_existing(
    existing: PersistedScanRecord,
    incoming: ScanPersistenceRecord,
) -> None:
    if (
        existing.union_id != incoming.union_id
        or existing.device_client_id != incoming.device_client_id
    ):
        raise DomainConflictError(
            f"Scan UUID '{incoming.client_scan_uuid}' is already registered to a different union or device.",
            error_code="ERR_SCAN_CONFLICT",
        )


def _build_orm_scan(record: ScanPersistenceRecord) -> FeedScan:
    sanitized_photo, _ = _sanitize_opt_in_photo(
        record.share_photo_opt_in,
        record.opt_in_photo_b64,
    )
    return FeedScan(
        id=uuid4(),
        client_scan_uuid=record.client_scan_uuid,
        device_client_id=record.device_client_id,
        union_id=record.union_id,
        snapped_geom=WKTElement(f"POINT({record.longitude} {record.latitude})", srid=4326),
        risk_date=record.risk_date,
        feed_type=record.feed_type,
        damaged_kernel_pct=record.damaged_kernel_pct,
        days_stored=record.days_stored,
        intervention=record.intervention,
        vision_status=record.vision_status,
        quality_passed=record.quality_passed,
        rejection_reason=record.rejection_reason,
        laplacian_variance=record.laplacian_variance,
        mean_luminance=record.mean_luminance,
        damaged_kernel_count=record.damaged_kernel_count,
        total_kernel_count=record.total_kernel_count,
        vision_confidence_score=record.vision_confidence_score,
        projected_afm1_ng_l=record.projected_afm1_ng_l,
        risk_score=record.risk_score,
        days_to_high_risk=record.days_to_high_risk,
        risk_tier=record.risk_tier,
        advisory_script_id=record.advisory_script_id,
        share_photo_opt_in=record.share_photo_opt_in,
        opt_in_photo_b64=sanitized_photo,
        kinetics_snapshot=record.kinetics_snapshot.model_dump(mode="json"),
        created_at=_ensure_utc(record.created_at_utc),
    )


def _orm_row_to_record(
    scan: FeedScan,
    latitude: float,
    longitude: float,
) -> PersistedScanRecord:
    if scan.kinetics_snapshot is not None:
        kinetics = KineticsResult.model_validate(scan.kinetics_snapshot)
    else:
        status = "ABSTAIN" if scan.risk_tier == "ABSTAIN" else "OK"
        kinetics = KineticsResult(
            status=status,
            abstention_reason=scan.rejection_reason if status == "ABSTAIN" else None,
            risk_score=scan.risk_score,
            projected_milk_afm1_ng_l=scan.projected_afm1_ng_l,
            days_to_high_risk=scan.days_to_high_risk,
            eu_limit_ng_l=EU_AFM1_LIMIT_NG_L,
        )

    sanitized_photo, photo_retained = _sanitize_opt_in_photo(
        bool(scan.share_photo_opt_in),
        scan.opt_in_photo_b64,
    )
    return PersistedScanRecord(
        id=scan.id,
        client_scan_uuid=scan.client_scan_uuid,
        device_client_id=scan.device_client_id,
        union_id=scan.union_id,
        latitude=float(latitude),
        longitude=float(longitude),
        risk_date=scan.risk_date,
        feed_type=cast(FeedType, scan.feed_type),
        damaged_kernel_pct=float(scan.damaged_kernel_pct),
        days_stored=int(scan.days_stored),
        intervention=cast(InterventionType, scan.intervention),
        vision_status=cast(
            Literal["OK", "ABSTAIN"],
            "ABSTAIN" if scan.vision_status == "ABSTAIN" else "OK",
        ),
        quality_passed=bool(scan.quality_passed),
        rejection_reason=cast(VisionRejectionReason | None, scan.rejection_reason),
        laplacian_variance=scan.laplacian_variance,
        mean_luminance=scan.mean_luminance,
        damaged_kernel_count=scan.damaged_kernel_count,
        total_kernel_count=scan.total_kernel_count,
        vision_confidence_score=scan.vision_confidence_score,
        projected_afm1_ng_l=scan.projected_afm1_ng_l,
        risk_score=scan.risk_score,
        days_to_high_risk=scan.days_to_high_risk,
        risk_tier=cast(AdvisoryTier, scan.risk_tier),
        advisory_script_id=cast(ScriptId, scan.advisory_script_id),
        share_photo_opt_in=bool(scan.share_photo_opt_in),
        opt_in_photo_b64=sanitized_photo,
        kinetics_snapshot=kinetics,
        created_at_utc=_ensure_utc(scan.created_at),
        photo_retained=photo_retained,
    )


class InMemoryScanRepository:
    """Deterministic in-memory scan repository for unit tests and offline dev fallback."""

    def __init__(self) -> None:
        self._by_uuid: dict[UUID, PersistedScanRecord] = {}
        self._ordered_uuids: list[UUID] = []

    def reset(self) -> None:
        """Clear all stored scans (for test isolation)."""
        self._by_uuid.clear()
        self._ordered_uuids.clear()

    async def get_by_client_scan_uuid(
        self, client_scan_uuid: UUID
    ) -> PersistedScanRecord | None:
        return self._by_uuid.get(client_scan_uuid)

    async def get_by_client_scan_uuids(
        self, client_scan_uuids: Sequence[UUID]
    ) -> dict[UUID, PersistedScanRecord]:
        return {
            uid: self._by_uuid[uid]
            for uid in client_scan_uuids
            if uid in self._by_uuid
        }

    async def save_scan(self, record: ScanPersistenceRecord) -> PersistedScanRecord:
        existing = self._by_uuid.get(record.client_scan_uuid)
        if existing is not None:
            _ensure_consistent_existing(existing, record)
            return existing

        sanitized_photo, photo_retained = _sanitize_opt_in_photo(
            record.share_photo_opt_in,
            record.opt_in_photo_b64,
        )
        persisted = PersistedScanRecord(
            **record.model_dump(exclude={"opt_in_photo_b64"}),
            id=uuid4(),
            opt_in_photo_b64=sanitized_photo,
            photo_retained=photo_retained,
        )
        self._by_uuid[record.client_scan_uuid] = persisted
        self._ordered_uuids.append(record.client_scan_uuid)
        return persisted

    async def save_scans_batch(
        self, records: Sequence[ScanPersistenceRecord]
    ) -> list[PersistedScanRecord]:
        results: list[PersistedScanRecord] = []
        for record in records:
            results.append(await self.save_scan(record))
        return results

    async def list_scans_by_union(
        self, union_id: str, *, limit: int = 100
    ) -> list[PersistedScanRecord]:
        matched = [
            self._by_uuid[uid]
            for uid in reversed(self._ordered_uuids)
            if self._by_uuid[uid].union_id == union_id
        ]
        return matched[:limit]


class PostgresScanRepository:
    """Async SQLAlchemy 2.0 + GeoAlchemy2 PostGIS repository for FeedScan persistence."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession] | None = None,
        *,
        fallback_store: InMemoryScanRepository | None = None,
    ) -> None:
        from app.db.base import import_all_models

        import_all_models()
        self._session_factory = session_factory or get_session_factory()
        self._fallback_store = fallback_store or InMemoryScanRepository()

    def _allow_dev_fallback(self) -> bool:
        settings = get_settings()
        return (
            settings.use_mock_services
            and settings.environment.lower() in {"development", "test", "local"}
        )

    async def _fetch_map_in_session(
        self,
        session: AsyncSession,
        uuids: Sequence[UUID],
    ) -> dict[UUID, PersistedScanRecord]:
        if not uuids:
            return {}
        stmt = select(
            FeedScan,
            func.ST_Y(FeedScan.snapped_geom).label("latitude"),
            func.ST_X(FeedScan.snapped_geom).label("longitude"),
        ).where(FeedScan.client_scan_uuid.in_(list(uuids)))
        rows = (await session.execute(stmt)).all()
        return {
            row[0].client_scan_uuid: _orm_row_to_record(row[0], row[1], row[2])
            for row in rows
        }

    async def get_by_client_scan_uuid(
        self, client_scan_uuid: UUID
    ) -> PersistedScanRecord | None:
        try:
            async with self._session_factory() as session:
                stmt = select(
                    FeedScan,
                    func.ST_Y(FeedScan.snapped_geom).label("latitude"),
                    func.ST_X(FeedScan.snapped_geom).label("longitude"),
                ).where(FeedScan.client_scan_uuid == client_scan_uuid)
                row = (await session.execute(stmt)).first()
                if row is None:
                    return None
                return _orm_row_to_record(row[0], row[1], row[2])
        except (SQLAlchemyError, OSError) as exc:
            if not self._allow_dev_fallback():
                raise
            logger.warning(
                "PostgreSQL scan lookup failed for %s (%s); using dev/test fallback store",
                client_scan_uuid,
                exc,
            )
            return await self._fallback_store.get_by_client_scan_uuid(client_scan_uuid)

    async def get_by_client_scan_uuids(
        self, client_scan_uuids: Sequence[UUID]
    ) -> dict[UUID, PersistedScanRecord]:
        if not client_scan_uuids:
            return {}
        try:
            async with self._session_factory() as session:
                return await self._fetch_map_in_session(session, client_scan_uuids)
        except (SQLAlchemyError, OSError) as exc:
            if not self._allow_dev_fallback():
                raise
            logger.warning(
                "PostgreSQL batch scan lookup failed (%s); using dev/test fallback store",
                exc,
            )
            return await self._fallback_store.get_by_client_scan_uuids(client_scan_uuids)

    async def save_scan(self, record: ScanPersistenceRecord) -> PersistedScanRecord:
        saved = await self.save_scans_batch([record])
        return saved[0]

    async def save_scans_batch(
        self, records: Sequence[ScanPersistenceRecord]
    ) -> list[PersistedScanRecord]:
        if not records:
            return []

        unique_uuids = list({rec.client_scan_uuid for rec in records})
        try:
            async with self._session_factory() as session:
                existing_map = await self._fetch_map_in_session(session, unique_uuids)
                pending_by_uuid: dict[UUID, PersistedScanRecord] = {}
                new_orms: list[tuple[ScanPersistenceRecord, FeedScan]] = []

                for rec in records:
                    existing = existing_map.get(rec.client_scan_uuid)
                    if existing is not None:
                        _ensure_consistent_existing(existing, rec)
                        continue
                    queued = pending_by_uuid.get(rec.client_scan_uuid)
                    if queued is not None:
                        _ensure_consistent_existing(queued, rec)
                        continue

                    orm_row = _build_orm_scan(rec)
                    session.add(orm_row)
                    new_orms.append((rec, orm_row))
                    sanitized_photo, photo_retained = _sanitize_opt_in_photo(
                        rec.share_photo_opt_in,
                        rec.opt_in_photo_b64,
                    )
                    pending_by_uuid[rec.client_scan_uuid] = PersistedScanRecord(
                        **rec.model_dump(exclude={"opt_in_photo_b64"}),
                        id=orm_row.id,
                        opt_in_photo_b64=sanitized_photo,
                        photo_retained=photo_retained,
                    )

                if new_orms:
                    try:
                        await session.commit()
                    except IntegrityError:
                        await session.rollback()
                        raced_map = await self._fetch_map_in_session(session, unique_uuids)
                        existing_map.update(raced_map)
                        pending_by_uuid.clear()
                        for rec in records:
                            raced = existing_map.get(rec.client_scan_uuid)
                            if raced is None:
                                raise
                            _ensure_consistent_existing(raced, rec)

                resolved: list[PersistedScanRecord] = []
                for rec in records:
                    item = existing_map.get(rec.client_scan_uuid) or pending_by_uuid.get(
                        rec.client_scan_uuid
                    )
                    if item is not None:
                        resolved.append(item)
                return resolved
        except DomainConflictError:
            raise
        except (SQLAlchemyError, OSError) as exc:
            if not self._allow_dev_fallback():
                raise
            logger.warning(
                "PostgreSQL scan persistence failed (%s); using dev/test fallback store",
                exc,
            )
            return await self._fallback_store.save_scans_batch(records)

    async def list_scans_by_union(
        self, union_id: str, *, limit: int = 100
    ) -> list[PersistedScanRecord]:
        try:
            async with self._session_factory() as session:
                stmt = (
                    select(
                        FeedScan,
                        func.ST_Y(FeedScan.snapped_geom).label("latitude"),
                        func.ST_X(FeedScan.snapped_geom).label("longitude"),
                    )
                    .where(FeedScan.union_id == union_id)
                    .order_by(FeedScan.created_at.desc())
                    .limit(limit)
                )
                rows = (await session.execute(stmt)).all()
                return [_orm_row_to_record(row[0], row[1], row[2]) for row in rows]
        except (SQLAlchemyError, OSError) as exc:
            if not self._allow_dev_fallback():
                raise
            logger.warning(
                "PostgreSQL scan list failed for %s (%s); using dev/test fallback store",
                union_id,
                exc,
            )
            return await self._fallback_store.list_scans_by_union(union_id, limit=limit)
