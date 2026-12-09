"""Immutable, human-reviewed Bangla & English safety advisory scripts (Zero LLM)."""

from __future__ import annotations

from typing import TypedDict

from app.modules.advisory.schemas import AdvisoryTier, ScriptId


class ScriptEntry(TypedDict):
    script_id: ScriptId
    tier: AdvisoryTier
    badge_label: str
    audio_asset_path: str
    bangla_text: str
    english_text: str
    allow_sync: bool


RISK_DISCLAIMER_TEXT: str = (
    "Risk level, not lab measurement. MilkShield ranks risk and directs strip/lab testing."
)

ADVISORY_SCRIPTS: dict[ScriptId, ScriptEntry] = {
    "MS_RED_01": {
        "script_id": "MS_RED_01",
        "tier": "RED",
        "badge_label": "HIGH RISK • DO NOT FEED",
        "audio_asset_path": "/audio/bn/red_02.ogg",
        "bangla_text": "সতর্কতা! এই ভুট্টা দুধের গরুকে খাওয়াবেন না। ২ দিন রোদে শুকান এবং নিকটস্থ সংগ্রহ কেন্দ্রে স্ট্রিপ টেস্ট করান।",
        "english_text": "Danger: Do not feed to milking cows. Sun-dry for 2 days and get a strip test at the nearest collection centre.",
        "allow_sync": True,
    },
    # Feed-agnostic RED for non-photo feeds (oilcake / mixed concentrate), where the
    # maize-specific "এই ভুট্টা" wording would be wrong. Weather/storage-only estimate,
    # so it is not synced. Wording pending Bangla food-safety reviewer approval.
    "MS_RED_FEED_01": {
        "script_id": "MS_RED_FEED_01",
        "tier": "RED",
        "badge_label": "HIGH RISK • DO NOT FEED",
        "audio_asset_path": "/audio/bn/red_feed_01.ogg",
        "bangla_text": "সতর্কতা! এই খাদ্য দুধের গরুকে খাওয়াবেন না। শুকনো জায়গায় আলাদা করে রাখুন এবং নিকটস্থ সংগ্রহ কেন্দ্রে স্ট্রিপ টেস্ট করান।",
        "english_text": "Danger: Do not feed this to milking cows. Keep it aside in a dry place and get a strip test at the nearest collection centre.",
        "allow_sync": False,
    },
    "MS_AMBER_01": {
        "script_id": "MS_AMBER_01",
        "tier": "AMBER",
        "badge_label": "MODERATE CAUTION • ACT SOON",
        "audio_asset_path": "/audio/bn/amber_02.ogg",
        "bangla_text": "সাবধান! আর্দ্রতার কারণে ছত্রাকের ঝুঁকি বাড়ছে। ১ দিন রোদে শুকিয়ে বায়ুরোধী বস্তায় রাখুন এবং পরীক্ষা করান।",
        "english_text": "Caution: Fungal risk rising with humidity. Sun-dry for 1 day, move to airtight bags, and verify at collection hub.",
        "allow_sync": True,
    },
    "MS_GREEN_01": {
        "script_id": "MS_GREEN_01",
        "tier": "GREEN",
        "badge_label": "LOW RISK • KEEP DRY",
        "audio_asset_path": "/audio/bn/green_02.ogg",
        "bangla_text": "বর্তমানে ঝুঁকি কম। খাবার শুকনো ও বাতাস চলাচলযুক্ত স্থানে সংরক্ষণ করুন এবং ৫ দিন পর পুনরায় স্ক্যান করুন।",
        "english_text": "Currently low risk. Store feed in a dry, aerated area and re-scan after 5 days.",
        "allow_sync": True,
    },
    "MS_ABSTAIN_PHOTO_01": {
        "script_id": "MS_ABSTAIN_PHOTO_01",
        "tier": "ABSTAIN",
        "badge_label": "PHOTO UNCLEAR • RETAKE / TEST",
        "audio_asset_path": "/audio/bn/abstain_photo_02.ogg",
        "bangla_text": "ছবিটি ঝাপসা বা অন্ধকার। পর্যাপ্ত আলোয় পুনরায় ছবি তুলুন অথবা নিকটস্থ সংগ্রহ কেন্দ্রে স্ট্রিপ টেস্ট করান।",
        "english_text": "Photo Unclear — Retake in bright daylight or Strip Test Required. MilkShield never defaults to Green.",
        "allow_sync": False,
    },
    "MS_ABSTAIN_WEATHER_01": {
        "script_id": "MS_ABSTAIN_WEATHER_01",
        "tier": "ABSTAIN",
        "badge_label": "WEATHER UNAVAILABLE • TEST",
        "audio_asset_path": "/audio/bn/abstain_weather_02.ogg",
        "bangla_text": "আবহাওয়ার তথ্য পাওয়া যায়নি। ঝুঁকি নিশ্চিত করতে নিকটস্থ সংগ্রহ কেন্দ্রে স্ট্রিপ টেস্ট করান।",
        "english_text": "Weather History Unavailable — Strip test required at nearest collection hub. MilkShield never defaults to Green.",
        "allow_sync": False,
    },
}
