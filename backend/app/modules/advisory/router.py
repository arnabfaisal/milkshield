"""Advisory API routes (/api/v1/advisories/*)."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.modules.advisory.schemas import AdvisoryRegistryResponse
from app.modules.advisory.service import AdvisoryService, get_advisory_service

router = APIRouter(prefix="/api/v1/advisories", tags=["advisory"])


@router.get("/registry", response_model=AdvisoryRegistryResponse)
async def get_advisory_registry(
    service: AdvisoryService = Depends(get_advisory_service),
) -> AdvisoryRegistryResponse:
    """Return canonical immutable Bangla and English safety script registry."""
    return service.get_registry()
