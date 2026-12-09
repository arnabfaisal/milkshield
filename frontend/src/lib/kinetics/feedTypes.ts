import type { AdvisoryTier, FeedType, ScriptId } from "@/types/api";

/**
 * Feed types a farmer can check. Only maize has a trained photo model; oilcake and
 * mixed concentrate are judged from storage time, local weather and how readily the
 * substrate supports Aspergillus growth.
 *
 * `susceptibility` mirrors FEED_SUBSTRATE_SUSCEPTIBILITY in
 * backend/app/modules/kinetics/constants.py — keep the two in step.
 */
export interface FeedTypeOption {
  id: FeedType;
  labelBn: string;
  labelEn: string;
  photoCheck: boolean;
  susceptibility: number;
}

export const FEED_TYPE_OPTIONS: readonly FeedTypeOption[] = [
  { id: "maize", labelBn: "ভুট্টা", labelEn: "Maize", photoCheck: true, susceptibility: 1.0 },
  { id: "oilcake", labelBn: "খৈল", labelEn: "Oilcake", photoCheck: false, susceptibility: 1.42 },
  { id: "mixed", labelBn: "দানাদার মিশ্র", labelEn: "Mixed feed", photoCheck: false, susceptibility: 1.12 },
];

/**
 * Damage assumed when no photo check is possible. 10% is the AMBER damage threshold
 * in localKinetics, so an unchecked feed starts at "caution", never at "safe".
 * It is an assumption, not a measurement.
 */
export const UNVERIFIED_DAMAGE_PROXY_PCT = 10;

/** "How long has this feed been stored?" — answered before any result is shown. */
export type StorageAnswerId = "under_1w" | "1_to_3w" | "over_3w";
export interface StorageAnswer {
  id: StorageAnswerId;
  labelBn: string;
  labelEn: string;
  /** Representative storage days fed to the kinetics; the slider can fine-tune it. */
  days: number;
}
export const STORAGE_ANSWERS: readonly StorageAnswer[] = [
  { id: "under_1w", labelBn: "১ সপ্তাহের কম", labelEn: "Under 1 week", days: 4 },
  { id: "1_to_3w", labelBn: "১–৩ সপ্তাহ", labelEn: "1–3 weeks", days: 14 },
  { id: "over_3w", labelBn: "৩ সপ্তাহের বেশি", labelEn: "Over 3 weeks", days: 28 },
];

/**
 * "How much of the feed looks bad (mould, clumps, black/green spots, musty smell)?"
 * A farmer's visual estimate, not a measurement. Aflatoxin itself is invisible, so
 * "none visible" still assumes the caution-level proxy instead of zero damage.
 */
export type DamageAnswerId = "none" | "little" | "quarter" | "half";
export interface DamageAnswer {
  id: DamageAnswerId;
  labelBn: string;
  labelEn: string;
  /** Share of the pie icon to shade (0–1). */
  fraction: number;
  /** Damage % fed to the kinetics. */
  damagePct: number;
}
export const DAMAGE_ANSWERS: readonly DamageAnswer[] = [
  { id: "none", labelBn: "দেখা যায় না", labelEn: "None visible", fraction: 0, damagePct: 10 },
  { id: "little", labelBn: "অল্প", labelEn: "A little", fraction: 0.1, damagePct: 15 },
  { id: "quarter", labelBn: "চার ভাগের এক ভাগ", labelEn: "About a quarter", fraction: 0.25, damagePct: 25 },
  { id: "half", labelBn: "অর্ধেক বা বেশি", labelEn: "Half or more", fraction: 0.5, damagePct: 50 },
];

export function getStorageAnswer(id: StorageAnswerId): StorageAnswer {
  const answer = STORAGE_ANSWERS.find((candidate) => candidate.id === id);
  if (!answer) throw new Error(`Unknown storage answer: ${id}`);
  return answer;
}

export function getDamageAnswer(id: DamageAnswerId): DamageAnswer {
  const answer = DAMAGE_ANSWERS.find((candidate) => candidate.id === id);
  if (!answer) throw new Error(`Unknown damage answer: ${id}`);
  return answer;
}

/** Damage % for the kinetics: the farmer's answer, never below the caution proxy. */
export function damagePctForAnswer(id: DamageAnswerId | null): number {
  if (id === null) return UNVERIFIED_DAMAGE_PROXY_PCT;
  return Math.max(UNVERIFIED_DAMAGE_PROXY_PCT, getDamageAnswer(id).damagePct);
}

export function getFeedTypeOption(id: FeedType): FeedTypeOption {
  const option = FEED_TYPE_OPTIONS.find((candidate) => candidate.id === id);
  if (!option) throw new Error(`Unknown feed type: ${id}`);
  return option;
}

export function isPhotoCheckedFeed(id: FeedType): boolean {
  return getFeedTypeOption(id).photoCheck;
}

/**
 * Tier for a feed checked without a photo. Fail-safe: missing weather abstains, and
 * the result is never GREEN because nobody has looked at the feed — the best case is
 * AMBER (verify with a strip test).
 */
export function resolveStorageOnlyTier(params: {
  weatherAvailable: boolean;
  kineticsTier: AdvisoryTier;
}): AdvisoryTier {
  if (!params.weatherAvailable || params.kineticsTier === "ABSTAIN") return "ABSTAIN";
  return params.kineticsTier === "RED" ? "RED" : "AMBER";
}

/** Fixed advisory script for a storage-only tier (feed-agnostic wording for RED). */
export function storageOnlyScriptId(tier: AdvisoryTier): ScriptId {
  if (tier === "ABSTAIN") return "MS_ABSTAIN_WEATHER_01";
  if (tier === "RED") return "MS_RED_FEED_01";
  return "MS_AMBER_01";
}
