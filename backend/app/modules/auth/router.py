"""Auth API routes (/api/v1/auth/*)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from google.auth.exceptions import TransportError
from starlette.concurrency import run_in_threadpool

from app.core.config import Settings, get_settings
from app.core.exceptions import DomainUnauthorizedError
from app.modules.auth.google_identity import GoogleTokenVerifier, verify_google_id_token
from app.modules.auth.schemas import (
    AuthenticatedUser,
    GoogleLoginRequest,
    LoginRequest,
    RefreshRequest,
    TokenPair,
)
from app.modules.auth.service import AuthService, get_auth_service, get_current_user

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def get_google_token_verifier() -> GoogleTokenVerifier:
    """Dependency boundary for replacing Google's verifier in tests."""
    return verify_google_id_token


@router.post("/login", response_model=TokenPair)
async def login(
    payload: LoginRequest,
    service: AuthService = Depends(get_auth_service),
) -> TokenPair:
    """Authenticate operator via identifier + bcrypt password and return JWT token pair."""
    return await service.authenticate_user(payload)


@router.post("/google", response_model=TokenPair)
async def login_with_google(
    payload: GoogleLoginRequest,
    service: AuthService = Depends(get_auth_service),
    settings: Settings = Depends(get_settings),
    verifier: GoogleTokenVerifier = Depends(get_google_token_verifier),
) -> TokenPair:
    """Verify a Google ID token and authenticate its existing MilkShield account."""
    if not settings.google_client_id:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google sign-in is not configured.",
        )

    try:
        claims = await run_in_threadpool(
            verifier,
            payload.id_token,
            settings.google_client_id,
        )
    except ValueError as exc:
        raise DomainUnauthorizedError("Invalid Google ID token") from exc
    except TransportError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google identity verification is temporarily unavailable.",
        ) from exc

    if claims.get("email_verified") is not True:
        raise DomainUnauthorizedError("Google email is not verified")
    email = claims.get("email")
    if not isinstance(email, str) or not email.strip():
        raise DomainUnauthorizedError("Google ID token has no verified email")

    return await service.authenticate_google_user(email)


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
