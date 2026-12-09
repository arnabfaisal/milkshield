import {
  AdvisoryRegistryResponse,
  AdvisoryRegistryResponseSchema,
  DashboardOverviewResponse,
  DashboardOverviewResponseSchema,
  PassportVerifyResponse,
  PassportVerifyResponseSchema,
  ScanCreateRequest,
  ScanResponse,
  ScanResponseSchema,
} from "@/types/api";

const DISCLAIMER_TEXT =
  "Risk level, not lab measurement. MilkShield ranks risk and directs strip/lab testing.";

export const MOCK_ADVISORY_REGISTRY: AdvisoryRegistryResponse =
  AdvisoryRegistryResponseSchema.parse({
    version: "1.0.0",
    disclaimer_text: DISCLAIMER_TEXT,
    scripts: {
      MS_RED_01: {
        tier: "RED",
        script_id: "MS_RED_01",
        badge_label: "HIGH RISK • DO NOT FEED",
        audio_asset_path: "/audio/bn/red_02.ogg",
        bangla_text:
          "সতর্কতা! এই ভুট্টা দুধের গরুকে খাওয়াবেন না। ২ দিন রোদে শুকান এবং নিকটস্থ সংগ্রহ কেন্দ্রে স্ট্রিপ টেস্ট করান।",
        english_text:
          "Danger: Do not feed to milking cows. Sun-dry for 2 days and get a strip test at the nearest collection centre.",
        disclaimer_text: DISCLAIMER_TEXT,
        allow_sync: true,
      },
      MS_RED_FEED_01: {
        tier: "RED",
        script_id: "MS_RED_FEED_01",
        badge_label: "HIGH RISK • DO NOT FEED",
        audio_asset_path: "/audio/bn/red_feed_01.ogg",
        bangla_text:
          "সতর্কতা! এই খাদ্য দুধের গরুকে খাওয়াবেন না। শুকনো জায়গায় আলাদা করে রাখুন এবং নিকটস্থ সংগ্রহ কেন্দ্রে স্ট্রিপ টেস্ট করান।",
        english_text:
          "Danger: Do not feed this to milking cows. Keep it aside in a dry place and get a strip test at the nearest collection centre.",
        disclaimer_text: DISCLAIMER_TEXT,
        allow_sync: false,
      },
      MS_AMBER_01: {
        tier: "AMBER",
        script_id: "MS_AMBER_01",
        badge_label: "MODERATE CAUTION • ACT SOON",
        audio_asset_path: "/audio/bn/amber_02.ogg",
        bangla_text:
          "সাবধান! আর্দ্রতার কারণে ছত্রাকের ঝুঁকি বাড়ছে। ১ দিন রোদে শুকিয়ে বায়ুরোধী বস্তায় রাখুন এবং পরীক্ষা করান।",
        english_text:
          "Caution: Fungal risk rising with humidity. Sun-dry for 1 day, move to airtight bags, and verify at collection hub.",
        disclaimer_text: DISCLAIMER_TEXT,
        allow_sync: true,
      },
      MS_GREEN_01: {
        tier: "GREEN",
        script_id: "MS_GREEN_01",
        badge_label: "LOW RISK • KEEP DRY",
        audio_asset_path: "/audio/bn/green_02.ogg",
        bangla_text:
          "বর্তমানে ঝুঁকি কম। খাবার শুকনো ও বাতাস চলাচলযুক্ত স্থানে সংরক্ষণ করুন এবং ৫ দিন পর পুনরায় স্ক্যান করুন।",
        english_text:
          "Currently low risk. Store feed in a dry, aerated area and re-scan after 5 days.",
        disclaimer_text: DISCLAIMER_TEXT,
        allow_sync: true,
      },
      MS_ABSTAIN_PHOTO_01: {
        tier: "ABSTAIN",
        script_id: "MS_ABSTAIN_PHOTO_01",
        badge_label: "PHOTO UNCLEAR • RETAKE / TEST",
        audio_asset_path: "/audio/bn/abstain_photo_02.ogg",
        bangla_text:
          "ছবিটি ঝাপসা বা অন্ধকার। পর্যাপ্ত আলোয় পুনরায় ছবি তুলুন অথবা নিকটস্থ সংগ্রহ কেন্দ্রে স্ট্রিপ টেস্ট করান।",
        english_text:
          "Photo Unclear — Retake in bright daylight or Strip Test Required. MilkShield never defaults to Green.",
        disclaimer_text: DISCLAIMER_TEXT,
        allow_sync: false,
      },
      MS_ABSTAIN_WEATHER_01: {
        tier: "ABSTAIN",
        script_id: "MS_ABSTAIN_WEATHER_01",
        badge_label: "WEATHER UNAVAILABLE • TEST",
        audio_asset_path: "/audio/bn/abstain_weather_02.ogg",
        bangla_text:
          "আবহাওয়ার তথ্য পাওয়া যায়নি। ঝুঁকি নিশ্চিত করতে নিকটস্থ সংগ্রহ কেন্দ্রে স্ট্রিপ টেস্ট করান।",
        english_text:
          "Weather History Unavailable — Strip test required at nearest collection hub. MilkShield never defaults to Green.",
        disclaimer_text: DISCLAIMER_TEXT,
        allow_sync: false,
      },
    },
  });

