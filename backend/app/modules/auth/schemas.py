"""Pydantic v2 contracts for MilkShield Auth, JWT RBAC, and tenant scoping."""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

RoleEnum = Literal["farmer", "cooperative", "processor", "feed_mill", "admin"]


class LoginRequest(BaseModel):
    identifier: str = Field(min_length=3, max_length=160)
    password: str = Field(min_length=6, max_length=128)


class GoogleLoginRequest(BaseModel):
    id_token: str = Field(min_length=1, max_length=8192)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=16)


class AuthenticatedUser(BaseModel):
    user_id: UUID
    identifier: str
    role: RoleEnum
    union_id: str | None = None
    org_id: UUID | None = None
    scoped_union_ids: list[str] = Field(default_factory=list)

    @property
    def effective_union_scope(self) -> set[str]:
        """Return the set of dairy union IDs accessible to this actor."""
        scope = {u.strip() for u in self.scoped_union_ids if u.strip()}
        if self.union_id and self.union_id.strip():
            scope.add(self.union_id.strip())
        return scope


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: AuthenticatedUser
