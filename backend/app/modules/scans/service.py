"""Production ScanService: validation, fail-safe abstention, Weather->Kinetics->Advisory, PostGIS persistence."""

from __future__ import annotations

from datetime import UTC, datetime
from functools import lru_cache
from typing import Literal
from uuid import UUID

from fastapi import Depends

from app.core.exceptions import DomainConflictError
from app.db.seed_unions import BANGLADESH_DAIRY_UNIONS
from app.modules.advisory.service import AdvisoryService, get_advisory_service
from app.modules.auth.rate_limit import SlidingWindowRateLimiter
from app.modules.auth.service import validate_anonymous_device_context
from app.modules.kinetics.schemas import KineticsInput
from app.modules.kinetics.service import KineticsService, get_kinetics_service
from app.modules.scans.repository import (
    InMemoryScanRepository,
    PostgresScanRepository,
    ScanRepositoryProtocol,
)
from app.modules.scans.schemas import (
    BatchSyncRequest,
    BatchSyncResponse,
    PersistedScanRecord,
    ScanCreateRequest,
    ScanPersistenceRecord,
    ScanResponse,
    VisionRejectionReason,
    VisionSummaryInput,
)
from app.modules.weather.schemas import UnionWeatherSeries
from app.modules.weather.service import WeatherService, get_weather_service

MIN_LAPLACIAN_VARIANCE = 50.0
MIN_MEAN_LUMINANCE = 40.0
MAX_MEAN_LUMINANCE = 235.0
MIN_VISION_CONFIDENCE = 0.45

_SEED_COORDS: dict[str, tuple[float, float]] = {
    u.union_id: (u.latitude, u.longitude) for u in BANGLADESH_DAIRY_UNIONS
}

_SHARED_FALLBACK_SCAN_REPO = InMemoryScanRepository()


def _evaluate_vision_gate(
    vision: VisionSummaryInput,
) -> tuple[Literal["OK", "ABSTAIN"], bool, VisionRejectionReason | None, str | None]:
    """Enforce fail-safe vision abstention on blur, poor lighting, low confidence, or ABSTAIN."""
    inferred_reason: VisionRejectionReason | None = vision.rejection_reason
    if inferred_reason is None:
        if (
            vision.laplacian_variance is not None
            and vision.laplacian_variance < MIN_LAPLACIAN_VARIANCE
        ):
            inferred_reason = "BLUR"
        elif vision.mean_luminance is not None and vision.mean_luminance < MIN_MEAN_LUMINANCE:
            inferred_reason = "UNDEREXPOSED"
        elif vision.mean_luminance is not None and vision.mean_luminance > MAX_MEAN_LUMINANCE:
            inferred_reason = "OVEREXPOSED"

    low_confidence = (
        vision.confidence_score is not None and vision.confidence_score < MIN_VISION_CONFIDENCE
    )
    failed = (
        vision.status == "ABSTAIN"
        or not vision.quality_passed
        or inferred_reason is not None
        or low_confidence
    )
    if not failed:
        return "OK", True, None, None

    advisory_reason: str = (
        inferred_reason
        if inferred_reason is not None
        else ("LOW_CONFIDENCE" if low_confidence else "VISION_QUALITY_FAILED")
    )
    return "ABSTAIN", False, inferred_reason, advisory_reason


def _persisted_to_response(
    record: PersistedScanRecord,
    advisory_service: AdvisoryService,
) -> ScanResponse:
    verdict = advisory_service.get_registry().scripts[record.advisory_script_id]
    return ScanResponse(
        client_scan_uuid=record.client_scan_uuid,
        union_id=record.union_id,
        kinetics=record.kinetics_snapshot,
        advisory=verdict,
        photo_retained=record.photo_retained,
        synced_at_utc=record.created_at_utc,
    )


