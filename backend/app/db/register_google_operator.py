"""Register a real Google account email as a MilkShield operator (dev/demo).

Google sign-in only admits an email that already exists as an active
institutional user. The seeded demo identifiers (``feedmill@milkshield.bd``
etc.) are not real Google accounts, so this command copies the role and
tenant scope of a demo user onto a real email:

    python -m app.db.register_google_operator --email you@gmail.com --like feedmill@milkshield.bd

The new account gets a random password hash, so it can only sign in with Google.
Re-running for an existing email updates its role and scope to match ``--like``.
"""

from __future__ import annotations

import argparse
import asyncio
import secrets
import uuid

from sqlalchemy import select

from app.core.database import get_session_factory
from app.db.base import import_all_models
from app.db.seed_users import DEV_DEMO_USERS
from app.modules.auth.models import User
from app.modules.auth.security import hash_password

import_all_models()

GOOGLE_ELIGIBLE_ROLES = {"cooperative", "processor", "feed_mill", "admin"}


async def register(email: str, like: str) -> str:
    normalized = email.strip().lower()
    if "@" not in normalized:
        raise SystemExit(f"Not an email address: {email!r}")
    template = next((u for u in DEV_DEMO_USERS if u.identifier == like), None)
    if template is None:
        choices = ", ".join(u.identifier for u in DEV_DEMO_USERS)
        raise SystemExit(f"Unknown --like account {like!r}. Choose one of: {choices}")
    if template.role not in GOOGLE_ELIGIBLE_ROLES:
        raise SystemExit(f"Role {template.role!r} cannot use Google sign-in.")

    async with get_session_factory()() as session:
        user = await session.scalar(select(User).where(User.identifier == normalized))
        if user is None:
            session.add(
                User(
                    id=uuid.uuid4(),
                    identifier=normalized,
                    password_hash=hash_password(secrets.token_urlsafe(32)),
                    role=template.role,
                    union_id=template.union_id,
                    org_id=template.org_id,
                    scoped_union_ids=list(template.scoped_union_ids),
                    is_active=True,
                )
            )
            action = "Registered"
        else:
            user.role = template.role
            user.union_id = template.union_id
            user.org_id = template.org_id
            user.scoped_union_ids = list(template.scoped_union_ids)
            user.is_active = True
            action = "Updated"
        await session.commit()
    return f"{action} {normalized} as {template.role} (scope copied from {like})."


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--email", required=True, help="Real Google account email")
    parser.add_argument(
        "--like", required=True, help="Demo account whose role and scope to copy"
    )
    args = parser.parse_args()
    print(asyncio.run(register(args.email, args.like)))


if __name__ == "__main__":
    main()
