"""PostgreSQL + PostGIS repository boundary for Ed25519 lot passports and pHash audit logs."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Protocol, cast
from uuid import uuid4

from geoalchemy2.elements import WKTElement
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.core.exceptions import DomainConflictError
from app.modules.advisory.schemas import AdvisoryTier
from app.modules.verification.models import LotPassport, SecurityAuditLog
from app.modules.verification.schemas import (
    AuditEventType,
    AuditLogCreateInput,
    AuditLogItem,
    LotPassportPersistenceInput,
    PersistedLotPassport,
)

logger = logging.getLogger(__name__)

GENESIS_LEDGER_DIGEST = "0" * 64


class VerificationRepositoryProtocol(Protocol):
    """Typed persistence boundary for commercial lot passports and anti-spoofing audit logs."""

    async def get_passport(self, lot_id: str) -> PersistedLotPassport | None: ...

    async def list_phashes(self) -> list[tuple[str, str]]: ...

    async def get_latest_ledger_digest(self) -> str: ...

    async def create_passport(
        self,
        record: LotPassportPersistenceInput,
        initial_audit: AuditLogCreateInput,
    ) -> PersistedLotPassport: ...

    async def append_audit_log(self, entry: AuditLogCreateInput) -> AuditLogItem: ...


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _audit_orm_to_item(audit: SecurityAuditLog) -> AuditLogItem:
    return AuditLogItem(
        event_type=cast(AuditEventType, audit.event_type),
        hamming_distance=audit.hamming_distance,
        detail=audit.detail,
        created_at_utc=_ensure_utc(audit.created_at),
    )


def _passport_orm_to_record(
    passport: LotPassport,
    latitude: float,
    longitude: float,
    audits: list[SecurityAuditLog],
) -> PersistedLotPassport:
    return PersistedLotPassport(
        lot_id=passport.lot_id,
        union_id=passport.union_id,
        feed_mill_id=passport.feed_mill_id,
        submitted_by=passport.submitted_by,
        latitude=float(latitude),
        longitude=float(longitude),
        phash_hex=passport.phash_hex,
        verdict_tier=cast(AdvisoryTier, passport.verdict_tier),
        damage_pct=float(passport.damage_pct),
        attestation_mode="live_camera",
        captured_at_utc=(
            _ensure_utc(passport.captured_at_utc)
            if passport.captured_at_utc is not None
            else None
        ),
        canonical_payload_json=passport.canonical_payload_json,
        ed25519_signature_b64=passport.ed25519_signature_b64,
        ledger_digest_sha256=passport.ledger_digest_sha256,
        prev_ledger_digest_sha256=passport.prev_ledger_digest_sha256,
        issued_at_utc=_ensure_utc(passport.issued_at_utc),
        audit_logs=[_audit_orm_to_item(a) for a in audits],
    )


class InMemoryVerificationRepository:
    """Deterministic in-memory repository for unit tests and offline dev fallback."""

    def __init__(self) -> None:
        self._passports: dict[str, PersistedLotPassport] = {}
        self._ordered_lot_ids: list[str] = []

    def reset(self) -> None:
        self._passports.clear()
        self._ordered_lot_ids.clear()

    async def get_passport(self, lot_id: str) -> PersistedLotPassport | None:
        return self._passports.get(lot_id)

    async def list_phashes(self) -> list[tuple[str, str]]:
        return [(lot_id, self._passports[lot_id].phash_hex) for lot_id in self._ordered_lot_ids]

    async def get_latest_ledger_digest(self) -> str:
        if not self._ordered_lot_ids:
            return GENESIS_LEDGER_DIGEST
        latest = self._passports[self._ordered_lot_ids[-1]]
        return latest.ledger_digest_sha256

    async def create_passport(
        self,
        record: LotPassportPersistenceInput,
        initial_audit: AuditLogCreateInput,
    ) -> PersistedLotPassport:
        if record.lot_id in self._passports:
            raise DomainConflictError(
                f"Lot passport '{record.lot_id}' already exists.",
                error_code="ERR_LOT_ALREADY_EXISTS",
            )
        audit_item = AuditLogItem(
            event_type=initial_audit.event_type,
            hamming_distance=initial_audit.hamming_distance,
            detail=initial_audit.detail,
            created_at_utc=_ensure_utc(initial_audit.created_at_utc),
        )
        persisted = PersistedLotPassport(
            **record.model_dump(),
            audit_logs=[audit_item],
        )
        self._passports[record.lot_id] = persisted
        self._ordered_lot_ids.append(record.lot_id)
        return persisted

    async def append_audit_log(self, entry: AuditLogCreateInput) -> AuditLogItem:
        audit_item = AuditLogItem(
            event_type=entry.event_type,
            hamming_distance=entry.hamming_distance,
            detail=entry.detail,
            created_at_utc=_ensure_utc(entry.created_at_utc),
        )
        existing = self._passports.get(entry.lot_id)
        if existing is not None:
            updated = existing.model_copy(
                update={"audit_logs": [*existing.audit_logs, audit_item]}
            )
            self._passports[entry.lot_id] = updated
        return audit_item


class PostgresVerificationRepository:
    """Async SQLAlchemy 2.0 + GeoAlchemy2 repository for LotPassport & SecurityAuditLog."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession] | None = None,
        *,
        fallback_store: InMemoryVerificationRepository | None = None,
    ) -> None:
        from app.db.base import import_all_models

        import_all_models()
        self._session_factory = session_factory or get_session_factory()
        self._fallback_store = fallback_store or InMemoryVerificationRepository()

    def _allow_dev_fallback(self) -> bool:
        settings = get_settings()
        return (
            settings.use_mock_services
            and settings.environment.lower() in {"development", "test", "local"}
        )

    async def get_passport(self, lot_id: str) -> PersistedLotPassport | None:
        try:
            async with self._session_factory() as session:
                stmt = select(
                    LotPassport,
                    func.ST_Y(LotPassport.snapped_geom).label("latitude"),
                    func.ST_X(LotPassport.snapped_geom).label("longitude"),
                ).where(LotPassport.lot_id == lot_id)
                row = (await session.execute(stmt)).first()
                if row is None:
                    return None
                audit_stmt = (
                    select(SecurityAuditLog)
                    .where(SecurityAuditLog.lot_id == lot_id)
                    .order_by(SecurityAuditLog.created_at.asc())
                )
                audits = list((await session.scalars(audit_stmt)).all())
                return _passport_orm_to_record(row[0], row[1], row[2], audits)
        except (SQLAlchemyError, OSError) as exc:
            if not self._allow_dev_fallback():
                raise
            logger.warning(
                "PostgreSQL passport lookup failed for %s (%s); using dev/test fallback store",
                lot_id,
                exc,
            )
            return await self._fallback_store.get_passport(lot_id)

    async def list_phashes(self) -> list[tuple[str, str]]:
        try:
            async with self._session_factory() as session:
                stmt = select(LotPassport.lot_id, LotPassport.phash_hex).order_by(
                    LotPassport.issued_at_utc.asc()
                )
                rows = (await session.execute(stmt)).all()
                return [(str(row[0]), str(row[1])) for row in rows]
        except (SQLAlchemyError, OSError) as exc:
            if not self._allow_dev_fallback():
                raise
            logger.warning(
                "PostgreSQL pHash listing failed (%s); using dev/test fallback store",
                exc,
            )
            return await self._fallback_store.list_phashes()

    async def get_latest_ledger_digest(self) -> str:
        try:
            async with self._session_factory() as session:
                stmt = (
                    select(LotPassport.ledger_digest_sha256)
                    .order_by(LotPassport.issued_at_utc.desc())
                    .limit(1)
                )
                digest = await session.scalar(stmt)
                return str(digest) if digest is not None else GENESIS_LEDGER_DIGEST
        except (SQLAlchemyError, OSError) as exc:
            if not self._allow_dev_fallback():
                raise
            logger.warning(
                "PostgreSQL ledger digest lookup failed (%s); using dev/test fallback store",
                exc,
            )
            return await self._fallback_store.get_latest_ledger_digest()

    async def create_passport(
        self,
        record: LotPassportPersistenceInput,
        initial_audit: AuditLogCreateInput,
    ) -> PersistedLotPassport:
        try:
            async with self._session_factory() as session:
                existing = await session.scalar(
                    select(LotPassport.lot_id).where(LotPassport.lot_id == record.lot_id)
                )
                if existing is not None:
                    raise DomainConflictError(
                        f"Lot passport '{record.lot_id}' already exists.",
                        error_code="ERR_LOT_ALREADY_EXISTS",
                    )

                orm_passport = LotPassport(
                    lot_id=record.lot_id,
                    union_id=record.union_id,
                    feed_mill_id=record.feed_mill_id,
                    submitted_by=record.submitted_by,
                    snapped_geom=WKTElement(
                        f"POINT({record.longitude} {record.latitude})", srid=4326
                    ),
                    phash_hex=record.phash_hex,
                    verdict_tier=record.verdict_tier,
                    damage_pct=record.damage_pct,
                    attestation_mode=record.attestation_mode,
                    captured_at_utc=(
                        _ensure_utc(record.captured_at_utc)
                        if record.captured_at_utc is not None
                        else None
                    ),
                    canonical_payload_json=record.canonical_payload_json,
                    ed25519_signature_b64=record.ed25519_signature_b64,
                    ledger_digest_sha256=record.ledger_digest_sha256,
                    prev_ledger_digest_sha256=record.prev_ledger_digest_sha256,
                    issued_at_utc=_ensure_utc(record.issued_at_utc),
                )
                orm_audit = SecurityAuditLog(
                    id=uuid4(),
                    lot_id=initial_audit.lot_id,
                    event_type=initial_audit.event_type,
                    hamming_distance=initial_audit.hamming_distance,
                    detail=initial_audit.detail,
                    created_at=_ensure_utc(initial_audit.created_at_utc),
                )
                session.add(orm_passport)
                session.add(orm_audit)
                try:
                    await session.commit()
                except IntegrityError as exc:
                    await session.rollback()
                    raise DomainConflictError(
                        f"Lot passport '{record.lot_id}' already exists.",
                        error_code="ERR_LOT_ALREADY_EXISTS",
                    ) from exc

                return _passport_orm_to_record(
                    orm_passport,
                    record.latitude,
                    record.longitude,
                    [orm_audit],
                )
        except DomainConflictError:
            raise
        except (SQLAlchemyError, OSError) as exc:
            if not self._allow_dev_fallback():
                raise
            logger.warning(
                "PostgreSQL passport creation failed for %s (%s); using dev/test fallback store",
                record.lot_id,
                exc,
            )
            return await self._fallback_store.create_passport(record, initial_audit)

    async def append_audit_log(self, entry: AuditLogCreateInput) -> AuditLogItem:
        try:
            async with self._session_factory() as session:
                orm_audit = SecurityAuditLog(
                    id=uuid4(),
                    lot_id=entry.lot_id,
                    event_type=entry.event_type,
                    hamming_distance=entry.hamming_distance,
                    detail=entry.detail,
                    created_at=_ensure_utc(entry.created_at_utc),
                )
                session.add(orm_audit)
                await session.commit()
                return _audit_orm_to_item(orm_audit)
        except (SQLAlchemyError, OSError) as exc:
            if not self._allow_dev_fallback():
                raise
            logger.warning(
                "PostgreSQL audit log append failed for %s (%s); using dev/test fallback store",
                entry.lot_id,
                exc,
            )
            return await self._fallback_store.append_audit_log(entry)