class ScanService:
    """Production scan orchestration service (Weather -> Kinetics -> Advisory -> PostGIS)."""

    def __init__(
        self,
        weather_service: WeatherService,
        kinetics_service: KineticsService,
        advisory_service: AdvisoryService,
        repository: ScanRepositoryProtocol | None = None,
        rate_limiter: SlidingWindowRateLimiter | None = None,
    ) -> None:
        self._weather = weather_service
        self._kinetics = kinetics_service
        self._advisory = advisory_service
        self._repo: ScanRepositoryProtocol = repository or get_scan_repository()
        self._rate_limiter = rate_limiter

    async def _resolve_union_coordinates(self, union_id: str) -> tuple[bool, float, float]:
        if hasattr(self._weather, "get_union_coordinates"):
            coords = await self._weather.get_union_coordinates(union_id)
            if coords is None:
                return False, 0.0, 0.0
            return True, coords.latitude, coords.longitude

        if hasattr(self._weather, "union_exists"):
            exists = bool(await self._weather.union_exists(union_id))
        else:
            exists = union_id in _SEED_COORDS
        if not exists:
            return False, 0.0, 0.0
        lat, lon = _SEED_COORDS.get(union_id, (23.8103, 90.4125))
        return True, lat, lon

    def _build_persistence_record(
        self,
        payload: ScanCreateRequest,
        *,
        latitude: float,
        longitude: float,
        weather: UnionWeatherSeries,
        now_utc: datetime,
    ) -> ScanPersistenceRecord:
        v_status, q_passed, k_rejection, adv_quality_reason = _evaluate_vision_gate(
            payload.vision_summary
        )
        kinetics = self._kinetics.simulate_risk(
            KineticsInput(
                union_id=payload.union_id,
                feed_type=payload.feed_type,
                damaged_kernel_pct=payload.vision_summary.damaged_kernel_pct,
                days_stored=payload.days_stored,
                intervention=payload.intervention,
                vision_status=v_status,
                vision_quality_passed=q_passed,
                vision_rejection_reason=k_rejection,
            ),
            weather,
        )
        advisory = self._advisory.resolve_advisory(
            vision_status=v_status,
            quality_reason=adv_quality_reason,
            kinetics=kinetics,
        )

        # Privacy invariant: drop raw photo bytes unless opt-in is explicitly True.
        opt_in_photo: str | None = None
        if payload.share_photo_opt_in and payload.photo_b64 and payload.photo_b64.strip():
            opt_in_photo = payload.photo_b64.strip()

        return ScanPersistenceRecord(
            client_scan_uuid=payload.client_scan_uuid,
            device_client_id=payload.device_client_id,
            union_id=payload.union_id,
            latitude=latitude,
            longitude=longitude,
            risk_date=now_utc.date(),
            feed_type=payload.feed_type,
            damaged_kernel_pct=payload.vision_summary.damaged_kernel_pct,
            days_stored=payload.days_stored,
            intervention=payload.intervention,
            vision_status=v_status,
            quality_passed=q_passed,
            rejection_reason=k_rejection,
            laplacian_variance=payload.vision_summary.laplacian_variance,
            mean_luminance=payload.vision_summary.mean_luminance,
            damaged_kernel_count=payload.vision_summary.damaged_kernel_count,
            total_kernel_count=payload.vision_summary.total_kernel_count,
            vision_confidence_score=payload.vision_summary.confidence_score,
            projected_afm1_ng_l=kinetics.projected_milk_afm1_ng_l,
            risk_score=kinetics.risk_score,
            days_to_high_risk=kinetics.days_to_high_risk,
            risk_tier=advisory.tier,
            advisory_script_id=advisory.script_id,
            share_photo_opt_in=payload.share_photo_opt_in,
            opt_in_photo_b64=opt_in_photo,
            kinetics_snapshot=kinetics,
            created_at_utc=now_utc,
        )

    async def process_scan(
        self,
        payload: ScanCreateRequest,
        client_ip: str = "127.0.0.1",
        *,
        rate_limiter: SlidingWindowRateLimiter | None = None,
    ) -> ScanResponse:
        """Validate, score, and persist a single farmer feed scan idempotently."""
        active_limiter = rate_limiter or self._rate_limiter
        union_ok, latitude, longitude = await self._resolve_union_coordinates(payload.union_id)
        validate_anonymous_device_context(
            device_client_id=payload.device_client_id,
            client_scan_uuid=payload.client_scan_uuid,
            union_id=payload.union_id,
            union_exists=union_ok,
            client_ip=client_ip,
            rate_limiter=active_limiter,
            units=1,
        )

        existing = await self._repo.get_by_client_scan_uuid(payload.client_scan_uuid)
        if existing is not None:
            if (
                existing.union_id != payload.union_id
                or existing.device_client_id != payload.device_client_id
            ):
                raise DomainConflictError(
                    f"Scan UUID '{payload.client_scan_uuid}' is already registered to a different union or device.",
                    error_code="ERR_SCAN_CONFLICT",
                )
            return _persisted_to_response(existing, self._advisory)

        weather = await self._weather.get_union_weather_series(union_id=payload.union_id)
        now_utc = datetime.now(UTC)
        record = self._build_persistence_record(
            payload,
            latitude=latitude,
            longitude=longitude,
            weather=weather,
            now_utc=now_utc,
        )
        persisted = await self._repo.save_scan(record)
        return _persisted_to_response(persisted, self._advisory)

    async def batch_sync_offline_scans(
        self,
        payload: BatchSyncRequest,
        client_ip: str = "127.0.0.1",
        *,
        rate_limiter: SlidingWindowRateLimiter | None = None,
    ) -> BatchSyncResponse:
        """Idempotently validate, score, and batch-persist queued offline scans."""
        active_limiter = rate_limiter or self._rate_limiter

        seen_by_uuid: dict[UUID, ScanCreateRequest] = {}
        unique_items: list[ScanCreateRequest] = []
        for item in payload.items:
            prior = seen_by_uuid.get(item.client_scan_uuid)
            if prior is not None:
                if (
                    prior.union_id != item.union_id
                    or prior.device_client_id != item.device_client_id
                ):
                    raise DomainConflictError(
                        f"Conflicting duplicate scan UUID '{item.client_scan_uuid}' in sync batch.",
                        error_code="ERR_SCAN_CONFLICT",
                    )
                continue
            seen_by_uuid[item.client_scan_uuid] = item
            unique_items.append(item)

        coord_cache: dict[str, tuple[bool, float, float]] = {}
        for item in unique_items:
            if item.union_id not in coord_cache:
                coord_cache[item.union_id] = await self._resolve_union_coordinates(item.union_id)
            union_ok, _, _ = coord_cache[item.union_id]
            validate_anonymous_device_context(
                device_client_id=item.device_client_id,
                client_scan_uuid=item.client_scan_uuid,
                union_id=item.union_id,
                union_exists=union_ok,
                client_ip=client_ip,
                rate_limiter=active_limiter,
                units=1,
            )

        existing_map = await self._repo.get_by_client_scan_uuids(
            [item.client_scan_uuid for item in unique_items]
        )
        weather_cache: dict[str, UnionWeatherSeries] = {}
        new_records: list[ScanPersistenceRecord] = []
        now_utc = datetime.now(UTC)

        for item in unique_items:
            existing = existing_map.get(item.client_scan_uuid)
            if existing is not None:
                if (
                    existing.union_id != item.union_id
                    or existing.device_client_id != item.device_client_id
                ):
                    raise DomainConflictError(
                        f"Scan UUID '{item.client_scan_uuid}' is already registered to a different union or device.",
                        error_code="ERR_SCAN_CONFLICT",
                    )
                continue

            if item.union_id not in weather_cache:
                weather_cache[item.union_id] = await self._weather.get_union_weather_series(
                    union_id=item.union_id
                )
            _, latitude, longitude = coord_cache[item.union_id]
            new_records.append(
                self._build_persistence_record(
                    item,
                    latitude=latitude,
                    longitude=longitude,
                    weather=weather_cache[item.union_id],
                    now_utc=now_utc,
                )
            )

        saved_by_uuid: dict[UUID, PersistedScanRecord] = dict(existing_map)
        if new_records:
            persisted_batch = await self._repo.save_scans_batch(new_records)
            for persisted in persisted_batch:
                saved_by_uuid[persisted.client_scan_uuid] = persisted

        results = [
            _persisted_to_response(saved_by_uuid[item.client_scan_uuid], self._advisory)
            for item in unique_items
        ]
        return BatchSyncResponse(processed_count=len(results), results=results)


@lru_cache(maxsize=1)
def get_scan_repository() -> PostgresScanRepository:
    """Return process-wide PostgresScanRepository with shared dev/test fallback store."""
    return PostgresScanRepository(fallback_store=_SHARED_FALLBACK_SCAN_REPO)


def get_scan_service(
    weather_service: WeatherService = Depends(get_weather_service),
    kinetics_service: KineticsService = Depends(get_kinetics_service),
    advisory_service: AdvisoryService = Depends(get_advisory_service),
    repository: ScanRepositoryProtocol = Depends(get_scan_repository),
) -> ScanService:
    """FastAPI dependency returning production ScanService wired via module boundaries."""
    return ScanService(
        weather_service=weather_service,
        kinetics_service=kinetics_service,
        advisory_service=advisory_service,
        repository=repository,
    )
