"""Production DashboardService: PostGIS village aggregation, ELISA calibration, and Bangla alerts."""

from __future__ import annotations

from datetime import UTC, datetime
from functools import lru_cache
from typing import NamedTuple
from uuid import UUID

from app.core.alert_gateway import AlertDeliveryGateway, DeterministicAlertGateway
from app.core.exceptions import DomainNotFoundError, MilkShieldDomainError
from app.modules.advisory.schemas import AdvisoryTier
from app.modules.advisory.service import AdvisoryService, get_advisory_service
from app.modules.auth.schemas import AuthenticatedUser
from app.modules.auth.service import require_tenant_union_access
from app.modules.dashboard.repository import (
    DashboardRepositoryProtocol,
    InMemoryDashboardRepository,
    PostgresDashboardRepository,
)
from app.modules.dashboard.schemas import (
    AlertDispatchesResponse,
    AlertDispatchPersistenceInput,
    AlertDispatchRequest,
    AlertDispatchResponse,
    DashboardKpis,
    DashboardOverviewResponse,
    LabCalibrationPersistenceInput,
    LabCalibrationRecord,
    LabRecordCreate,
    LabRecordsResponse,
    LabResultCreate,
    UnionAggregateRow,
    VillageRiskSummary,
)
from app.modules.kinetics.constants import (
    ASSAY_RELIABILITY_WEIGHTS,
    EU_AFM1_LIMIT_NG_L,
    FATTAH_HABIB_2026_DEFAULT_BASELINE_AFM1_NG_L,
    HIGH_RISK_AFM1_THRESHOLD_NG_L,
    UNION_BASELINE_AFM1_NG_L,
)
from app.modules.kinetics.service import KineticsService, get_kinetics_service

_SHARED_FALLBACK_DASHBOARD_REPO = InMemoryDashboardRepository()


class _UnionBaselineProfile(NamedTuple):
    damage_pct: float
    rh_pct: float
    temp_c: float
    lab_note: str


_UNION_BASELINE_PROFILES: dict[str, _UnionBaselineProfile] = {
    "shahjadpur": _UnionBaselineProfile(
        damage_pct=31.0,
        rh_pct=85.0,
        temp_c=32.0,
        lab_note="Pending Lab Verification",
    ),
    "bera": _UnionBaselineProfile(
        damage_pct=26.0,
        rh_pct=83.0,
        temp_c=31.0,
        lab_note="108 ng/L (ELISA • 3d ago)",
    ),
    "sirajdikhan": _UnionBaselineProfile(
        damage_pct=16.0,
        rh_pct=78.0,
        temp_c=30.0,
        lab_note="64 ng/L (Strip • 4d ago)",
    ),
    "savar": _UnionBaselineProfile(
        damage_pct=14.0,
        rh_pct=76.0,
        temp_c=29.0,
        lab_note="58 ng/L (Strip • 5d ago)",
    ),
    "patiya": _UnionBaselineProfile(
        damage_pct=11.0,
        rh_pct=74.0,
        temp_c=28.0,
        lab_note="39 ng/L (ELISA • 6d ago)",
    ),
    "sherpur": _UnionBaselineProfile(
        damage_pct=3.0,
        rh_pct=54.0,
        temp_c=24.0,
        lab_note="12 ng/L (ELISA • 2d ago)",
    ),
}

_DEFAULT_BASELINE_PROFILE = _UnionBaselineProfile(
    damage_pct=12.0,
    rh_pct=75.0,
    temp_c=29.0,
    lab_note="Pending Lab Verification",
)

# Risk-mitigation directives (never claim feed or milk is toxin-free or 100% safe)
_RECOMMENDED_ACTION_BY_TIER: dict[AdvisoryTier, str] = {
    "RED": "Immediate ELISA + Hold Milking Feed",
    "AMBER": "Spot Strip Test Within 48h + Sun-Dry",
    "GREEN": "Routine Monsoon Monitoring • Keep Feed Dry",
    "ABSTAIN": "Retake Feed Photo or Run Collection-Point Strip Test",
}


def _tier_from_afm1(afm1: float) -> AdvisoryTier:
    if afm1 >= HIGH_RISK_AFM1_THRESHOLD_NG_L:
        return "RED"
    if afm1 >= EU_AFM1_LIMIT_NG_L:
        return "AMBER"
    return "GREEN"


