"""SQLAlchemy DeclarativeBase and central model registration for Alembic and seed/runtime scripts."""

from __future__ import annotations

from sqlalchemy.orm import DeclarativeBase, configure_mappers


class Base(DeclarativeBase):
    """Base class for all MilkShield ORM models."""


def import_all_models() -> None:
    """Import all domain ORM models and configure mappers so Base.metadata is complete."""
    from app.modules.auth.models import User  # noqa: F401
    from app.modules.dashboard.models import AlertDispatch, LabCalibration  # noqa: F401
    from app.modules.scans.models import FeedScan  # noqa: F401
    from app.modules.verification.models import LotPassport, SecurityAuditLog  # noqa: F401
    from app.modules.weather.models import DairyUnion, WeatherCache  # noqa: F401

    configure_mappers()
