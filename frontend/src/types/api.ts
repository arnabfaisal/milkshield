import { z } from "zod";

/* ============================================================================
 * 1. Edge Vision Contracts (mirrors ml/vision/schemas.py)
 * ========================================================================== */
export const KernelLabelSchema = z.enum([
  "cracked",
  "insect_hole",
  "mold_spot",
  "discolored",
  "intact",
]);
export type KernelLabel = z.infer<typeof KernelLabelSchema>;

export const RejectionReasonSchema = z.enum(["BLUR", "UNDEREXPOSED", "OVEREXPOSED"]);
export type RejectionReason = z.infer<typeof RejectionReasonSchema>;

export const KernelBoxSchema = z.object({
  x: z.number().min(0).max(1),
  y: z.number().min(0).max(1),
  w: z.number().positive().max(1),
  h: z.number().positive().max(1),
  label: KernelLabelSchema,
  confidence: z.number().min(0).max(1),
});
export type KernelBox = z.infer<typeof KernelBoxSchema>;

export const QualityMetricsSchema = z.object({
  laplacianVariance: z.number().min(0),
  meanLuminance: z.number().min(0).max(255),
  passed: z.boolean(),
  rejectionReason: RejectionReasonSchema.nullable(),
});
export type QualityMetrics = z.infer<typeof QualityMetricsSchema>;

export const VisionResultSchema = z.object({
  status: z.enum(["OK", "ABSTAIN"]),
  quality: QualityMetricsSchema,
  damagedKernelPct: z.number().min(0).max(100),
  detections: z.array(KernelBoxSchema),
  heatmapGrid: z
    .array(z.array(z.number().min(0).max(1)).length(16))
    .length(16),
  inferenceMs: z.number().min(0),
  modelVersion: z.string().min(1),
});
export type VisionResult = z.infer<typeof VisionResultSchema>;

/* ============================================================================
 * 2. Auth & RBAC Contracts (mirrors backend/app/modules/auth/schemas.py)
 * ========================================================================== */
export const RoleEnumSchema = z.enum([
  "farmer",
  "cooperative",
  "processor",
  "feed_mill",
  "admin",
]);
export type RoleEnum = z.infer<typeof RoleEnumSchema>;

export const AuthenticatedUserSchema = z.object({
  user_id: z.string().uuid(),
  identifier: z.string(),
  role: RoleEnumSchema,
  union_id: z.string().nullable().optional(),
  org_id: z.string().uuid().nullable().optional(),
});
export type AuthenticatedUser = z.infer<typeof AuthenticatedUserSchema>;

export const TokenPairSchema = z.object({
  access_token: z.string(),
  refresh_token: z.string(),
  token_type: z.literal("bearer"),
  expires_in: z.number().int().positive(),
  user: AuthenticatedUserSchema,
});
export type TokenPair = z.infer<typeof TokenPairSchema>;

/* ============================================================================
 * 3. Weather Contracts (mirrors backend/app/modules/weather/schemas.py)
 * ========================================================================== */
export const HourlyClimatePointSchema = z.object({
  timestamp_utc: z.string(),
  temp_c: z.number(),
  relative_humidity_pct: z.number().min(0).max(100),
  source: z.enum(["era5", "forecast"]),
});
export type HourlyClimatePoint = z.infer<typeof HourlyClimatePointSchema>;

export const UnionWeatherSeriesSchema = z.object({
  union_id: z.string(),
  status: z.enum(["ok", "stale_cache", "incomplete_weather"]),
  fetched_at_utc: z.string().nullable(),
  mean_temp_c: z.number().nullable(),
  mean_rh_pct: z.number().nullable(),
  hourly_series: z.array(HourlyClimatePointSchema),
});
export type UnionWeatherSeries = z.infer<typeof UnionWeatherSeriesSchema>;

/* ============================================================================
 * 4. Kinetics & Advisory Contracts (mirrors kinetics/schemas.py & advisory/schemas.py)
 * ========================================================================== */
export const FeedTypeSchema = z.enum(["maize", "oilcake", "mixed"]);
export type FeedType = z.infer<typeof FeedTypeSchema>;

export const InterventionTypeSchema = z.enum(["none", "sundry", "pics"]);
export type InterventionType = z.infer<typeof InterventionTypeSchema>;

export const AssayTypeSchema = z.enum(["ELISA", "Strip", "HPLC"]);
export type AssayType = z.infer<typeof AssayTypeSchema>;

export const AdvisoryTierSchema = z.enum(["GREEN", "AMBER", "RED", "ABSTAIN"]);
export type AdvisoryTier = z.infer<typeof AdvisoryTierSchema>;

export const ScriptIdSchema = z.enum([
  "MS_GREEN_01",
  "MS_AMBER_01",
  "MS_RED_01",
  "MS_ABSTAIN_PHOTO_01",
  "MS_ABSTAIN_WEATHER_01",
]);
export type ScriptId = z.infer<typeof ScriptIdSchema>;

export const DailyProjectionSchema = z.object({
  day_offset: z.number().int().min(0).max(30),
  baseline_afm1_ng_l: z.number().min(0),
  intervened_afm1_ng_l: z.number().min(0),
});
export type DailyProjection = z.infer<typeof DailyProjectionSchema>;

export const KineticsResultSchema = z.object({
  status: z.enum(["OK", "ABSTAIN"]),
  abstention_reason: z.string().nullable(),
  estimated_feed_afb1_ug_kg: z.number().nullable(),
  projected_milk_afm1_ng_l: z.number().nullable(),
  days_to_high_risk: z.number().int().nullable(),
  trajectory_7d: z.array(DailyProjectionSchema),
  eu_limit_ng_l: z.number(),
});
export type KineticsResult = z.infer<typeof KineticsResultSchema>;

