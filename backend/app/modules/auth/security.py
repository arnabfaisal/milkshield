"""Bcrypt password hashing and constant-time verification utilities."""

from __future__ import annotations

import base64
import hashlib

import bcrypt

_SHA256_BCRYPT_PREFIX = "bcrypt-sha256$"
_MAX_RAW_BCRYPT_BYTES = 72


def _prehash_sha256(password: str) -> bytes:
    """Digest arbitrary-length UTF-8 passwords into a fixed 44-byte base64 payload."""
    digest = hashlib.sha256(password.encode("utf-8")).digest()
    return base64.b64encode(digest)


def hash_password(password: str, *, rounds: int = 12) -> str:
    """Hash a plaintext password using bcrypt (with SHA-256 pre-hash above 72 bytes)."""
    raw = password.encode("utf-8")
    salt = bcrypt.gensalt(rounds=rounds)
    if len(raw) <= _MAX_RAW_BCRYPT_BYTES:
        return bcrypt.hashpw(raw, salt).decode("ascii")
    hashed = bcrypt.hashpw(_prehash_sha256(password), salt).decode("ascii")
    return f"{_SHA256_BCRYPT_PREFIX}{hashed}"


def verify_password(password: str, password_hash: str) -> bool:
    """Verify plaintext password against stored bcrypt or bcrypt-sha256 hash."""
    if not password or not password_hash:
        return False
    try:
        if password_hash.startswith(_SHA256_BCRYPT_PREFIX):
            inner_hash = password_hash.removeprefix(_SHA256_BCRYPT_PREFIX).encode("ascii")
            return bcrypt.checkpw(_prehash_sha256(password), inner_hash)
        raw = password.encode("utf-8")
        if len(raw) > _MAX_RAW_BCRYPT_BYTES:
            return False
        return bcrypt.checkpw(raw, password_hash.encode("ascii"))
    except (ValueError, TypeError):
        return False
