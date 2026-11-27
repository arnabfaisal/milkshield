"""Verification API routes (/api/v1/verify/*)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status

from app.modules.auth.schemas import AuthenticatedUser
from app.modules.auth.service import require_roles
from app.modules.verification.schemas import (
    LotPassportResponse,
    PassportIssueRequest,
    PassportVerifyResponse,
    RedTeamSimulateRequest,
)
from app.modules.verification.service import MockVerificationService, get_verification_service

router = APIRouter(prefix="/api/v1/verify", tags=["verification"])


@router.post("/issue", response_model=LotPassportResponse, status_code=status.HTTP_201_CREATED)
async def issue_lot_passport(
    payload: PassportIssueRequest,
    actor: AuthenticatedUser = Depends(require_roles("feed_mill", "admin")),
    service: MockVerificationService = Depends(get_verification_service),
) -> LotPassportResponse:
    """Issue a cryptographically signed MilkShield-checked lot passport."""
    return await service.issue_lot_passport(payload, actor)


@router.post("/simulate", response_model=PassportVerifyResponse)
async def simulate_redteam(
    payload: RedTeamSimulateRequest,
    actor: AuthenticatedUser = Depends(require_roles("feed_mill", "processor", "admin")),
    service: MockVerificationService = Depends(get_verification_service),
) -> PassportVerifyResponse:
    """Run non-destructive red-team pHash replay or Ed25519 tamper verification check."""
    return await service.simulate_redteam_check(payload, actor)


@router.get("/{lot_id}", response_model=PassportVerifyResponse)
async def verify_lot_passport(
    lot_id: str,
    service: MockVerificationService = Depends(get_verification_service),
) -> PassportVerifyResponse:
    """Public QR endpoint verifying Ed25519 signature and pHash ledger digest."""
    return await service.verify_lot_passport(lot_id)
