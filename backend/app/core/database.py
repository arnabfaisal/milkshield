"""Async SQLAlchemy 2.0 database engine, session factory, and health check."""

from __future__ import annotations

from collections.abc import AsyncGenerator

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings

_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def get_engine() -> AsyncEngine:
    """Lazily initialize the async SQLAlchemy engine."""
    global _engine
    if _engine is None:
        settings = get_settings()
        _engine = create_async_engine(
            settings.database_url,
            pool_pre_ping=True,
            future=True,
        )
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Lazily initialize the async session maker with all ORM mappers registered."""
    global _session_factory
    if _session_factory is None:
        from app.db.base import import_all_models

        import_all_models()
        _session_factory = async_sessionmaker(
            bind=get_engine(),
            class_=AsyncSession,
            expire_on_commit=False,
        )
    return _session_factory


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yield an async database session per request."""
    session_factory = get_session_factory()
    async with session_factory() as session:
        yield session


async def check_db_health() -> tuple[bool, str]:
    """Execute a lightweight PostGIS/PostgreSQL connectivity check."""
    try:
        async with get_engine().connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True, "connected"
    except (SQLAlchemyError, OSError) as exc:  # pragma: no cover - surfaced in health diagnostics
        return False, str(exc)
