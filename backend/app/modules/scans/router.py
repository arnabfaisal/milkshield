"""Scans API routes (/api/v1/scans/*)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, status

from app.modules.scans.schemas import (
    BatchSyncRequest,
    BatchSyncResponse,
    ScanCreateRequest,
    ScanResponse,
)
from app.modules.scans.service import MockScanService, get_scan_service

router = APIRouter(prefix="/api/v1/scans", tags=["scans"])


@router.post("", response_model=ScanResponse, status_code=status.HTTP_201_CREATED)
async def create_scan(
    payload: ScanCreateRequest,
    request: Request,
    service: MockScanService = Depends(get_scan_service),
) -> ScanResponse:
    """Submit a farmer feed scan (zero-PII anonymous device_client_id)."""
    client_ip = request.client.host if request.client else "127.0.0.1"
    return await service.process_scan(payload, client_ip=client_ip)


@router.post("/sync", response_model=BatchSyncResponse, status_code=status.HTTP_200_OK)
async def sync_offline_scans(
    payload: BatchSyncRequest,
    request: Request,
    service: MockScanService = Depends(get_scan_service),
) -> BatchSyncResponse:
    """Idempotently batch-sync queued offline farmer scans."""
    client_ip = request.client.host if request.client else "127.0.0.1"
    return await service.batch_sync_offline_scans(payload, client_ip=client_ip)
