"""Production AuthService: bcrypt passwords, PyJWT HS256 tokens, RBAC, and tenant scoping."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from threading import Lock
from typing import Any, cast
from uuid import UUID, uuid4

import jwt
from fastapi import Depends, Header
from jwt import InvalidTokenError
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.core.exceptions import (
    DomainForbiddenError,
    DomainNotFoundError,
    DomainUnauthorizedError,
    MilkShieldDomainError,
)
from app.modules.auth.rate_limit import SlidingWindowRateLimiter
from app.modules.auth.repository import PostgresUserRepository, UserRepositoryProtocol
from app.modules.auth.schemas import (
    AuthenticatedUser,
    LoginRequest,
    RefreshRequest,
    RoleEnum,
    TokenPair,
)
from app.modules.auth.security import verify_password

_ALLOWED_JWT_ALGORITHMS = frozenset({"HS256", "HS384", "HS512"})
_INSECURE_PLACEHOLDER_SECRETS = frozenset(
    {
        "",
        "dev_only_insecure_placeholder_override_in_env",
        "replace_with_32_byte_random_secret_in_production",
    }
)
_GOOGLE_ALLOWED_ROLES = frozenset({"cooperative", "processor", "feed_mill", "admin"})
_NIL_UUID = UUID(int=0)


class AuthService:
    """Authentication, PyJWT token lifecycle, RBAC, and tenant-scoping service."""

    def __init__(
        self,
        repository: UserRepositoryProtocol | None = None,
        *,
        secret_key: str | None = None,
        algorithm: str | None = None,
        access_token_expire_minutes: int | None = None,
        refresh_token_expire_days: int | None = None,
        environment: str | None = None,
    ) -> None:
        settings: Settings = get_settings()
        self._repo: UserRepositoryProtocol = repository or PostgresUserRepository()
        self._environment = (environment or settings.environment).lower()
        self._secret_key = settings.jwt_secret_key if secret_key is None else secret_key
        self._algorithm = (algorithm or settings.jwt_algorithm).upper()
        self._access_expire_minutes = (
            settings.access_token_expire_minutes
            if access_token_expire_minutes is None
            else access_token_expire_minutes
        )
        self._refresh_expire_days = (
            settings.refresh_token_expire_days
            if refresh_token_expire_days is None
            else refresh_token_expire_days
        )
        self._revoked_refresh_jtis: set[str] = set()
        self._revoke_lock = Lock()

        self._validate_crypto_config()

    def _validate_crypto_config(self) -> None:
        if self._algorithm not in _ALLOWED_JWT_ALGORITHMS:
            raise ValueError(
                f"Unsupported JWT algorithm '{self._algorithm}'; must be one of {sorted(_ALLOWED_JWT_ALGORITHMS)}"
            )
        if self._environment == "production" and (
            self._secret_key in _INSECURE_PLACEHOLDER_SECRETS or len(self._secret_key) < 32
        ):
            raise RuntimeError(
                "Insecure JWT_SECRET_KEY in production; must be >= 32 random bytes."
            )

    def issue_token_pair(
        self,
        user: AuthenticatedUser,
        *,
        now_utc: datetime | None = None,
    ) -> TokenPair:
        """Issue signed PyJWT HS256 access and refresh tokens for an authenticated user."""
        now = (now_utc or datetime.now(UTC)).astimezone(UTC)
        iat = int(now.timestamp())
        access_exp = int((now + timedelta(minutes=self._access_expire_minutes)).timestamp())
        refresh_exp = int((now + timedelta(days=self._refresh_expire_days)).timestamp())

        access_payload: dict[str, Any] = {
            "sub": str(user.user_id),
            "identifier": user.identifier,
            "role": user.role,
            "union_id": user.union_id,
            "org_id": str(user.org_id) if user.org_id is not None else None,
            "scoped_union_ids": list(user.scoped_union_ids),
            "token_type": "access",
            "jti": str(uuid4()),
            "iat": iat,
            "exp": access_exp,
        }
        refresh_payload: dict[str, Any] = {
            "sub": str(user.user_id),
            "token_type": "refresh",
            "jti": str(uuid4()),
            "iat": iat,
            "exp": refresh_exp,
        }

        access_token = jwt.encode(access_payload, self._secret_key, algorithm=self._algorithm)
        refresh_token = jwt.encode(refresh_payload, self._secret_key, algorithm=self._algorithm)
        return TokenPair(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            expires_in=self._access_expire_minutes * 60,
            user=user,
        )

    async def authenticate_user(self, payload: LoginRequest) -> TokenPair:
        """Verify identifier + bcrypt password hash and return a signed TokenPair."""
        user_rec = await self._repo.get_by_identifier(payload.identifier)
        if (
            user_rec is None
            or not user_rec.is_active
            or not verify_password(payload.password, user_rec.password_hash)
        ):
            raise DomainUnauthorizedError("Invalid credentials")
        return self.issue_token_pair(user_rec.to_authenticated_user())

    async def authenticate_google_user(self, email: str) -> TokenPair:
        """Issue a MilkShield session for an active, registered institutional email."""
        normalized_email = email.strip().lower()
        user_rec = await self._repo.get_by_identifier(normalized_email)
        if (
            user_rec is None
            or not user_rec.is_active
            or user_rec.role not in _GOOGLE_ALLOWED_ROLES
        ):
            raise DomainForbiddenError("Google email is not authorized for operator access")
        return self.issue_token_pair(user_rec.to_authenticated_user())

    def verify_access_token(self, token: str) -> AuthenticatedUser:
        """Decode and validate a signed JWT access token."""
        try:
            claims = jwt.decode(
                token,
                self._secret_key,
                algorithms=[self._algorithm],
                options={"require": ["exp", "iat", "sub", "token_type", "jti", "role", "identifier"]},
            )
        except jwt.ExpiredSignatureError as exc:
            raise DomainUnauthorizedError("Access token has expired") from exc
        except InvalidTokenError as exc:
            raise DomainUnauthorizedError("Invalid or tampered access token") from exc

        if claims.get("token_type") != "access":
            raise DomainUnauthorizedError("Invalid token type; access token required")

        try:
            raw_org = claims.get("org_id")
            raw_scoped = claims.get("scoped_union_ids") or []
            return AuthenticatedUser(
                user_id=UUID(str(claims["sub"])),
                identifier=str(claims["identifier"]),
                role=cast(RoleEnum, claims["role"]),
                union_id=claims.get("union_id"),
                org_id=UUID(str(raw_org)) if raw_org else None,
                scoped_union_ids=[str(u) for u in raw_scoped],
            )
        except (ValueError, TypeError, ValidationError) as exc:
            raise DomainUnauthorizedError("Malformed access token claims") from exc

    async def refresh_session(self, payload: RefreshRequest) -> TokenPair:
        """Verify refresh JWT, enforce single-use rotation, and issue a new TokenPair."""
        try:
            claims = jwt.decode(
                payload.refresh_token,
                self._secret_key,
                algorithms=[self._algorithm],
                options={"require": ["exp", "iat", "sub", "token_type", "jti"]},
            )
        except jwt.ExpiredSignatureError as exc:
            raise DomainUnauthorizedError("Refresh token has expired") from exc
        except InvalidTokenError as exc:
            raise DomainUnauthorizedError("Invalid or tampered refresh token") from exc

        if claims.get("token_type") != "refresh":
            raise DomainUnauthorizedError("Invalid token type; refresh token required")

        jti = str(claims["jti"])
        with self._revoke_lock:
            if jti in self._revoked_refresh_jtis:
                raise DomainUnauthorizedError("Refresh token has already been used or revoked")

        try:
            user_id = UUID(str(claims["sub"]))
        except ValueError as exc:
            raise DomainUnauthorizedError("Malformed refresh token subject") from exc

        user_rec = await self._repo.get_by_id(user_id)
        if user_rec is None or not user_rec.is_active:
            raise DomainUnauthorizedError("User account is inactive or no longer exists")

        with self._revoke_lock:
            if jti in self._revoked_refresh_jtis:
                raise DomainUnauthorizedError("Refresh token has already been used or revoked")
            self._revoked_refresh_jtis.add(jti)

        return self.issue_token_pair(user_rec.to_authenticated_user())


@lru_cache(maxsize=1)
def get_auth_service() -> AuthService:
    """Dependency returning the process-wide AuthService instance."""
    return AuthService()


async def get_current_user(
    authorization: str | None = Header(default=None),
    service: AuthService = Depends(get_auth_service),
) -> AuthenticatedUser:
    """Extract Bearer JWT and resolve verified AuthenticatedUser."""
    if not authorization:
        raise DomainUnauthorizedError("Missing Bearer authentication token")
    parts = authorization.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        raise DomainUnauthorizedError("Invalid Authorization header; expected Bearer token")
    return service.verify_access_token(parts[1].strip())


def require_roles(*allowed_roles: RoleEnum) -> Callable[..., AuthenticatedUser]:
    """FastAPI dependency enforcing strict JWT RBAC role membership."""

    async def _dependency(
        user: AuthenticatedUser = Depends(get_current_user),
    ) -> AuthenticatedUser:
        if user.role not in allowed_roles:
            raise DomainForbiddenError(
                f"Role '{user.role}' lacks permission; requires one of {list(allowed_roles)}"
            )
        return user

    return _dependency


def require_tenant_union_access(union_id: str, actor: AuthenticatedUser) -> None:
    """Enforce tenant/organization scoping on union-level collection points and lab records."""
    if actor.role == "admin":
        return
    if actor.role == "processor" and actor.org_id is None:
        raise DomainForbiddenError(
            "Processor account is missing organization (org_id) tenant assignment."
        )
    allowed_unions = actor.effective_union_scope
    if union_id not in allowed_unions:
        raise DomainForbiddenError(
            f"Organization scope denies access to dairy union '{union_id}'."
        )


def filter_scoped_unions[T](
    items: Sequence[T],
    actor: AuthenticatedUser,
    union_id_getter: Callable[[T], str],
) -> list[T]:
    """Filter collection-point records strictly to the actor's tenant/organization scope."""
    if actor.role == "admin":
        return list(items)
    if actor.role == "processor" and actor.org_id is None:
        return []
    allowed_unions = actor.effective_union_scope
    if not allowed_unions:
        return []
    return [item for item in items if union_id_getter(item) in allowed_unions]


def validate_anonymous_device_context(
    *,
    device_client_id: UUID,
    client_scan_uuid: UUID,
    union_id: str,
    union_exists: bool,
    client_ip: str,
    rate_limiter: SlidingWindowRateLimiter | None = None,
    units: int = 1,
) -> None:
    """Validate zero-PII anonymous farmer scan context (non-nil UUID, valid union, rate limit)."""
    if device_client_id == _NIL_UUID:
        raise MilkShieldDomainError(
            "Anonymous scan requires a non-nil locally generated device_client_id.",
            error_code="ERR_INVALID_DEVICE_ID",
        )
    if client_scan_uuid == _NIL_UUID:
        raise MilkShieldDomainError(
            "Anonymous scan requires a non-nil client_scan_uuid.",
            error_code="ERR_INVALID_SCAN_UUID",
        )
    if not union_exists:
        raise DomainNotFoundError(
            f"Unknown dairy union '{union_id}'.",
            error_code="ERR_UNKNOWN_UNION",
        )
    if rate_limiter is not None:
        rate_limiter.check_and_consume(
            device_client_id=device_client_id,
            client_ip=client_ip,
            units=units,
        )
