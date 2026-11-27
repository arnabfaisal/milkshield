"""Auth service interface and Phase 1 deterministic mock adapter."""

from __future__ import annotations

from collections.abc import Callable
from uuid import UUID

from fastapi import Depends, Header

from app.core.config import get_settings
from app.core.exceptions import DomainForbiddenError, DomainUnauthorizedError
from app.modules.auth.schemas import AuthenticatedUser, LoginRequest, RoleEnum, TokenPair

DEMO_MOCK_USERS: dict[RoleEnum, AuthenticatedUser] = {
    "farmer": AuthenticatedUser(
        user_id=UUID("11111111-1111-4111-8111-111111111111"),
        identifier="farmer.shahjadpur@milkshield.local",
        role="farmer",
        union_id="shahjadpur",
    ),
    "cooperative": AuthenticatedUser(
        user_id=UUID("22222222-2222-4222-8222-222222222222"),
        identifier="coop.sirajganj@milkshield.local",
        role="cooperative",
        union_id="shahjadpur",
    ),
    "processor": AuthenticatedUser(
        user_id=UUID("33333333-3333-4333-8333-333333333333"),
        identifier="processor@milkshield.local",
        role="processor",
        union_id=None,
    ),
    "feed_mill": AuthenticatedUser(
        user_id=UUID("44444444-4444-4444-8444-444444444444"),
        identifier="mill.inspector@milkshield.local",
        role="feed_mill",
        union_id="shahjadpur",
    ),
    "admin": AuthenticatedUser(
        user_id=UUID("55555555-5555-4555-8555-555555555555"),
        identifier="admin@milkshield.local",
        role="admin",
        union_id=None,
    ),
}


class MockAuthService:
    """Deterministic Phase 1 auth adapter for parallel module development.

    TODO(phase-2): Replace with Argon2/bcrypt password verification + PyJWT HS256 signing.
    """

    def authenticate_user(self, payload: LoginRequest) -> TokenPair:
        role: RoleEnum = "processor"
        for candidate_role in DEMO_MOCK_USERS:
            if candidate_role in payload.identifier.lower():
                role = candidate_role
                break
        user = DEMO_MOCK_USERS[role]
        return TokenPair(
            access_token=f"mock-access-{role}",
            refresh_token=f"mock-refresh-{role}-00000000",
            expires_in=1800,
            user=user,
        )

    def verify_access_token(self, token: str) -> AuthenticatedUser:
        if token.startswith("mock-access-"):
            role_part = token.removeprefix("mock-access-")
            if role_part in DEMO_MOCK_USERS:
                return DEMO_MOCK_USERS[role_part]  # type: ignore[index]
        raise DomainUnauthorizedError("Invalid or expired access token")


def get_auth_service() -> MockAuthService:
    """Dependency returning the active AuthService."""
    return MockAuthService()


async def get_current_user(
    authorization: str | None = Header(default=None),
) -> AuthenticatedUser:
    """Extract Bearer token and resolve AuthenticatedUser."""
    if not authorization or not authorization.startswith("Bearer "):
        raise DomainUnauthorizedError("Missing Bearer authentication token")
    token = authorization.removeprefix("Bearer ").strip()
    settings = get_settings()
    if settings.use_mock_services:
        return get_auth_service().verify_access_token(token)
    raise DomainUnauthorizedError("Live JWT verification not yet enabled (TODO phase-2)")


def require_roles(*allowed_roles: RoleEnum) -> Callable[..., AuthenticatedUser]:
    """FastAPI dependency enforcing strict role-based access control."""

    async def _dependency(
        user: AuthenticatedUser = Depends(get_current_user),
    ) -> AuthenticatedUser:
        if user.role not in allowed_roles:
            raise DomainForbiddenError(
                f"Role '{user.role}' lacks permission; requires one of {list(allowed_roles)}"
            )
        return user

    return _dependency
