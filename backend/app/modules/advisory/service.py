"""Deterministic Bangla advisory rule engine (Zero LLM, fail-safe abstention)."""

from __future__ import annotations

from typing import Literal

from app.modules.advisory.constants_scripts import ADVISORY_SCRIPTS, RISK_DISCLAIMER_TEXT
from app.modules.advisory.schemas import AdvisoryRegistryResponse, AdvisoryVerdict, ScriptId
from app.modules.kinetics.constants import EU_AFM1_LIMIT_NG_L, HIGH_RISK_AFM1_THRESHOLD_NG_L
from app.modules.kinetics.schemas import KineticsResult


class AdvisoryService:
    """Maps Vision + Kinetics statuses deterministically to fixed human-reviewed scripts."""

    def _build_verdict(self, script_id: ScriptId) -> AdvisoryVerdict:
        entry = ADVISORY_SCRIPTS[script_id]
        return AdvisoryVerdict(
            tier=entry["tier"],
            script_id=entry["script_id"],
            badge_label=entry["badge_label"],
            audio_asset_path=entry["audio_asset_path"],
            bangla_text=entry["bangla_text"],
            english_text=entry["english_text"],
            disclaimer_text=RISK_DISCLAIMER_TEXT,
            allow_sync=entry["allow_sync"],
        )

    def resolve_advisory(
        self,
        vision_status: Literal["OK", "ABSTAIN"],
        quality_reason: str | None,
        kinetics: KineticsResult,
    ) -> AdvisoryVerdict:
        # Fail-safe invariant: bad photo always abstains and never defaults to Green
        if vision_status == "ABSTAIN" or quality_reason is not None:
            return self._build_verdict("MS_ABSTAIN_PHOTO_01")

        # Fail-safe invariant: incomplete weather or missing projection always abstains
        if kinetics.status == "ABSTAIN" or kinetics.projected_milk_afm1_ng_l is None:
            return self._build_verdict("MS_ABSTAIN_WEATHER_01")

        afm1 = kinetics.projected_milk_afm1_ng_l
        if afm1 >= HIGH_RISK_AFM1_THRESHOLD_NG_L:
            return self._build_verdict("MS_RED_01")
        if afm1 >= EU_AFM1_LIMIT_NG_L:
            return self._build_verdict("MS_AMBER_01")
        return self._build_verdict("MS_GREEN_01")

    def get_registry(self) -> AdvisoryRegistryResponse:
        scripts: dict[ScriptId, AdvisoryVerdict] = {
            script_id: self._build_verdict(script_id) for script_id in ADVISORY_SCRIPTS
        }
        return AdvisoryRegistryResponse(
            version="1.0.0",
            disclaimer_text=RISK_DISCLAIMER_TEXT,
            scripts=scripts,
        )


def get_advisory_service() -> AdvisoryService:
    """Dependency returning AdvisoryService."""
    return AdvisoryService()
