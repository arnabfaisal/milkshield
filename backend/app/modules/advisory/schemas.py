"""Pydantic v2 contracts for deterministic Bangla advisory verdicts."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

AdvisoryTier = Literal["GREEN", "AMBER", "RED", "ABSTAIN"]
ScriptId = Literal[
    "MS_GREEN_01",
    "MS_AMBER_01",
    "MS_RED_01",
    "MS_RED_FEED_01",
    "MS_ABSTAIN_PHOTO_01",
    "MS_ABSTAIN_WEATHER_01",
]


class AdvisoryVerdict(BaseModel):
    tier: AdvisoryTier
    script_id: ScriptId
    badge_label: str
    audio_asset_path: str
    bangla_text: str
    english_text: str
    disclaimer_text: str
    allow_sync: bool


class AdvisoryRegistryResponse(BaseModel):
    version: str = "1.0.0"
    disclaimer_text: str
    scripts: dict[ScriptId, AdvisoryVerdict]
