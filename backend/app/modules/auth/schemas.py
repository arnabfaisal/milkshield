"""Pydantic v2 contracts for MilkShield Auth & RBAC."""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

RoleEnum = Literal["farmer", "cooperative", "processor", "feed_mill", "admin"]


class LoginRequest(BaseModel):
    identifier: str = Field(min_length=3, max_length=160)
    password: str = Field(min_length=6, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=16)


class AuthenticatedUser(BaseModel):
    user_id: UUID
    identifier: str
    role: RoleEnum
    union_id: str | None = None
    org_id: UUID | None = None


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: AuthenticatedUser
