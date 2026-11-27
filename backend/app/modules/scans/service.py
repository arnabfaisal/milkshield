"""Scans service interface and Phase 1 deterministic mock orchestration."""

from __future__ import annotations

from datetime import UTC, datetime

from app.modules.advisory.service import AdvisoryService, get_advisory_service
from app.modules.kinetics.schemas import KineticsInput
from app.modules.kinetics.service import KineticsService, get_kinetics_service
from app.modules.scans.schemas import (
    BatchSyncRequest,
    BatchSyncResponse,
    ScanCreateRequest,
    ScanResponse,
)
from app.modules.weather.service import WeatherService, get_weather_service


class MockScanService:
    """Phase 1 scan orchestration adapter using Weather/Kinetics/Advisory services.

    TODO(phase-2): Add PostGIS FeedScan repository idempotency and per-device rate limiting.
    """

    def __init__(
        self,
        weather_service: WeatherService,
        kinetics_service: KineticsService,
        advisory_service: AdvisoryService,
    ) -> None:
        self._weather = weather_service
        self._kinetics = kinetics_service
        self._advisory = advisory_service

    async def process_scan(self, payload: ScanCreateRequest, client_ip: str = "127.0.0.1") -> ScanResponse:
        _ = client_ip
        # Privacy invariant: drop raw photo payload unless opt-in is explicitly True
        photo_retained = bool(payload.share_photo_opt_in and payload.photo_b64)

        weather = await self._weather.get_union_weather_series(union_id=payload.union_id)
        kinetics = self._kinetics.simulate_risk(
            KineticsInput(
                union_id=payload.union_id,
                feed_type=payload.feed_type,
                damaged_kernel_pct=payload.vision_summary.damaged_kernel_pct,
                days_stored=payload.days_stored,
                intervention=payload.intervention,
                vision_status=payload.vision_summary.status,
                vision_quality_passed=payload.vision_summary.quality_passed,
                vision_rejection_reason=payload.vision_summary.rejection_reason,
            ),
            weather,
        )
        advisory = self._advisory.resolve_advisory(
            vision_status=payload.vision_summary.status,
            quality_reason=payload.vision_summary.rejection_reason
            if not payload.vision_summary.quality_passed
            else None,
            kinetics=kinetics,
        )
        return ScanResponse(
            client_scan_uuid=payload.client_scan_uuid,
            union_id=payload.union_id,
            kinetics=kinetics,
            advisory=advisory,
            photo_retained=photo_retained,
            synced_at_utc=datetime.now(UTC),
        )

    async def batch_sync_offline_scans(
        self, payload: BatchSyncRequest, client_ip: str = "127.0.0.1"
    ) -> BatchSyncResponse:
        seen_uuids: set[str] = set()
        results: list[ScanResponse] = []
        for item in payload.items:
            key = str(item.client_scan_uuid)
            if key in seen_uuids:
                continue
            seen_uuids.add(key)
            results.append(await self.process_scan(item, client_ip=client_ip))
        return BatchSyncResponse(processed_count=len(results), results=results)


def get_scan_service() -> MockScanService:
    """Dependency returning MockScanService wired with module services."""
    return MockScanService(
        weather_service=get_weather_service(),
        kinetics_service=get_kinetics_service(),
        advisory_service=get_advisory_service(),
    )
