"""Google OpenID Connect ID-token verification adapter."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol

from google.auth.transport.requests import Request
from google.oauth2 import id_token


class GoogleTokenVerifier(Protocol):
    """Callable boundary for verifying a Google ID token."""

    def __call__(self, token: str, audience: str) -> Mapping[str, object]: ...


def verify_google_id_token(token: str, audience: str) -> Mapping[str, object]:
    """Verify Google's token signature, issuer, expiration, and audience."""
    return id_token.verify_oauth2_token(token, Request(), audience=audience)
