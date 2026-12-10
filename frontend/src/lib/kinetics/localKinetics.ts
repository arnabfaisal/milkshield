import type { AdvisoryTier, InterventionType } from "@/types/api";

export interface TrajectoryPoint {
  day: string;
  dayIndex: number;
  baselineAfm1: number;
  projectedAfm1: number;
  euCeiling: number;
}

export interface LocalKineticsResult {
  estimatedFeedAfb1UgKg: number;
  projectedMilkAfm1NgL: number;
  daysUntilHighRisk: number;
  tier: AdvisoryTier;
  reductionPct: number;
  trajectory: TrajectoryPoint[];
}

const INTERVENTION_REDUCTION: Record<InterventionType, number> = {
  none: 0,
  sundry: 0.35,
  pics: 0.55,
};

const EU_CEILING_NG_L = 50;

/**
 * Deterministic client-side feed-to-milk AFM1 carry-over & 7-day trajectory
 * for instant offline What-If simulation in the Farmer PWA.
 * Mirrors the backend NumPy/SciPy kinetic model:
 * - Moisture/temp/storage days drive fungal growth & AFB1 accumulation
 * - Hepatic carry-over rate ~1.7% - 2.5% (2.0% nominal) converts feed AFB1 to milk AFM1
 */
export function computeLocalKinetics(params: {
  damagedKernelPct: number;
  storageDays: number;
  tempC: number;
  rhPct: number;
  intervention: InterventionType;
  weatherAvailable?: boolean;
  /** Substrate multiplier (maize 1.0, mixed 1.12, oilcake 1.42); see feedTypes.ts. */
  feedSusceptibility?: number;
}): LocalKineticsResult {
  const {
    damagedKernelPct,
    storageDays,
    tempC,
    rhPct,
    intervention,
    weatherAvailable = true,
    feedSusceptibility = 1,
  } = params;

  if (!weatherAvailable) {
    return {
      estimatedFeedAfb1UgKg: 0,
      projectedMilkAfm1NgL: 0,
      daysUntilHighRisk: 0,
      tier: "ABSTAIN",
      reductionPct: 0,
      trajectory: [],
    };
  }

  // Environmental stress factor (A. flavus optimal ~28-35C, RH > 75%)
  const tempFactor = Math.max(0.2, Math.min(1.8, 1 + (tempC - 26) * 0.06));
  const rhFactor = Math.max(0.25, Math.min(2.0, 1 + (rhPct - 70) * 0.045));
  const storageFactor = Math.max(0.4, Math.min(2.2, 0.5 + storageDays * 0.045));

  // Base AFB1 (ug/kg) from damaged kernel % and environmental stress
  const baseFeedAfb1 = Math.max(
    1.2,
    damagedKernelPct * 0.42 * tempFactor * rhFactor * storageFactor * feedSusceptibility
  );

  // Hepatic carry-over: ~2.0% of feed AFB1 -> milk AFM1 (ng/L)
  // 1 ug/kg feed * 15 kg DMI/day * 0.02 / 12 L milk ~ 2.5 - 5.0 ng/L per ug/kg
  const carryOverMultiplier = 4.95;
  const baselineAfm1 = Math.round(baseFeedAfb1 * carryOverMultiplier);

  const reduction = INTERVENTION_REDUCTION[intervention];
  const projectedAfm1 = Math.round(baselineAfm1 * (1 - reduction));

  // Daily growth rate under current microclimate
  const dailyGrowthRate =
    rhPct >= 80 && tempC >= 28 ? 0.11 : rhPct >= 70 ? 0.06 : 0.025;
  const interventionGrowthDampener = intervention === "pics" ? 0.25 : intervention === "sundry" ? 0.55 : 1.0;

  const trajectory: TrajectoryPoint[] = [];
  for (let d = 0; d <= 7; d++) {
    const baseVal = Math.round(baselineAfm1 * Math.pow(1 + dailyGrowthRate, d));
    const projVal = Math.round(
      projectedAfm1 * Math.pow(1 + dailyGrowthRate * interventionGrowthDampener, d)
    );
    trajectory.push({
      day: d === 0 ? "আজ" : `+${"০১২৩৪৫৬৭৮৯"[d]}দিন`,
      dayIndex: d,
      baselineAfm1: baseVal,
      projectedAfm1: projVal,
      euCeiling: EU_CEILING_NG_L,
    });
  }

  // Days until high-risk (> 100 ng/L) or EU ceiling breach (> 50 ng/L)
  let daysUntilHighRisk = 30;
  if (projectedAfm1 >= 100) {
    daysUntilHighRisk = 0;
  } else {
    for (let d = 1; d <= 30; d++) {
      const val = projectedAfm1 * Math.pow(1 + dailyGrowthRate * interventionGrowthDampener, d);
      if (val >= 100) {
        daysUntilHighRisk = d;
        break;
      }
    }
  }

  let tier: AdvisoryTier = "GREEN";
  if (projectedAfm1 >= 100 || damagedKernelPct >= 25) {
    tier = "RED";
  } else if (projectedAfm1 >= EU_CEILING_NG_L || damagedKernelPct >= 10) {
    tier = "AMBER";
  }

  return {
    estimatedFeedAfb1UgKg: Number(baseFeedAfb1.toFixed(1)),
    projectedMilkAfm1NgL: projectedAfm1,
    daysUntilHighRisk,
    tier,
    reductionPct: Math.round(reduction * 100),
    trajectory,
  };
}
