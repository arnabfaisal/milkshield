"""Dashboard service interface with tenant/organization scoping and Phase 1 mock store."""

from __future__ import annotations

from datetime import UTC, datetime
from functools import lru_cache
from uuid import uuid4

from app.core.exceptions import DomainNotFoundError
from app.modules.advisory.schemas import AdvisoryTier
from app.modules.auth.schemas import AuthenticatedUser
from app.modules.auth.service import filter_scoped_unions, require_tenant_union_access
from app.modules.dashboard.schemas import (
    AlertDispatchEntry,
    AlertDispatchRequest,
    AlertDispatchResponse,
    DashboardKpis,
    DashboardOverviewResponse,
    LabCalibrationRecord,
    LabRecordsResponse,
    LabResultCreate,
    VillageRiskSummary,
)
from app.modules.kinetics.constants import EU_AFM1_LIMIT_NG_L, HIGH_RISK_AFM1_THRESHOLD_NG_L


def _tier_from_afm1(afm1: float) -> AdvisoryTier:
    if afm1 >= HIGH_RISK_AFM1_THRESHOLD_NG_L:
        return "RED"
    if afm1 >= EU_AFM1_LIMIT_NG_L:
        return "AMBER"
    return "GREEN"


_SEED_VILLAGES: list[VillageRiskSummary] = [
    VillageRiskSummary(
        union_id="shahjadpur",
        name_en="Shahjadpur",
        district="Sirajganj",
        latitude=24.1721,
        longitude=89.5912,
        smallholder_count=340,
        mean_damage_pct=31.0,
        mean_rh_pct=85.0,
        mean_temp_c=32.0,
        projected_afm1_ng_l=136.0,
        risk_tier="RED",
        recommended_action="Immediate ELISA + Hold Milking Feed",
        last_lab_note="Pending Lab Verification",
    ),
    VillageRiskSummary(
        union_id="bera",
        name_en="Bera",
        district="Pabna",
        latitude=24.0736,
        longitude=89.6225,
        smallholder_count=295,
        mean_damage_pct=26.0,
        mean_rh_pct=83.0,
        mean_temp_c=31.0,
        projected_afm1_ng_l=112.0,
        risk_tier="RED",
        recommended_action="Priority Strip Test Today",
        last_lab_note="108 ng/L (ELISA • 3d ago)",
    ),
    VillageRiskSummary(
        union_id="sirajdikhan",
        name_en="Sirajdikhan",
        district="Munshiganj",
        latitude=23.5681,
        longitude=90.4083,
        smallholder_count=180,
        mean_damage_pct=16.0,
        mean_rh_pct=78.0,
        mean_temp_c=30.0,
        projected_afm1_ng_l=71.0,
        risk_tier="AMBER",
        recommended_action="Spot Strip Test Within 48h",
        last_lab_note="64 ng/L (Strip • 4d ago)",
    ),
    VillageRiskSummary(
        union_id="savar",
        name_en="Savar",
        district="Dhaka",
        latitude=23.8583,
        longitude=90.2667,
        smallholder_count=215,
        mean_damage_pct=14.0,
        mean_rh_pct=76.0,
        mean_temp_c=29.0,
        projected_afm1_ng_l=62.0,
        risk_tier="AMBER",
        recommended_action="Push Sun-Dry Advisory + Spot Check",
        last_lab_note="58 ng/L (Strip • 5d ago)",
    ),
    VillageRiskSummary(
        union_id="patiya",
        name_en="Patiya",
        district="Chattogram",
        latitude=22.2950,
        longitude=91.9790,
        smallholder_count=165,
        mean_damage_pct=11.0,
        mean_rh_pct=74.0,
        mean_temp_c=28.0,
        projected_afm1_ng_l=44.0,
        risk_tier="GREEN",
        recommended_action="Routine Monsoon Monitoring",
        last_lab_note="39 ng/L (ELISA • 6d ago)",
    ),
    VillageRiskSummary(
        union_id="sherpur",
        name_en="Sherpur",
        district="Bogura",
        latitude=24.6750,
        longitude=89.4167,
        smallholder_count=225,
        mean_damage_pct=3.0,
        mean_rh_pct=54.0,
        mean_temp_c=24.0,
        projected_afm1_ng_l=14.0,
        risk_tier="GREEN",
        recommended_action="Low Risk • Standard Weekly Scan",
        last_lab_note="12 ng/L (ELISA • 2d ago)",
    ),
]


