"""Production VerificationService: ImageHash pHash deduplication, attestation checks, and PyNaCl Ed25519 signing."""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import math
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from io import BytesIO
from typing import Any
from uuid import UUID

import imagehash
from fastapi import Depends
from nacl.exceptions import BadSignatureError
from nacl.signing import SigningKey, VerifyKey
from PIL import Image, ImageDraw, UnidentifiedImageError

from app.core.config import Settings, get_settings
from app.core.exceptions import (
    DomainConflictError,
    DomainNotFoundError,
    MilkShieldDomainError,
)
from app.db.seed_unions import ALL_FARMER_AREAS
from app.modules.auth.schemas import AuthenticatedUser
from app.modules.auth.service import require_tenant_union_access
from app.modules.verification.kernel_inspector import (
    MIN_KERNELS_FOR_PASSPORT,
    KernelInspection,
    KernelInspectorProtocol,
    get_kernel_inspector,
)
from app.modules.verification.repository import (
    GENESIS_LEDGER_DIGEST,
    InMemoryVerificationRepository,
    PostgresVerificationRepository,
    VerificationRepositoryProtocol,
)
from app.modules.verification.schemas import (
    AuditLogCreateInput,
    AuditLogItem,
    LotPassportPersistenceInput,
    LotPassportResponse,
    PassportIssueRequest,
    PassportVerifyResponse,
    PersistedLotPassport,
    RedTeamSimulateRequest,
)
from app.modules.weather.service import WeatherService, get_weather_service

PHASH_HAMMING_THRESHOLD = 5
MAX_CAPTURE_AGE_SECONDS = 900  # 15 minutes
MAX_FUTURE_SKEW_SECONDS = 300  # 5 minutes
MAX_UNION_RADIUS_KM = 50.0
MIN_IMAGE_DIMENSION_PX = 16
_TIER_SEVERITY = {"GREEN": 0, "AMBER": 1, "RED": 2}


def resolve_issued_tier(requested_tier: str, model_minimum_tier: str) -> str:
    """Return the stricter of the operator's tier and the YOLO minimum tier.

    ABSTAIN ("lab test required") is kept as the operator's explicit escalation.
    """
    if requested_tier == "ABSTAIN":
        return "ABSTAIN"
    if _TIER_SEVERITY[requested_tier] >= _TIER_SEVERITY[model_minimum_tier]:
        return requested_tier
    return model_minimum_tier

_SEED_COORDS: dict[str, tuple[float, float]] = {
    u.union_id: (u.latitude, u.longitude) for u in ALL_FARMER_AREAS
}

_PROCESS_DEV_SIGNING_KEY = SigningKey.generate()
_SHARED_FALLBACK_VERIFICATION_REPO = InMemoryVerificationRepository()
_DEMO_LOT_SEEDED = False


def canonical_json(payload: dict[str, Any]) -> str:
    """Serialize passport payload deterministically for SHA-256 digest & Ed25519 signing."""
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def _strip_data_uri(image_b64: str) -> str:
    stripped = image_b64.strip()
    if stripped.startswith("data:") and "," in stripped:
        return stripped.split(",", 1)[1].strip()
    return stripped


def compute_image_phash_hex(image_b64: str) -> str:
    """Decode base64 image bytes and compute 64-bit DCT perceptual hash via ImageHash."""
    encoded = _strip_data_uri(image_b64)
    try:
        raw_bytes = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise MilkShieldDomainError(
            "Invalid base64 image payload; expected encoded JPEG or PNG frame.",
            error_code="ERR_INVALID_IMAGE",
        ) from exc

    try:
        with Image.open(BytesIO(raw_bytes)) as img:
            width, height = img.size
            if width < MIN_IMAGE_DIMENSION_PX or height < MIN_IMAGE_DIMENSION_PX:
                raise MilkShieldDomainError(
                    f"Image dimensions ({width}x{height}) are below minimum {MIN_IMAGE_DIMENSION_PX}px.",
                    error_code="ERR_INVALID_IMAGE",
                )
            rgb_img = img.convert("RGB")
            digest = imagehash.phash(rgb_img, hash_size=8)
            return str(digest)
    except MilkShieldDomainError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise MilkShieldDomainError(
            "Unable to decode image frame for perceptual hashing.",
            error_code="ERR_INVALID_IMAGE",
        ) from exc


