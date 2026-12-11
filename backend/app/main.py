"""FastAPI application factory, health checks, CORS, and domain router mounts."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.database import check_db_health
from app.core.exceptions import register_exception_handlers
from app.modules.advisory.router import router as advisory_router
from app.modules.auth.rate_limit import SlidingWindowRateLimiter
from app.modules.auth.router import router as auth_router
from app.modules.dashboard.router import router as dashboard_router
from app.modules.kinetics.router import router as kinetics_router
from app.modules.scans.router import router as scans_router
from app.modules.verification.router import router as verification_router
from app.modules.weather.router import router as weather_router


class HealthResponse(BaseModel):
    status: str
    service: str
    environment: str
    mock_services: bool
    database: str
    timestamp_utc: datetime


def create_app() -> FastAPI:
    """Construct and configure the MilkShield FastAPI application."""
    settings = get_settings()
    # Interactive API docs are a development aid; production does not publish
    # the endpoint catalogue.
    expose_docs = settings.environment.lower() != "production"
    app = FastAPI(
        title="MilkShield API",
        version="0.1.0",
        description="Zero-hardware aflatoxin early-warning platform (Snap, Sense, Speak).",
        docs_url="/docs" if expose_docs else None,
        redoc_url="/redoc" if expose_docs else None,
        openapi_url="/openapi.json" if expose_docs else None,
    )
    app.state.scan_rate_limiter = SlidingWindowRateLimiter(
        max_per_device=settings.scan_rate_limit_device_per_minute,
        max_per_ip=settings.scan_rate_limit_ip_per_minute,
        window_seconds=settings.scan_rate_limit_window_seconds,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)

    async def _health_payload() -> HealthResponse:
        if settings.use_mock_services:
            db_status = "mocked"
        else:
            ok, detail = await check_db_health()
            db_status = detail if ok else f"degraded: {detail}"
        return HealthResponse(
            status="ok",
            service="milkshield-backend",
            environment=settings.environment,
            mock_services=settings.use_mock_services,
            database=db_status,
            timestamp_utc=datetime.now(UTC),
        )

    @app.get("/health", response_model=HealthResponse, tags=["health"])
    async def health_check() -> HealthResponse:
        return await _health_payload()

    @app.get("/api/v1/health", response_model=HealthResponse, tags=["health"])
    async def api_health_check() -> HealthResponse:
        return await _health_payload()

    app.include_router(auth_router)
    app.include_router(weather_router)
    app.include_router(kinetics_router)
    app.include_router(advisory_router)
    app.include_router(scans_router)
    app.include_router(dashboard_router)
    app.include_router(verification_router)

    return app


app = create_app()
