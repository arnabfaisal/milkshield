"""Deterministic dev/demo seed users for MilkShield RBAC and tenant scoping."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from functools import lru_cache
from uuid import UUID

from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.db.base import import_all_models
from app.db.seed_unions import BANGLADESH_DISTRICT_AREAS
from app.modules.auth.models import User
from app.modules.auth.schemas import RoleEnum
from app.modules.auth.security import hash_password

import_all_models()


@dataclass(frozen=True)
class DevUserSeed:
    user_id: UUID
    identifier: str
    role: RoleEnum
    union_id: str | None
    org_id: UUID | None
    scoped_union_ids: tuple[str, ...]


ORG_NATIONAL_DAIRY_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1")
ORG_CHATTOGRAM_DAIRY_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2")
ORG_SIRAJGANJ_MILL_ID = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb1")
ORG_SHAHJADPUR_COOP_ID = UUID("cccccccc-cccc-4ccc-8ccc-ccccccccccc1")

DEV_DEMO_USERS: tuple[DevUserSeed, ...] = (
    DevUserSeed(
        user_id=UUID("33333333-3333-4333-8333-333333333333"),
        identifier="processor@milkshield.bd",
        role="processor",
        union_id=None,
        org_id=ORG_NATIONAL_DAIRY_ID,
        # The national processor sees the dairy belt plus every district, so scans
        # from any district show up on its dashboard once they exist.
        scoped_union_ids=(
            "shahjadpur",
            "bera",
            "savar",
            "sirajdikhan",
            "patiya",
            "sherpur",
            *(area.union_id for area in BANGLADESH_DISTRICT_AREAS),
        ),
    ),
    DevUserSeed(
        user_id=UUID("33333333-3333-4333-8333-333333333334"),
        identifier="processor.chattogram@milkshield.bd",
        role="processor",
        union_id="patiya",
        org_id=ORG_CHATTOGRAM_DAIRY_ID,
        scoped_union_ids=("patiya",),
    ),
    DevUserSeed(
        user_id=UUID("44444444-4444-4444-8444-444444444444"),
        identifier="feedmill@milkshield.bd",
        role="feed_mill",
        union_id="shahjadpur",
        org_id=ORG_SIRAJGANJ_MILL_ID,
        scoped_union_ids=("shahjadpur", "bera"),
    ),
    DevUserSeed(
        user_id=UUID("22222222-2222-4222-8222-222222222222"),
        identifier="coop@milkshield.bd",
        role="cooperative",
        union_id="shahjadpur",
        org_id=ORG_SHAHJADPUR_COOP_ID,
        scoped_union_ids=("shahjadpur", "bera"),
    ),
    DevUserSeed(
        user_id=UUID("11111111-1111-4111-8111-111111111111"),
        identifier="farmer@milkshield.bd",
        role="farmer",
        union_id="shahjadpur",
        org_id=None,
        scoped_union_ids=("shahjadpur",),
    ),
    DevUserSeed(
        user_id=UUID("55555555-5555-4555-8555-555555555555"),
        identifier="admin@milkshield.bd",
        role="admin",
        union_id=None,
        org_id=None,
        scoped_union_ids=(),
    ),
)


@lru_cache(maxsize=4)
def cached_dev_password_hash(password: str, rounds: int = 12) -> str:
    """Compute and cache a bcrypt hash for deterministic dev seed users."""
    return hash_password(password, rounds=rounds)


async def seed_dev_users(*, password: str | None = None, rounds: int = 12) -> int:
    """Idempotently seed dev/demo RBAC users into PostgreSQL users table."""
    settings = get_settings()
    if settings.environment.lower() == "production" and password is None:
        raise RuntimeError(
            "Refusing to seed default dev passwords when ENVIRONMENT=production."
        )

    import_all_models()
    effective_password = password or settings.dev_seed_password
    pw_hash = cached_dev_password_hash(effective_password, rounds=rounds)

    session_factory = get_session_factory()
    inserted = 0
    async with session_factory() as session:
        for seed in DEV_DEMO_USERS:
            existing = await session.scalar(
                select(User).where(User.identifier == seed.identifier)
            )
            if existing is None:
                session.add(
                    User(
                        id=seed.user_id,
                        identifier=seed.identifier,
                        password_hash=pw_hash,
                        role=seed.role,
                        union_id=seed.union_id,
                        org_id=seed.org_id,
                        scoped_union_ids=list(seed.scoped_union_ids),
                        is_active=True,
                    )
                )
                inserted += 1
        await session.commit()
    return inserted


if __name__ == "__main__":
    count = asyncio.run(seed_dev_users())
    print(f"Seeded {count} new dev/demo users (total target: {len(DEV_DEMO_USERS)}).")
