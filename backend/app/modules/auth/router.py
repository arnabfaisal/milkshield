"""Auth API routes (/api/v1/auth/*)."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.modules.auth.schemas import AuthenticatedUser, LoginRequest, RefreshRequest, TokenPair
from app.modules.auth.service import AuthService, get_auth_service, get_current_user

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post("/login", response_model=TokenPair)
async def login(
    payload: LoginRequest,
    service: AuthService = Depends(get_auth_service),
) -> TokenPair:
    """Authenticate operator via identifier + bcrypt password and return JWT token pair."""
    return await service.authenticate_user(payload)


@router.post("/refresh", response_model=TokenPair)
async def refresh_token(
    payload: RefreshRequest,
    service: AuthService = Depends(get_auth_service),
) -> TokenPair:
    """Rotate refresh JWT and issue a fresh access + refresh token pair."""
    return await service.refresh_session(payload)


@router.get("/me", response_model=AuthenticatedUser)
async def read_me(user: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
    """Return currently authenticated user profile and tenant scope."""
    return user