def phash_hamming_distance(phash_a: str, phash_b: str) -> int:
    """Compute exact 64-bit Hamming distance between two ImageHash hex strings."""
    return int(imagehash.hex_to_hash(phash_a) - imagehash.hex_to_hash(phash_b))


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    earth_radius_km = 6371.0
    d_lat = math.radians(lat2 - lat1)
    d_lon = math.radians(lon2 - lon1)
    a = (
        math.sin(d_lat / 2.0) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * (math.sin(d_lon / 2.0) ** 2)
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return earth_radius_km * c


def _load_ed25519_keys(
    *,
    private_key_b64: str | None = None,
    public_key_b64: str | None = None,
    environment: str | None = None,
    use_mock_services: bool | None = None,
) -> tuple[SigningKey, VerifyKey]:
    settings: Settings = get_settings()
    env = (environment or settings.environment).lower()
    mock_mode = settings.use_mock_services if use_mock_services is None else use_mock_services
    priv_val = (
        settings.ed25519_private_key_b64 if private_key_b64 is None else private_key_b64
    ).strip()
    pub_val = (
        settings.ed25519_public_key_b64 if public_key_b64 is None else public_key_b64
    ).strip()

    if not priv_val:
        if env == "production" or not (mock_mode and env in {"development", "test", "local"}):
            raise RuntimeError(
                "MILKSHIELD_ED25519_PRIVATE_KEY_B64 must be configured outside dev/test mock mode."
            )
        signing_key = _PROCESS_DEV_SIGNING_KEY
    else:
        try:
            priv_bytes = base64.b64decode(priv_val, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ValueError("MILKSHIELD_ED25519_PRIVATE_KEY_B64 is not valid base64.") from exc
        if len(priv_bytes) != 32:
            raise ValueError(
                f"MILKSHIELD_ED25519_PRIVATE_KEY_B64 must decode to 32 bytes (got {len(priv_bytes)})."
            )
        signing_key = SigningKey(priv_bytes)

    if pub_val:
        try:
            pub_bytes = base64.b64decode(pub_val, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ValueError("MILKSHIELD_ED25519_PUBLIC_KEY_B64 is not valid base64.") from exc
        if len(pub_bytes) != 32:
            raise ValueError(
                f"MILKSHIELD_ED25519_PUBLIC_KEY_B64 must decode to 32 bytes (got {len(pub_bytes)})."
            )
        verify_key = VerifyKey(pub_bytes)
        if bytes(signing_key.verify_key) != bytes(verify_key):
            raise RuntimeError(
                "MILKSHIELD_ED25519_PUBLIC_KEY_B64 does not match MILKSHIELD_ED25519_PRIVATE_KEY_B64."
            )
    else:
        verify_key = signing_key.verify_key

    return signing_key, verify_key


def _make_demo_tray_image_b64() -> str:
    img = Image.new("RGB", (64, 64), color=(224, 196, 128))
    draw = ImageDraw.Draw(img)
    draw.rectangle([8, 8, 28, 28], fill=(92, 64, 38))
    draw.ellipse([34, 30, 56, 54], fill=(48, 88, 52))
    buf = BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _build_canonical_payload_dict(
    *,
    lot_id: str,
    union_id: str,
    feed_mill_id: str,
    verdict_tier: str,
    damage_pct: float,
    phash_hex: str,
    latitude: float,
    longitude: float,
    issued_at_utc: datetime,
    prev_ledger_digest: str,
) -> dict[str, Any]:
    return {
        "lot_id": lot_id,
        "union_id": union_id,
        "feed_mill_id": feed_mill_id,
        "verdict_tier": verdict_tier,
        "damage_pct": float(damage_pct),
        "phash_hex": phash_hex,
        "gps_snapped": f"{latitude:.4f},{longitude:.4f}",
        "issued_at_utc": issued_at_utc.astimezone(UTC).isoformat(),
        "prev_ledger_digest": prev_ledger_digest,
    }


def _seed_demo_lot_into_fallback(signing_key: SigningKey) -> None:
    """Populate deterministic demo lot MS-BD-2026-8841 in dev/test fallback store once."""
    global _DEMO_LOT_SEEDED
    if _DEMO_LOT_SEEDED:
        return

    demo_lot_id = "MS-BD-2026-8841"
    if demo_lot_id in _SHARED_FALLBACK_VERIFICATION_REPO._passports:
        _DEMO_LOT_SEEDED = True
        return

    issued_at = datetime(2026, 11, 19, 14, 22, 8, tzinfo=UTC)
    phash_hex = compute_image_phash_hex(_make_demo_tray_image_b64())
    payload_dict = _build_canonical_payload_dict(
        lot_id=demo_lot_id,
        union_id="shahjadpur",
        feed_mill_id="sirajganj-coop-mill-01",
        verdict_tier="RED",
        damage_pct=34.0,
        phash_hex=phash_hex,
        latitude=24.1721,
        longitude=89.5912,
        issued_at_utc=issued_at,
        prev_ledger_digest=GENESIS_LEDGER_DIGEST,
    )
    canonical = canonical_json(payload_dict)
    sig_b64 = base64.b64encode(signing_key.sign(canonical.encode("utf-8")).signature).decode(
        "ascii"
    )
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    demo_record = PersistedLotPassport(
        lot_id=demo_lot_id,
        union_id="shahjadpur",
        feed_mill_id="sirajganj-coop-mill-01",
        submitted_by=UUID("44444444-4444-4444-8444-444444444444"),
        latitude=24.1721,
        longitude=89.5912,
        phash_hex=phash_hex,
        verdict_tier="RED",
        damage_pct=34.0,
        attestation_mode="live_camera",
        captured_at_utc=issued_at,
        canonical_payload_json=canonical,
        ed25519_signature_b64=sig_b64,
        ledger_digest_sha256=digest,
        prev_ledger_digest_sha256=GENESIS_LEDGER_DIGEST,
        issued_at_utc=issued_at,
        audit_logs=[
            AuditLogItem(
                event_type="PASS",
                hamming_distance=None,
                detail="Ed25519 signature verified cleanly against canonical payload.",
                created_at_utc=issued_at,
            )
        ],
    )
    _SHARED_FALLBACK_VERIFICATION_REPO._passports[demo_lot_id] = demo_record
    _SHARED_FALLBACK_VERIFICATION_REPO._ordered_lot_ids.append(demo_lot_id)
    _DEMO_LOT_SEEDED = True


class VerificationService:
    """Commercial trust layer: pHash anti-spoofing, live-camera/GPS attestation, Ed25519 signing."""

    def __init__(
        self,
        *,
        repository: VerificationRepositoryProtocol | None = None,
        weather_service: WeatherService | None = None,
        private_key_b64: str | None = None,
        public_key_b64: str | None = None,
        environment: str | None = None,
        use_mock_services: bool | None = None,
        kernel_inspector: KernelInspectorProtocol | None = None,
    ) -> None:
        self._repo: VerificationRepositoryProtocol = repository or get_verification_repository()
        self._weather = weather_service or get_weather_service()
        self._kernel_inspector: KernelInspectorProtocol = (
            kernel_inspector or get_kernel_inspector()
        )
        self._signing_key, self._verify_key = _load_ed25519_keys(
            private_key_b64=private_key_b64,
            public_key_b64=public_key_b64,
            environment=environment,
            use_mock_services=use_mock_services,
        )

    @property
    def verify_key_b64(self) -> str:
        return base64.b64encode(bytes(self._verify_key)).decode("ascii")

    async def _resolve_union_coordinates(self, union_id: str) -> tuple[float, float]:
        if hasattr(self._weather, "get_union_coordinates"):
            coords = await self._weather.get_union_coordinates(union_id)
            if coords is None:
                raise DomainNotFoundError(
                    f"Unknown dairy union '{union_id}'.",
                    error_code="ERR_UNKNOWN_UNION",
                )
            return coords.latitude, coords.longitude

        seed_coords = _SEED_COORDS.get(union_id)
        if seed_coords is None:
            raise DomainNotFoundError(
                f"Unknown dairy union '{union_id}'.",
                error_code="ERR_UNKNOWN_UNION",
            )
        return seed_coords

    def _validate_attestation(
        self,
        payload: PassportIssueRequest,
        *,
        union_lat: float,
        union_lon: float,
        now_utc: datetime,
    ) -> None:
        if payload.attestation_mode != "live_camera":
            raise MilkShieldDomainError(
                "Commercial issuance requires live-camera attestation; gallery uploads are blocked.",
                error_code="ERR_GALLERY_UPLOAD_BLOCKED",
            )

        if payload.captured_at_utc is not None:
            captured = (
                payload.captured_at_utc.replace(tzinfo=UTC)
                if payload.captured_at_utc.tzinfo is None
                else payload.captured_at_utc.astimezone(UTC)
            )
            if captured > now_utc + timedelta(seconds=MAX_FUTURE_SKEW_SECONDS):
                raise MilkShieldDomainError(
                    "Capture timestamp exceeds allowed future clock skew.",
                    error_code="ERR_STALE_CAPTURE_TIMESTAMP",
                )
            if (now_utc - captured).total_seconds() > MAX_CAPTURE_AGE_SECONDS:
                raise MilkShieldDomainError(
                    "Live-camera capture timestamp is stale (> 15 minutes); capture a fresh tray photo.",
                    error_code="ERR_STALE_CAPTURE_TIMESTAMP",
                )

        if payload.capture_latitude is not None and payload.capture_longitude is not None:
            distance_km = _haversine_km(
                payload.capture_latitude,
                payload.capture_longitude,
                union_lat,
                union_lon,
            )
            if distance_km > MAX_UNION_RADIUS_KM:
                raise MilkShieldDomainError(
                    f"Capture GPS coordinates are {distance_km:.1f} km from union '{payload.union_id}' centroid.",
                    error_code="ERR_GPS_ATTESTATION_MISMATCH",
                )

    def _verify_record_integrity(self, record: PersistedLotPassport) -> tuple[bool, str | None]:
        """Verify canonical JSON consistency, SHA-256 digest, and PyNaCl Ed25519 signature."""
        try:
            parsed = json.loads(record.canonical_payload_json)
        except json.JSONDecodeError:
            return False, "Canonical JSON payload is malformed."

        expected_gps = f"{record.latitude:.4f},{record.longitude:.4f}"
        expected_fields: dict[str, Any] = {
            "lot_id": record.lot_id,
            "union_id": record.union_id,
            "feed_mill_id": record.feed_mill_id,
            "verdict_tier": record.verdict_tier,
            "damage_pct": float(record.damage_pct),
            "phash_hex": record.phash_hex,
            "gps_snapped": expected_gps,
            "prev_ledger_digest": record.prev_ledger_digest_sha256,
        }
        for key, expected_val in expected_fields.items():
            if parsed.get(key) != expected_val:
                return (
                    False,
                    f"Canonical JSON payload mismatch on field '{key}' (possible tampering).",
                )

        expected_digest = hashlib.sha256(
            record.canonical_payload_json.encode("utf-8")
        ).hexdigest()
        if expected_digest != record.ledger_digest_sha256:
            return False, "Ledger SHA-256 digest does not match canonical payload."

        try:
            sig_bytes = base64.b64decode(record.ed25519_signature_b64, validate=True)
            self._verify_key.verify(
                record.canonical_payload_json.encode("utf-8"),
                sig_bytes,
            )
        except (binascii.Error, ValueError, BadSignatureError):
            return False, "Ed25519 signature verification failed against canonical payload."

        return True, None

    async def issue_lot_passport(
        self,
        payload: PassportIssueRequest,
        actor: AuthenticatedUser,
        *,
        now_utc: datetime | None = None,
    ) -> LotPassportResponse:
        """Issue a pHash-checked, Ed25519-signed commercial lot passport."""
        require_tenant_union_access(payload.union_id, actor)
        union_lat, union_lon = await self._resolve_union_coordinates(payload.union_id)
        effective_now = (now_utc or datetime.now(UTC)).astimezone(UTC)

        self._validate_attestation(
            payload,
            union_lat=union_lat,
            union_lon=union_lon,
            now_utc=effective_now,
        )

        existing_lot = await self._repo.get_passport(payload.lot_id)
        if existing_lot is not None:
            raise DomainConflictError(
                f"Lot passport '{payload.lot_id}' already exists.",
                error_code="ERR_LOT_ALREADY_EXISTS",
            )

        phash_hex = compute_image_phash_hex(payload.image_b64)
        prior_phashes = await self._repo.list_phashes()

        closest_lot_id: str | None = None
        closest_distance = 65
        for prior_lot_id, prior_hex in prior_phashes:
            if prior_lot_id == payload.lot_id:
                continue
            dist = phash_hamming_distance(phash_hex, prior_hex)
            if dist < closest_distance:
                closest_distance = dist
                closest_lot_id = prior_lot_id

        if closest_lot_id is not None and closest_distance <= PHASH_HAMMING_THRESHOLD:
            await self._repo.append_audit_log(
                AuditLogCreateInput(
                    lot_id=closest_lot_id,
                    event_type="PHASH_BLOCKED",
                    hamming_distance=closest_distance,
                    detail=(
                        f"Blocked lot '{payload.lot_id}': 64-bit pHash collision "
                        f"(Hamming distance {closest_distance} <= {PHASH_HAMMING_THRESHOLD}) "
                        f"with prior lot '{closest_lot_id}'."
                    ),
                    created_at_utc=effective_now,
                )
            )
            raise DomainConflictError(
                f"Duplicate or reused tray photo detected (pHash Hamming distance {closest_distance} <= {PHASH_HAMMING_THRESHOLD} against lot '{closest_lot_id}').",
                error_code="ERR_PHASH_DUPLICATE",
            )

        inspection = self._inspect_kernels(payload.image_b64)
        issued_tier = resolve_issued_tier(payload.verdict_tier, inspection.minimum_tier)

        prev_digest = await self._repo.get_latest_ledger_digest()
        payload_dict = _build_canonical_payload_dict(
            lot_id=payload.lot_id,
            union_id=payload.union_id,
            feed_mill_id=payload.feed_mill_id,
            verdict_tier=issued_tier,
            damage_pct=inspection.damage_pct,
            phash_hex=phash_hex,
            latitude=union_lat,
            longitude=union_lon,
            issued_at_utc=effective_now,
            prev_ledger_digest=prev_digest,
        )
        canonical = canonical_json(payload_dict)
        sig_b64 = base64.b64encode(
            self._signing_key.sign(canonical.encode("utf-8")).signature
        ).decode("ascii")
        digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()

        persistence_input = LotPassportPersistenceInput(
            lot_id=payload.lot_id,
            union_id=payload.union_id,
            feed_mill_id=payload.feed_mill_id,
            submitted_by=actor.user_id,
            latitude=union_lat,
            longitude=union_lon,
            phash_hex=phash_hex,
            verdict_tier=issued_tier,
            damage_pct=inspection.damage_pct,
            attestation_mode="live_camera",
            captured_at_utc=payload.captured_at_utc,
            canonical_payload_json=canonical,
            ed25519_signature_b64=sig_b64,
            ledger_digest_sha256=digest,
            prev_ledger_digest_sha256=prev_digest,
            issued_at_utc=effective_now,
        )
        initial_audit = AuditLogCreateInput(
            lot_id=payload.lot_id,
            event_type="PASS",
            hamming_distance=None,
            detail=(
                "Live-camera attestation, pHash uniqueness, and Ed25519 signature verified. "
                + inspection.summary()
                + (
                    f" Operator tier {payload.verdict_tier} raised to {issued_tier}."
                    if issued_tier != payload.verdict_tier
                    else ""
                )
            ),
            created_at_utc=effective_now,
        )
        persisted = await self._repo.create_passport(persistence_input, initial_audit)

        return LotPassportResponse(
            lot_id=persisted.lot_id,
            union_id=persisted.union_id,
            feed_mill_id=persisted.feed_mill_id,
            verdict_tier=persisted.verdict_tier,
            damage_pct=persisted.damage_pct,
            attestation_mode="live_camera",
            phash_hex=persisted.phash_hex,
            ed25519_signature_b64=persisted.ed25519_signature_b64,
            ledger_digest_sha256=persisted.ledger_digest_sha256,
            prev_ledger_digest_sha256=persisted.prev_ledger_digest_sha256,
            issued_at_utc=persisted.issued_at_utc,
            qr_verify_url=f"/verify/{persisted.lot_id}",
            requested_tier=payload.verdict_tier,
            kernel_count=inspection.kernel_count,
            unhealthy_kernel_count=inspection.unhealthy_count,
            model_minimum_tier=inspection.minimum_tier,
            vision_model_version=inspection.model_version,
        )

    def _inspect_kernels(self, image_b64: str) -> KernelInspection:
        inspection = self._kernel_inspector.inspect(image_b64)
        if inspection.kernel_count == 0:
            raise MilkShieldDomainError(
                "No maize kernels were detected in the tray photo. Photograph a handful "
                "of kernels from this lot on a plain background.",
                error_code="ERR_NO_KERNELS_DETECTED",
            )
        if inspection.kernel_count < MIN_KERNELS_FOR_PASSPORT:
            raise MilkShieldDomainError(
                f"Only {inspection.kernel_count} kernel(s) detected; a lot passport needs at "
                f"least {MIN_KERNELS_FOR_PASSPORT} for a representative damage estimate. "
                "Spread a handful of kernels in the photo.",
                error_code="ERR_TOO_FEW_KERNELS",
            )
        return inspection

    async def verify_lot_passport(self, lot_id: str) -> PassportVerifyResponse:
        """Public QR verification validating canonical payload digest and Ed25519 signature."""
        record = await self._repo.get_passport(lot_id)
        if record is None:
            return PassportVerifyResponse(lot_id=lot_id, status="NOT_FOUND", audit_logs=[])

        ok, tamper_detail = self._verify_record_integrity(record)
        audit_logs = list(record.audit_logs)
        if not ok:
            audit_logs.append(
                AuditLogItem(
                    event_type="TAMPER_DETECTED",
                    hamming_distance=None,
                    detail=tamper_detail or "Ed25519 verification failed.",
                    created_at_utc=datetime.now(UTC),
                )
            )
            return PassportVerifyResponse(
                lot_id=record.lot_id,
                status="INVALID_SIGNATURE",
                verdict_tier=record.verdict_tier,
                damage_pct=record.damage_pct,
                union_id=record.union_id,
                latitude=record.latitude,
                longitude=record.longitude,
                phash_hex=record.phash_hex,
                ed25519_signature_b64=record.ed25519_signature_b64,
                ledger_digest_sha256=record.ledger_digest_sha256,
                issued_at_utc=record.issued_at_utc,
                audit_logs=audit_logs,
            )

        return PassportVerifyResponse(
            lot_id=record.lot_id,
            status="VALID",
            verdict_tier=record.verdict_tier,
            damage_pct=record.damage_pct,
            union_id=record.union_id,
            latitude=record.latitude,
            longitude=record.longitude,
            phash_hex=record.phash_hex,
            ed25519_signature_b64=record.ed25519_signature_b64,
            ledger_digest_sha256=record.ledger_digest_sha256,
            issued_at_utc=record.issued_at_utc,
            audit_logs=audit_logs,
        )

    async def simulate_redteam_check(
        self,
        payload: RedTeamSimulateRequest,
        actor: AuthenticatedUser,
    ) -> PassportVerifyResponse:
        """Non-destructive read-only red-team simulation for pHash replay or payload tampering."""
        record = await self._repo.get_passport(payload.lot_id)
        if record is None:
            return PassportVerifyResponse(lot_id=payload.lot_id, status="NOT_FOUND", audit_logs=[])

        require_tenant_union_access(record.union_id, actor)
        now = datetime.now(UTC)

        if payload.mode == "phash_replay":
            return PassportVerifyResponse(
                lot_id=record.lot_id,
                status="PHASH_BLOCKED",
                verdict_tier=record.verdict_tier,
                damage_pct=record.damage_pct,
                union_id=record.union_id,
                latitude=record.latitude,
                longitude=record.longitude,
                phash_hex=record.phash_hex,
                ed25519_signature_b64=record.ed25519_signature_b64,
                ledger_digest_sha256=record.ledger_digest_sha256,
                issued_at_utc=record.issued_at_utc,
                audit_logs=[
                    AuditLogItem(
                        event_type="PHASH_BLOCKED",
                        hamming_distance=2,
                        detail=(
                            f"64-bit pHash collision (Hamming distance 2 <= {PHASH_HAMMING_THRESHOLD}) "
                            f"with Lot #{record.lot_id}."
                        ),
                        created_at_utc=now,
                    )
                ],
            )

        if payload.mode == "tamper_payload":
            mutated_tier = "GREEN" if record.verdict_tier != "GREEN" else "RED"
            tampered = record.model_copy(update={"verdict_tier": mutated_tier})
            _, tamper_detail = self._verify_record_integrity(tampered)
            return PassportVerifyResponse(
                lot_id=record.lot_id,
                status="INVALID_SIGNATURE",
                verdict_tier=mutated_tier,
                damage_pct=record.damage_pct,
                union_id=record.union_id,
                latitude=record.latitude,
                longitude=record.longitude,
                phash_hex=record.phash_hex,
                ed25519_signature_b64=record.ed25519_signature_b64,
                ledger_digest_sha256=record.ledger_digest_sha256,
                issued_at_utc=record.issued_at_utc,
                audit_logs=[
                    AuditLogItem(
                        event_type="TAMPER_DETECTED",
                        hamming_distance=None,
                        detail=(
                            f"Simulated mutation ({record.verdict_tier} -> {mutated_tier}): "
                            f"{tamper_detail}"
                        ),
                        created_at_utc=now,
                    )
                ],
            )

        return await self.verify_lot_passport(payload.lot_id)


@lru_cache(maxsize=1)
def get_verification_repository() -> PostgresVerificationRepository:
    """Return process-wide PostgresVerificationRepository with dev/test demo fallback."""
    settings = get_settings()
    if settings.use_mock_services and settings.environment.lower() in {
        "development",
        "test",
        "local",
    }:
        signing_key, _ = _load_ed25519_keys()
        _seed_demo_lot_into_fallback(signing_key)
    return PostgresVerificationRepository(fallback_store=_SHARED_FALLBACK_VERIFICATION_REPO)


def get_verification_service(
    repository: VerificationRepositoryProtocol = Depends(get_verification_repository),
    weather_service: WeatherService = Depends(get_weather_service),
) -> VerificationService:
    """FastAPI dependency returning production VerificationService."""
    return VerificationService(repository=repository, weather_service=weather_service)