export const mockApiAdapter = {
  async getAdvisoryRegistry(): Promise<AdvisoryRegistryResponse> {
    return MOCK_ADVISORY_REGISTRY;
  },

  async submitScan(payload: ScanCreateRequest): Promise<ScanResponse> {
    if (
      payload.vision_summary.status === "ABSTAIN" ||
      !payload.vision_summary.quality_passed
    ) {
      return ScanResponseSchema.parse({
        client_scan_uuid: payload.client_scan_uuid,
        union_id: payload.union_id,
        kinetics: {
          status: "ABSTAIN",
          abstention_reason: payload.vision_summary.rejection_reason ?? "BLUR",
          estimated_feed_afb1_ug_kg: null,
          projected_milk_afm1_ng_l: null,
          days_to_high_risk: null,
          trajectory_7d: [],
          eu_limit_ng_l: 50,
        },
        advisory: MOCK_ADVISORY_REGISTRY.scripts.MS_ABSTAIN_PHOTO_01,
        photo_retained: false,
        synced_at_utc: new Date().toISOString(),
      });
    }

    const damage = payload.vision_summary.damaged_kernel_pct;
    const isRed = damage >= 25 || payload.union_id === "shahjadpur";
    const isAmber = !isRed && (damage >= 10 || payload.union_id === "savar");
    const afm1 = isRed ? 148.0 : isAmber ? 62.0 : 14.0;
    const script = isRed
      ? MOCK_ADVISORY_REGISTRY.scripts.MS_RED_01
      : isAmber
        ? MOCK_ADVISORY_REGISTRY.scripts.MS_AMBER_01
        : MOCK_ADVISORY_REGISTRY.scripts.MS_GREEN_01;

    return ScanResponseSchema.parse({
      client_scan_uuid: payload.client_scan_uuid,
      union_id: payload.union_id,
      kinetics: {
        status: "OK",
        abstention_reason: null,
        estimated_feed_afb1_ug_kg: Number((afm1 * 0.2).toFixed(1)),
        projected_milk_afm1_ng_l: afm1,
        days_to_high_risk: isRed ? 4 : isAmber ? 9 : 24,
        trajectory_7d: Array.from({ length: 8 }, (_, day) => ({
          day_offset: day,
          baseline_afm1_ng_l: Number((afm1 * (1 + 0.06 * day)).toFixed(1)),
          intervened_afm1_ng_l: Number(
            (afm1 * (payload.intervention === "pics" ? 0.45 : payload.intervention === "sundry" ? 0.65 : 1) * (1 + 0.04 * day)).toFixed(1)
          ),
        })),
        eu_limit_ng_l: 50,
      },
      advisory: script,
      photo_retained: Boolean(payload.share_photo_opt_in && payload.photo_b64),
      synced_at_utc: new Date().toISOString(),
    });
  },

  async getDashboardOverview(): Promise<DashboardOverviewResponse> {
    return DashboardOverviewResponseSchema.parse({
      kpis: {
        active_villages: 6,
        high_risk_hubs: 2,
        peak_projected_afm1_ng_l: 136,
        testing_efficiency_multiplier: 2.8,
      },
      villages: [
        {
          union_id: "shahjadpur",
          name_en: "Shahjadpur",
          district: "Sirajganj",
          latitude: 24.1721,
          longitude: 89.5912,
          smallholder_count: 340,
          mean_damage_pct: 31,
          mean_rh_pct: 85,
          mean_temp_c: 32,
          projected_afm1_ng_l: 136,
          risk_tier: "RED",
          recommended_action: "Immediate ELISA + Hold Milking Feed",
          last_lab_note: "Pending Lab Verification",
        },
        {
          union_id: "bera",
          name_en: "Bera",
          district: "Pabna",
          latitude: 24.0736,
          longitude: 89.6225,
          smallholder_count: 295,
          mean_damage_pct: 26,
          mean_rh_pct: 83,
          mean_temp_c: 31,
          projected_afm1_ng_l: 112,
          risk_tier: "RED",
          recommended_action: "Priority Strip Test Today",
          last_lab_note: "108 ng/L (ELISA • 3d ago)",
        },
        {
          union_id: "sirajdikhan",
          name_en: "Sirajdikhan",
          district: "Munshiganj",
          latitude: 23.5681,
          longitude: 90.4083,
          smallholder_count: 180,
          mean_damage_pct: 16,
          mean_rh_pct: 78,
          mean_temp_c: 30,
          projected_afm1_ng_l: 71,
          risk_tier: "AMBER",
          recommended_action: "Spot Strip Test Within 48h",
          last_lab_note: "64 ng/L (Strip • 4d ago)",
        },
        {
          union_id: "savar",
          name_en: "Savar",
          district: "Dhaka",
          latitude: 23.8583,
          longitude: 90.2667,
          smallholder_count: 215,
          mean_damage_pct: 14,
          mean_rh_pct: 76,
          mean_temp_c: 29,
          projected_afm1_ng_l: 62,
          risk_tier: "AMBER",
          recommended_action: "Push Sun-Dry Advisory + Spot Check",
          last_lab_note: "58 ng/L (Strip • 5d ago)",
        },
        {
          union_id: "patiya",
          name_en: "Patiya",
          district: "Chattogram",
          latitude: 22.295,
          longitude: 91.979,
          smallholder_count: 165,
          mean_damage_pct: 11,
          mean_rh_pct: 74,
          mean_temp_c: 28,
          projected_afm1_ng_l: 44,
          risk_tier: "GREEN",
          recommended_action: "Routine Monsoon Monitoring",
          last_lab_note: "39 ng/L (ELISA • 6d ago)",
        },
        {
          union_id: "sherpur",
          name_en: "Sherpur",
          district: "Bogura",
          latitude: 24.675,
          longitude: 89.4167,
          smallholder_count: 225,
          mean_damage_pct: 3,
          mean_rh_pct: 54,
          mean_temp_c: 24,
          projected_afm1_ng_l: 14,
          risk_tier: "GREEN",
          recommended_action: "Low Risk • Standard Weekly Scan",
          last_lab_note: "12 ng/L (ELISA • 2d ago)",
        },
      ],
      generated_at_utc: new Date().toISOString(),
    });
  },

  async verifyLotPassport(lotId: string): Promise<PassportVerifyResponse> {
    if (lotId !== "MS-BD-2026-8841") {
      return PassportVerifyResponseSchema.parse({
        lot_id: lotId,
        status: "NOT_FOUND",
        audit_logs: [],
      });
    }
    return PassportVerifyResponseSchema.parse({
      lot_id: "MS-BD-2026-8841",
      status: "VALID",
      verdict_tier: "RED",
      damage_pct: 34,
      union_id: "shahjadpur",
      latitude: 24.1721,
      longitude: 89.5912,
      phash_hex: "9f4c82e1a7b03d55",
      ed25519_signature_b64: "bW9jay1lZDI1NTE5LXNpZ25hdHVyZS1waGFzZTE=",
      ledger_digest_sha256:
        "4e8a9c12b704f3d100000000000000000000000000000000000000000000c91f",
      issued_at_utc: "2026-11-19T14:22:08Z",
      audit_logs: [
        {
          event_type: "PASS",
          hamming_distance: null,
          detail: "Ed25519 signature verified cleanly (Phase 1 mock adapter).",
          created_at_utc: "2026-11-19T14:22:08Z",
        },
      ],
    });
  },
};