class MockDashboardService:
    """Tenant-scoped village-aggregation dashboard adapter.

    TODO(phase-2): Replace with PostGIS GROUP BY union_id queries and DB persistence.
    """

    def __init__(self) -> None:
        self._lab_records: list[LabCalibrationRecord] = []

    def reset(self) -> None:
        """Clear in-memory lab calibration records (for test isolation)."""
        self._lab_records.clear()

    def _latest_org_lab_override(
        self, union_id: str, actor: AuthenticatedUser
    ) -> LabCalibrationRecord | None:
        for rec in reversed(self._lab_records):
            if rec.union_id != union_id:
                continue
            if actor.role == "admin" or rec.org_id == actor.org_id:
                return rec
        return None

    async def get_village_overview(self, actor: AuthenticatedUser) -> DashboardOverviewResponse:
        scoped = filter_scoped_unions(_SEED_VILLAGES, actor, lambda v: v.union_id)
        hydrated: list[VillageRiskSummary] = []
        for village in scoped:
            override = self._latest_org_lab_override(village.union_id, actor)
            if override is not None:
                hydrated.append(
                    village.model_copy(
                        update={
                            "projected_afm1_ng_l": override.measured_afm1_ng_l,
                            "risk_tier": _tier_from_afm1(override.measured_afm1_ng_l),
                            "last_lab_note": (
                                f"{override.measured_afm1_ng_l} ng/L "
                                f"({override.assay_type} • just now)"
                            ),
                        }
                    )
                )
            else:
                hydrated.append(village)

        sorted_villages = sorted(
            hydrated,
            key=lambda v: v.projected_afm1_ng_l,
            reverse=True,
        )
        high_risk = sum(1 for v in sorted_villages if v.risk_tier == "RED")
        peak = max((v.projected_afm1_ng_l for v in sorted_villages), default=0.0)
        return DashboardOverviewResponse(
            kpis=DashboardKpis(
                active_villages=len(sorted_villages),
                high_risk_hubs=high_risk,
                peak_projected_afm1_ng_l=peak,
                testing_efficiency_multiplier=2.8,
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

        visible: list[LabCalibrationRecord] = []
        for rec in self._lab_records:
            if union_id is not None and rec.union_id != union_id:
                continue
            if actor.role == "admin":
                visible.append(rec)
                continue
            if rec.union_id not in actor.effective_union_scope:
                continue
            if actor.role == "processor" and rec.org_id != actor.org_id:
                continue
            visible.append(rec)
        return LabRecordsResponse(records=list(reversed(visible)))

    async def record_lab_recalibration(
        self,
        union_id: str,
        payload: LabResultCreate,
        actor: AuthenticatedUser,
    ) -> VillageRiskSummary:
        require_tenant_union_access(union_id, actor)
        for village in _SEED_VILLAGES:
            if village.union_id == union_id:
                new_afm1 = round(payload.measured_afm1_ng_l, 1)
                self._lab_records.append(
                    LabCalibrationRecord(
                        record_id=uuid4(),
                        union_id=union_id,
                        org_id=actor.org_id,
                        recorded_by=actor.user_id,
                        assay_type=payload.assay_type,
                        measured_afm1_ng_l=new_afm1,
                        recorded_at_utc=datetime.now(UTC),
                    )
                )
                return village.model_copy(
                    update={
                        "projected_afm1_ng_l": new_afm1,
                        "risk_tier": _tier_from_afm1(new_afm1),
                        "last_lab_note": f"{new_afm1} ng/L ({payload.assay_type} • just now)",
                    }
                )
        raise DomainNotFoundError(f"Unknown dairy union '{union_id}'")

    async def dispatch_monsoon_alerts(
        self,
        payload: AlertDispatchRequest,
        actor: AuthenticatedUser,
    ) -> AlertDispatchResponse:
        for uid in payload.union_ids:
            require_tenant_union_access(uid, actor)

        village_map = {v.union_id: v for v in _SEED_VILLAGES}
        now = datetime.now(UTC)
        entries: list[AlertDispatchEntry] = []
        total = 0
        for uid in payload.union_ids:
            village = village_map.get(uid)
            if village is None:
                raise DomainNotFoundError(f"Unknown dairy union '{uid}'")
            total += village.smallholder_count
            entries.append(
                AlertDispatchEntry(
                    dispatch_id=uuid4(),
                    union_id=uid,
                    script_id=payload.script_id,
                    recipients_count=village.smallholder_count,
                    dispatched_at_utc=now,
                )
            )
        return AlertDispatchResponse(total_recipients=total, dispatches=entries)


@lru_cache(maxsize=1)
def get_dashboard_service() -> MockDashboardService:
    """Dependency returning the active DashboardService."""
    return MockDashboardService()
