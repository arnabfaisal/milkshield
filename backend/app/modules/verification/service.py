"""Verification service interface and Phase 1 ephemeral-key Ed25519 mock adapter."""

from __future__ import annotations

import base64
import hashlib
import json
from datetime import UTC, datetime

from nacl.exceptions import BadSignatureError
from nacl.signing import SigningKey

from app.core.exceptions import MilkShieldDomainError
from app.modules.auth.schemas import AuthenticatedUser
from app.modules.auth.service import require_tenant_union_access
from app.modules.verification.schemas import (
    AuditLogItem,
    LotPassportResponse,
    PassportIssueRequest,
    PassportVerifyResponse,
    RedTeamSimulateRequest,
)

# Ephemeral process-local test signing key for Phase 1 mock mode only (never committed secrets)
_EPHEMERAL_SIGNING_KEY = SigningKey.generate()


def _canonical_json(payload: dict[str, object]) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


class MockVerificationService:
    """Deterministic Phase 1 Ed25519 + pHash verification adapter.

    TODO(phase-2): Persist LotPassport/SecurityAuditLog in PostGIS, compute 64-bit ImageHash DCT pHash
    on decoded image bytes, and load Ed25519 private key strictly from MILKSHIELD_ED25519_PRIVATE_KEY_B64.
    """

    def __init__(self) -> None:
        self._signing_key = _EPHEMERAL_SIGNING_KEY
        self._seed_lot_id = "MS-BD-2026-8841"
        self._seed_phash = "9f4c82e1a7b03d55"
        self._issued_at = datetime(2026, 11, 19, 14, 22, 8, tzinfo=UTC)
        self._seed_payload = {
            "lot_id": self._seed_lot_id,
            "union_id": "shahjadpur",
            "feed_mill_id": "sirajganj-coop-mill-01",
            "verdict_tier": "RED",
            "damage_pct": 34.0,
            "phash_hex": self._seed_phash,
            "gps_snapped": "24.1721,89.5912",
            "issued_at_utc": self._issued_at.isoformat(),
            "prev_ledger_digest": "0" * 64,
        }
        canonical = _canonical_json(self._seed_payload)
        self._seed_sig_b64 = base64.b64encode(
            self._signing_key.sign(canonical.encode("utf-8")).signature
        ).decode("ascii")
        self._seed_digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    async def issue_lot_passport(
        self,
        payload: PassportIssueRequest,
        actor: AuthenticatedUser,
    ) -> LotPassportResponse:
        require_tenant_union_access(payload.union_id, actor)
        if payload.attestation_mode != "live_camera":
            raise MilkShieldDomainError(
                "Commercial issuance requires live-camera attestation; gallery uploads are blocked.",
                error_code="ERR_GALLERY_UPLOAD_BLOCKED",
            )

        phash_hex = hashlib.sha256(payload.image_b64.encode("utf-8")).hexdigest()[:16]
        issued_at = datetime.now(UTC)
        canonical_dict: dict[str, object] = {
            "lot_id": payload.lot_id,
            "union_id": payload.union_id,
            "feed_mill_id": payload.feed_mill_id,
            "verdict_tier": payload.verdict_tier,
            "damage_pct": payload.damage_pct,
            "phash_hex": phash_hex,
            "gps_snapped": "24.1721,89.5912",
            "issued_at_utc": issued_at.isoformat(),
            "prev_ledger_digest": self._seed_digest,
        }
        canonical = _canonical_json(canonical_dict)
        sig_b64 = base64.b64encode(
            self._signing_key.sign(canonical.encode("utf-8")).signature
        ).decode("ascii")
        digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()

        return LotPassportResponse(
            lot_id=payload.lot_id,
            union_id=payload.union_id,
            feed_mill_id=payload.feed_mill_id,
            verdict_tier=payload.verdict_tier,
            damage_pct=payload.damage_pct,
            attestation_mode="live_camera",
            phash_hex=phash_hex,
            ed25519_signature_b64=sig_b64,
            ledger_digest_sha256=digest,
            prev_ledger_digest_sha256=self._seed_digest,
            issued_at_utc=issued_at,
            qr_verify_url=f"/verify/{payload.lot_id}",
        )

    async def verify_lot_passport(self, lot_id: str) -> PassportVerifyResponse:
        if lot_id != self._seed_lot_id:
            return PassportVerifyResponse(lot_id=lot_id, status="NOT_FOUND", audit_logs=[])

        canonical = _canonical_json(self._seed_payload)
        verify_key = self._signing_key.verify_key
        try:
            verify_key.verify(canonical.encode("utf-8"), base64.b64decode(self._seed_sig_b64))
            sig_status = "VALID"
        except BadSignatureError:
            sig_status = "INVALID_SIGNATURE"

        return PassportVerifyResponse(
            lot_id=self._seed_lot_id,
            status=sig_status,
            verdict_tier="RED",
            damage_pct=34.0,
            union_id="shahjadpur",
            latitude=24.1721,
            longitude=89.5912,
            phash_hex=self._seed_phash,
            ed25519_signature_b64=self._seed_sig_b64,
            ledger_digest_sha256=self._seed_digest,
            issued_at_utc=self._issued_at,
            audit_logs=[
                AuditLogItem(
                    event_type="PASS",
                    hamming_distance=None,
                    detail="Ed25519 signature verified cleanly against canonical payload.",
                    created_at_utc=self._issued_at,
                )
            ],
        )

    async def simulate_redteam_check(
        self,
        payload: RedTeamSimulateRequest,
        actor: AuthenticatedUser,
    ) -> PassportVerifyResponse:
        _ = actor
        base = await self.verify_lot_passport(self._seed_lot_id)
        now = datetime.now(UTC)
        if payload.mode == "phash_replay":
            return base.model_copy(
                update={
                    "lot_id": payload.lot_id,
                    "status": "PHASH_BLOCKED",
                    "audit_logs": [
                        AuditLogItem(
                            event_type="PHASH_BLOCKED",
                            hamming_distance=2,
                            detail="64-bit pHash collision (Hamming distance 2 <= 5) with Lot #MS-BD-2026-8841.",
                            created_at_utc=now,
                        )
                    ],
                }
            )
        if payload.mode == "tamper_payload":
            return base.model_copy(
                update={
                    "lot_id": payload.lot_id,
                    "status": "INVALID_SIGNATURE",
                    "verdict_tier": "GREEN",
                    "audit_logs": [
                        AuditLogItem(
                            event_type="TAMPER_DETECTED",
                            hamming_distance=None,
                            detail="Canonical JSON payload mutated (RED -> GREEN) without valid Ed25519 signature.",
                            created_at_utc=now,
                        )
                    ],
                }
            )
        return base


def get_verification_service() -> MockVerificationService:
    """Dependency returning the active VerificationService."""
    return MockVerificationService()
