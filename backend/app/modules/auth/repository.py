"""User repository boundary (PostgreSQL + dev/test fallback adapter)."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Protocol, cast
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.db.seed_users import DEV_DEMO_USERS, cached_dev_password_hash
from app.modules.auth.models import User
from app.modules.auth.schemas import AuthenticatedUser, RoleEnum

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class UserRecord:
    user_id: UUID
    identifier: str
    password_hash: str
    role: RoleEnum
    union_id: str | None
    org_id: UUID | None
    scoped_union_ids: tuple[str, ...]
    is_active: bool = True

    def to_authenticated_user(self) -> AuthenticatedUser:
        return AuthenticatedUser(
            user_id=self.user_id,
            identifier=self.identifier,
            role=self.role,
            union_id=self.union_id,
            org_id=self.org_id,
            scoped_union_ids=list(self.scoped_union_ids),
        )


class UserRepositoryProtocol(Protocol):
    """Typed repository boundary for user credential & tenant lookup."""

    async def get_by_identifier(self, identifier: str) -> UserRecord | None: ...

    async def get_by_id(self, user_id: UUID) -> UserRecord | None: ...


def _build_dev_seed_records() -> list[UserRecord]:
    settings = get_settings()
    rounds = 4 if settings.environment.lower() == "test" else 12
    pw_hash = cached_dev_password_hash(settings.dev_seed_password, rounds=rounds)
    return [
        UserRecord(
            user_id=seed.user_id,
            identifier=seed.identifier,
            password_hash=pw_hash,
            role=seed.role,
            union_id=seed.union_id,
            org_id=seed.org_id,
            scoped_union_ids=seed.scoped_union_ids,
            is_active=True,
        )
        for seed in DEV_DEMO_USERS
    ]


class InMemoryUserRepository:
    """Deterministic in-memory user repository for unit and FastAPI security tests."""

    def __init__(self, users: list[UserRecord] | None = None) -> None:
        records = users if users is not None else _build_dev_seed_records()
        self._by_identifier: dict[str, UserRecord] = {
            rec.identifier.strip().lower(): rec for rec in records
        }
        self._by_id: dict[UUID, UserRecord] = {rec.user_id: rec for rec in records}

    def add_user(self, record: UserRecord) -> None:
        self._by_identifier[record.identifier.strip().lower()] = record
        self._by_id[record.user_id] = record

    async def get_by_identifier(self, identifier: str) -> UserRecord | None:
        return self._by_identifier.get(identifier.strip().lower())

    async def get_by_id(self, user_id: UUID) -> UserRecord | None:
        return self._by_id.get(user_id)


def _orm_to_record(user: User) -> UserRecord:
    raw_scoped = user.scoped_union_ids or []
    return UserRecord(
        user_id=user.id,
        identifier=user.identifier,
        password_hash=user.password_hash,
        role=cast(RoleEnum, user.role),
        union_id=user.union_id,
        org_id=user.org_id,
        scoped_union_ids=tuple(str(item) for item in raw_scoped),
        is_active=bool(user.is_active),
    )


class PostgresUserRepository:
    """Async SQLAlchemy 2.0 user repository with dev-only seed fallback when DB is offline."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession] | None = None,
    ) -> None:
        self._session_factory = session_factory or get_session_factory()

    def _allow_dev_fallback(self) -> bool:
        settings = get_settings()
        return (
            settings.use_mock_services
            and settings.environment.lower() in {"development", "test", "local"}
        )

    async def get_by_identifier(self, identifier: str) -> UserRecord | None:
        normalized = identifier.strip().lower()
        try:
            async with self._session_factory() as session:
                stmt = select(User).where(User.identifier == normalized)
                row = await session.scalar(stmt)
                return _orm_to_record(row) if row is not None else None
        except (SQLAlchemyError, OSError) as exc:
            if not self._allow_dev_fallback():
                raise
            logger.warning(
                "PostgreSQL user lookup failed for %s (%s); using dev/demo seed users",
                normalized,
                exc,
            )
            return await InMemoryUserRepository().get_by_identifier(normalized)

    async def get_by_id(self, user_id: UUID) -> UserRecord | None:
        try:
            async with self._session_factory() as session:
                stmt = select(User).where(User.id == user_id)
                row = await session.scalar(stmt)
                return _orm_to_record(row) if row is not None else None
        except (SQLAlchemyError, OSError) as exc:
            if not self._allow_dev_fallback():
                raise
            logger.warning(
                "PostgreSQL user lookup by id failed for %s (%s); using dev/demo seed users",
                user_id,
                exc,
            )
            return await InMemoryUserRepository().get_by_id(user_id)