export const AdvisoryVerdictSchema = z.object({
  tier: AdvisoryTierSchema,
  script_id: ScriptIdSchema,
  badge_label: z.string(),
  audio_asset_path: z.string(),
  bangla_text: z.string(),
  english_text: z.string(),
  disclaimer_text: z.string(),
  allow_sync: z.boolean(),
});
export type AdvisoryVerdict = z.infer<typeof AdvisoryVerdictSchema>;

export const AdvisoryRegistryResponseSchema = z.object({
  version: z.string(),
  disclaimer_text: z.string(),
  scripts: z.object({
    MS_GREEN_01: AdvisoryVerdictSchema,
    MS_AMBER_01: AdvisoryVerdictSchema,
    MS_RED_01: AdvisoryVerdictSchema,
    MS_ABSTAIN_PHOTO_01: AdvisoryVerdictSchema,
    MS_ABSTAIN_WEATHER_01: AdvisoryVerdictSchema,
  }),
});
export type AdvisoryRegistryResponse = z.infer<typeof AdvisoryRegistryResponseSchema>;

/* ============================================================================
 * 5. Scans & Offline Sync Contracts (mirrors scans/schemas.py)
 * ========================================================================== */
export const ScanCreateRequestSchema = z.object({
  client_scan_uuid: z.string().uuid(),
  device_client_id: z.string().uuid(),
  union_id: z.string().min(1).max(64),
  feed_type: FeedTypeSchema,
  vision_summary: z.object({
    status: z.enum(["OK", "ABSTAIN"]),
    quality_passed: z.boolean(),
    rejection_reason: RejectionReasonSchema.nullable().optional(),
    damaged_kernel_pct: z.number().min(0).max(100),
    model_version: z.string().min(1),
  }),
  days_stored: z.number().int().min(0).max(365),
  intervention: InterventionTypeSchema.default("none"),
  share_photo_opt_in: z.boolean().default(false),
  photo_b64: z.string().nullable().optional(),
});
export type ScanCreateRequest = z.infer<typeof ScanCreateRequestSchema>;

export const ScanResponseSchema = z.object({
  client_scan_uuid: z.string().uuid(),
  union_id: z.string(),
  kinetics: KineticsResultSchema,
  advisory: AdvisoryVerdictSchema,
  photo_retained: z.boolean(),
  synced_at_utc: z.string(),
});
export type ScanResponse = z.infer<typeof ScanResponseSchema>;

export const BatchSyncResponseSchema = z.object({
  processed_count: z.number().int().min(0),
  results: z.array(ScanResponseSchema),
});
export type BatchSyncResponse = z.infer<typeof BatchSyncResponseSchema>;

/* ============================================================================
 * 6. Dashboard Contracts (mirrors dashboard/schemas.py — zero smallholder PII)
 * ========================================================================== */
export const VillageRiskSummarySchema = z.object({
  union_id: z.string(),
  name_en: z.string(),
  district: z.string(),
  latitude: z.number(),
  longitude: z.number(),
  smallholder_count: z.number().int().min(0),
  mean_damage_pct: z.number().min(0).max(100),
  mean_rh_pct: z.number().min(0).max(100),
  mean_temp_c: z.number(),
  projected_afm1_ng_l: z.number().min(0),
  risk_tier: AdvisoryTierSchema,
  recommended_action: z.string(),
  last_lab_note: z.string(),
});
export type VillageRiskSummary = z.infer<typeof VillageRiskSummarySchema>;

export const DashboardKpisSchema = z.object({
  active_villages: z.number().int().min(0),
  high_risk_hubs: z.number().int().min(0),
  peak_projected_afm1_ng_l: z.number().min(0),
  testing_efficiency_multiplier: z.number().min(1),
});
export type DashboardKpis = z.infer<typeof DashboardKpisSchema>;

export const DashboardOverviewResponseSchema = z.object({
  kpis: DashboardKpisSchema,
  villages: z.array(VillageRiskSummarySchema),
  generated_at_utc: z.string(),
});
export type DashboardOverviewResponse = z.infer<typeof DashboardOverviewResponseSchema>;

/* ============================================================================
 * 7. Commercial Verification Contracts (mirrors verification/schemas.py)
 * ========================================================================== */
export const VerificationStatusSchema = z.enum([
  "VALID",
  "PHASH_BLOCKED",
  "INVALID_SIGNATURE",
  "NOT_FOUND",
]);
export type VerificationStatus = z.infer<typeof VerificationStatusSchema>;

export const AuditLogItemSchema = z.object({
  event_type: z.enum(["PASS", "PHASH_BLOCKED", "TAMPER_DETECTED"]),
  hamming_distance: z.number().int().nullable().optional(),
  detail: z.string(),
  created_at_utc: z.string(),
});
export type AuditLogItem = z.infer<typeof AuditLogItemSchema>;

export const PassportVerifyResponseSchema = z.object({
  lot_id: z.string(),
  status: VerificationStatusSchema,
  verdict_tier: AdvisoryTierSchema.nullable().optional(),
  damage_pct: z.number().nullable().optional(),
  union_id: z.string().nullable().optional(),
  latitude: z.number().nullable().optional(),
  longitude: z.number().nullable().optional(),
  phash_hex: z.string().nullable().optional(),
  ed25519_signature_b64: z.string().nullable().optional(),
  ledger_digest_sha256: z.string().nullable().optional(),
  issued_at_utc: z.string().nullable().optional(),
  audit_logs: z.array(AuditLogItemSchema),
});
export type PassportVerifyResponse = z.infer<typeof PassportVerifyResponseSchema>;