def _resolve_actor_scope(
    actor: AuthenticatedUser,
) -> tuple[set[str] | None, bool, UUID | None]:
    """Resolve union set and org filter from verified JWT actor claims."""
    if actor.role == "admin":
        return None, False, None
    if actor.role == "processor" and actor.org_id is None:
        return set(), True, None
    return actor.effective_union_scope, True, actor.org_id


class DashboardService:
    """Production village-level dashboard service backed by PostGIS & Bayesian calibration."""

    def __init__(
        self,
        repository: DashboardRepositoryProtocol | None = None,
        kinetics_service: KineticsService | None = None,
        advisory_service: AdvisoryService | None = None,
        alert_gateway: AlertDeliveryGateway | None = None,
    ) -> None:
        self._repo: DashboardRepositoryProtocol = repository or get_dashboard_repository()
        self._kinetics: KineticsService = kinetics_service or get_kinetics_service()
        self._advisory: AdvisoryService = advisory_service or get_advisory_service()
        self._alert_gateway: AlertDeliveryGateway = alert_gateway or DeterministicAlertGateway()

    def reset(self) -> None:
        """Reset in-memory fallback state (for test isolation)."""
        if isinstance(self._repo, InMemoryDashboardRepository):
            self._repo.reset()
        elif isinstance(self._repo, PostgresDashboardRepository):
            self._repo.reset_fallback()

    def _hydrate_village(
        self,
        row: UnionAggregateRow,
        latest_lab: LabCalibrationRecord | None,
    ) -> VillageRiskSummary:
        baseline = _UNION_BASELINE_PROFILES.get(row.union_id, _DEFAULT_BASELINE_PROFILE)
        if row.valid_scan_count > 0 and row.avg_projected_afm1_ng_l is not None:
            prior_afm1 = round(
                float(row.avg_projected_afm1_ng_l) * row.union_calibration_factor,
                1,
            )
            mean_damage = round(float(row.avg_damage_pct or 0.0), 1)
        else:
            baseline_afm1 = UNION_BASELINE_AFM1_NG_L.get(
                row.union_id,
                FATTAH_HABIB_2026_DEFAULT_BASELINE_AFM1_NG_L,
            )
            prior_afm1 = round(baseline_afm1 * row.union_calibration_factor, 1)
            mean_damage = baseline.damage_pct

        mean_temp = (
            round(float(row.cached_temp_c), 1)
            if row.cached_temp_c is not None
            else baseline.temp_c
        )
        mean_rh = (
            round(max(0.0, min(100.0, float(row.cached_rh_pct))), 1)
            if row.cached_rh_pct is not None
            else baseline.rh_pct
        )

        if latest_lab is not None:
            weight = ASSAY_RELIABILITY_WEIGHTS[latest_lab.assay_type]
            projected_afm1 = round(
                (1.0 - weight) * prior_afm1 + weight * latest_lab.measured_afm1_ng_l,
                1,
            )
            effective_cal = latest_lab.calibration_factor
            last_lab_note = (
                f"{latest_lab.measured_afm1_ng_l:.1f} ng/L "
                f"({latest_lab.assay_type} • cal {effective_cal:.2f}x)"
            )
        else:
            projected_afm1 = prior_afm1
            effective_cal = row.union_calibration_factor
            last_lab_note = (
                f"{row.valid_scan_count} scan(s) aggregated"
                if row.valid_scan_count > 0
                else baseline.lab_note
            )

        tier = _tier_from_afm1(projected_afm1)
        return VillageRiskSummary(
            union_id=row.union_id,
            name_en=row.name_en,
            district=row.district,
            latitude=round(row.latitude, 6),
            longitude=round(row.longitude, 6),
            smallholder_count=row.smallholder_count,
            scan_count=row.valid_scan_count,
            mean_damage_pct=mean_damage,
            mean_rh_pct=mean_rh,
            mean_temp_c=mean_temp,
            projected_afm1_ng_l=projected_afm1,
            calibration_factor=effective_cal,
            risk_tier=tier,
            recommended_action=_RECOMMENDED_ACTION_BY_TIER[tier],
            last_lab_note=last_lab_note,
        )

    async def get_village_overview(
        self, actor: AuthenticatedUser
    ) -> DashboardOverviewResponse:
        union_scope, filter_by_org, org_id = _resolve_actor_scope(actor)
        aggregates = await self._repo.get_union_aggregates(union_scope)
        latest_labs = await self._repo.get_latest_lab_calibrations(
            union_ids=union_scope,
            org_id=org_id,
            filter_by_org=filter_by_org,
        )

        hydrated = [
            self._hydrate_village(row, latest_labs.get(row.union_id))
            for row in aggregates
        ]
        # Ranked collection-point testing priority queue: highest projected AFM1 first
        sorted_villages = sorted(
            hydrated,
            key=lambda v: (
                -v.projected_afm1_ng_l,
                -v.mean_damage_pct,
                -v.smallholder_count,
                v.union_id,
            ),
        )
        high_risk = sum(1 for v in sorted_villages if v.risk_tier == "RED")
        peak = max((v.projected_afm1_ng_l for v in sorted_villages), default=0.0)

        total_smallholders = sum(v.smallholder_count for v in sorted_villages)
        red_smallholders = sum(
            v.smallholder_count for v in sorted_villages if v.risk_tier == "RED"
        )
        if high_risk > 0 and total_smallholders > 0 and red_smallholders > 0:
            efficiency = round(
                max(1.0, min(6.0, total_smallholders / red_smallholders)),
                1,
            )
        else:
            efficiency = 1.0

        return DashboardOverviewResponse(
            kpis=DashboardKpis(
                active_villages=len(sorted_villages),
                high_risk_hubs=high_risk,
                peak_projected_afm1_ng_l=peak,
                testing_efficiency_multiplier=efficiency,
            ),
            villages=sorted_villages,
            generated_at_utc=datetime.now(UTC),
        )

    async def list_lab_records(
        self,
        actor: AuthenticatedUser,
        *,
        union_id: str | None = None,
    ) -> LabRecordsResponse:
        """Return lab calibration records strictly scoped to actor's organization and unions."""
        if union_id is not None:
            require_tenant_union_access(union_id, actor)

        union_scope, filter_by_org, org_id = _resolve_actor_scope(actor)
        records = await self._repo.list_lab_calibrations(
            union_ids=union_scope,
            org_id=org_id,
            filter_by_org=filter_by_org,
            target_union_id=union_id,
        )
        return LabRecordsResponse(records=records)

    async def ingest_lab_record(
        self,
        payload: LabRecordCreate,
        actor: AuthenticatedUser,
    ) -> LabCalibrationRecord:
        """Ingest an accredited ELISA/Strip/HPLC lab result and compute Bayesian factor."""
        union_id = payload.union_id.strip()
        require_tenant_union_access(union_id, actor)

        union_meta = await self._repo.get_union_metadata(union_id)
        if union_meta is None:
            raise DomainNotFoundError(
                f"Unknown dairy union '{union_id}'.",
                error_code="ERR_UNKNOWN_UNION",
            )

        cal = self._kinetics.apply_lab_calibration(
            union_id=union_id,
            measured_afm1_ng_l=payload.measured_afm1_ng_l,
            assay_type=payload.assay_type,
        )
        return await self._repo.create_lab_calibration(
            LabCalibrationPersistenceInput(
                union_id=union_id,
                org_id=actor.org_id,
                recorded_by=actor.user_id,
                assay_type=payload.assay_type,
                measured_afm1_ng_l=round(payload.measured_afm1_ng_l, 1),
                calibration_factor=cal.calibration_factor,
                notes=payload.notes.strip() if payload.notes else None,
                recorded_at_utc=datetime.now(UTC),
            ),
            update_union_baseline=(actor.role == "admin"),
        )

    async def record_lab_recalibration(
        self,
        union_id: str,
        payload: LabResultCreate,
        actor: AuthenticatedUser,
    ) -> VillageRiskSummary:
        """Recalculate from a stored lab record, retaining the legacy one-call mode."""
        if payload.record_id is not None:
            require_tenant_union_access(union_id, actor)
            union_scope, filter_by_org, org_id = _resolve_actor_scope(actor)
            persisted = await self._repo.get_lab_calibration_by_id(
                payload.record_id,
                union_id=union_id,
                union_ids=union_scope,
                org_id=org_id,
                filter_by_org=filter_by_org,
            )
            if persisted is None:
                raise DomainNotFoundError(
                    "Lab record not found for this union or organization.",
                    error_code="ERR_LAB_RECORD_NOT_FOUND",
                )
        else:
            if payload.assay_type is None or payload.measured_afm1_ng_l is None:
                raise MilkShieldDomainError(
                    "Provide a saved lab record ID or a complete assay result.",
                    error_code="ERR_INVALID_LAB_RESULT",
                )
            persisted = await self.ingest_lab_record(
                LabRecordCreate(
                    union_id=union_id,
                    assay_type=payload.assay_type,
                    measured_afm1_ng_l=payload.measured_afm1_ng_l,
                    notes=payload.notes,
                ),
                actor,
            )

        rows = await self._repo.get_union_aggregates({persisted.union_id})
        if not rows:
            raise DomainNotFoundError(
                f"Unknown dairy union '{union_id}'.",
                error_code="ERR_UNKNOWN_UNION",
            )
        return self._hydrate_village(rows[0], persisted)

    async def dispatch_monsoon_alerts(
        self,
        payload: AlertDispatchRequest,
        actor: AuthenticatedUser,
    ) -> AlertDispatchResponse:
        """Dispatch fixed, human-reviewed Bangla monsoon alerts (zero LLM) & log audit trail."""
        deduped_ids: list[str] = []
        seen: set[str] = set()
        for raw_uid in payload.union_ids:
            uid = raw_uid.strip()
            if not uid:
                raise MilkShieldDomainError(
                    "union_ids entries must not be empty.",
                    error_code="ERR_INVALID_UNION_ID",
                )
            if uid not in seen:
                seen.add(uid)
                deduped_ids.append(uid)

        for uid in deduped_ids:
            require_tenant_union_access(uid, actor)

        registry = self._advisory.get_registry()
        script = registry.scripts[payload.script_id]

        unions = await self._repo.list_unions_metadata(deduped_ids)
        union_map = {u.union_id: u for u in unions}
        for uid in deduped_ids:
            if uid not in union_map:
                raise DomainNotFoundError(
                    f"Unknown dairy union '{uid}'.",
                    error_code="ERR_UNKNOWN_UNION",
                )

        now = datetime.now(UTC)
        persistence_items = [
            AlertDispatchPersistenceInput(
                union_id=uid,
                org_id=actor.org_id,
                dispatched_by=actor.user_id,
                script_id=payload.script_id,
                recipients_count=union_map[uid].smallholder_count,
                dispatched_at_utc=now,
            )
            for uid in deduped_ids
        ]
        persisted_entries = await self._repo.create_alert_dispatches(persistence_items)
        hydrated_entries = []
        for entry in persisted_entries:
            receipt = await self._alert_gateway.deliver_union_alert(
                dispatch_id=entry.dispatch_id,
                union_id=entry.union_id,
                script_id=entry.script_id,
                recipients_count=entry.recipients_count,
                bangla_text=script.bangla_text,
                audio_asset_path=script.audio_asset_path,
            )
            hydrated_entries.append(
                entry.model_copy(
                    update={
                        "bangla_text": script.bangla_text,
                        "audio_asset_path": script.audio_asset_path,
                        "delivery_provider": receipt.delivery_provider,
                        "provider_request_id": receipt.provider_request_id,
                        "delivery_status": receipt.delivery_status,
                        "delivery_attempts": receipt.delivery_attempts,
                    }
                )
            )
        total = sum(entry.recipients_count for entry in hydrated_entries)
        return AlertDispatchResponse(total_recipients=total, dispatches=hydrated_entries)

    async def list_alert_dispatches(
        self,
        actor: AuthenticatedUser,
        *,
        union_id: str | None = None,
    ) -> AlertDispatchesResponse:
        """Return alert dispatch audit trail strictly scoped to actor's organization & unions."""
        if union_id is not None:
            require_tenant_union_access(union_id, actor)

        union_scope, filter_by_org, org_id = _resolve_actor_scope(actor)
        entries = await self._repo.list_alert_dispatches(
            union_ids=union_scope,
            org_id=org_id,
            filter_by_org=filter_by_org,
            target_union_id=union_id,
        )
        scripts = self._advisory.get_registry().scripts
        hydrated = [
            entry.model_copy(
                update={
                    "bangla_text": scripts[entry.script_id].bangla_text,
                    "audio_asset_path": scripts[entry.script_id].audio_asset_path,
                }
            )
            for entry in entries
        ]
        return AlertDispatchesResponse(dispatches=hydrated)


@lru_cache(maxsize=1)
def get_dashboard_repository() -> PostgresDashboardRepository:
    """Return process-wide PostgresDashboardRepository with shared dev/test fallback store."""
    return PostgresDashboardRepository(fallback_store=_SHARED_FALLBACK_DASHBOARD_REPO)


def get_dashboard_service() -> DashboardService:
    """Dependency returning the production DashboardService."""
    return DashboardService(
        repository=get_dashboard_repository(),
        kinetics_service=get_kinetics_service(),
        advisory_service=get_advisory_service(),
    )
