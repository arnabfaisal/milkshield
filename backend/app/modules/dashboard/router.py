"""Dashboard API routes (/api/v1/dashboard/*) with strict JWT RBAC & tenant scoping."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.modules.auth.schemas import AuthenticatedUser
from app.modules.auth.service import require_roles
from app.modules.dashboard.schemas import (
    AlertDispatchRequest,
    AlertDispatchResponse,
    DashboardOverviewResponse,
    LabRecordsResponse,
    LabResultCreate,
    VillageRiskSummary,
)
from app.modules.dashboard.service import MockDashboardService, get_dashboard_service

router = APIRouter(prefix="/api/v1/dashboard", tags=["dashboard"])


@router.get("/overview", response_model=DashboardOverviewResponse)
async def get_dashboard_overview(
    actor: AuthenticatedUser = Depends(require_roles("processor", "cooperative", "admin")),
    service: MockDashboardService = Depends(get_dashboard_service),
) -> DashboardOverviewResponse:
    """Return tenant-scoped village-level aggregated risk map & ranked testing queue."""
    return await service.get_village_overview(actor)


@router.get("/lab-records", response_model=LabRecordsResponse)
async def list_lab_records(
    union_id: str | None = Query(default=None, min_length=1, max_length=64),
    actor: AuthenticatedUser = Depends(require_roles("processor", "cooperative", "admin")),
    service: MockDashboardService = Depends(get_dashboard_service),
) -> LabRecordsResponse:
    """Return lab ELISA/Strip/HPLC calibration records scoped to the actor's organization."""
    return await service.list_lab_records(actor, union_id=union_id)


@router.post("/unions/{union_id}/recalibrate", response_model=VillageRiskSummary)
async def recalibrate_union(
    union_id: str,
    payload: LabResultCreate,
    actor: AuthenticatedUser = Depends(require_roles("processor", "cooperative", "admin")),
    service: MockDashboardService = Depends(get_dashboard_service),
) -> VillageRiskSummary:
    """Record accredited ELISA/Strip/HPLC lab result to recalibrate a scoped union."""
    return await service.record_lab_recalibration(union_id, payload, actor)


@router.post("/alerts", response_model=AlertDispatchResponse)
async def dispatch_alerts(
    payload: AlertDispatchRequest,
    actor: AuthenticatedUser = Depends(require_roles("processor", "cooperative", "admin")),
    service: MockDashboardService = Depends(get_dashboard_service),
) -> AlertDispatchResponse:
    """Dispatch deterministic Bangla monsoon alerts to tenant-scoped dairy unions."""
    return await service.dispatch_monsoon_alerts(payload, actor)
