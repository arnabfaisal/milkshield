"""Auth API routes (/api/v1/auth/*)."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.modules.auth.schemas import AuthenticatedUser, LoginRequest, RefreshRequest, TokenPair
from app.modules.auth.service import MockAuthService, get_auth_service, get_current_user

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post("/login", response_model=TokenPair)
async def login(
    payload: LoginRequest,
    service: MockAuthService = Depends(get_auth_service),
) -> TokenPair:
    """Authenticate operator and return JWT token pair."""
    return service.authenticate_user(payload)


@router.post("/refresh", response_model=TokenPair)
async def refresh_token(
    payload: RefreshRequest,
    service: MockAuthService = Depends(get_auth_service),
) -> TokenPair:
    """Refresh access token from refresh token (TODO(phase-2): live rotation)."""
    role = "processor"
    for candidate in ("farmer", "cooperative", "processor", "feed_mill", "admin"):
        if candidate in payload.refresh_token:
            role = candidate
            break
    return service.authenticate_user(
        LoginRequest(identifier=f"{role}@milkshield.local", password="mock-refresh-pass")
    )


@router.get("/me", response_model=AuthenticatedUser)
async def read_me(user: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
    """Return currently authenticated user profile."""
    return user
