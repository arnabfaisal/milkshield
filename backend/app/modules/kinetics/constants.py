"""Scientific & regulatory constants for A. flavus growth and bovine AFM1 carry-over.

All kinetic, physiological, and regulatory constants are centralized here with
peer-reviewed and regulatory citations so service functions contain zero magic numbers
(see .agents/rules/03-ml-vision-kinetics.md).
"""

from __future__ import annotations

from typing import Literal

# ---------------------------------------------------------------------------
# 1. Aspergillus flavus Cardinal Temperature Limits (°C)
# Citations:
#   - Pitt & Miscamble (1995), J. Applied Bacteriology 79(5):527-534
#   - Rosso et al. (1993), J. Theoretical Biology 162(4):447-463 (CTMI formulation)
#   - Giorni et al. (2008), J. Food Protection 71(1):134-141
#   - Abdel-Hadi et al. (2012), Int. J. Food Microbiology 154(1-2):1-7
# ---------------------------------------------------------------------------
A_FLAVUS_T_MIN_C: float = 10.0
A_FLAVUS_T_OPT_C: float = 32.5
A_FLAVUS_T_PLATEAU_MAX_C: float = 37.5  # Upper bound of monsoon peak activity before heat stress
A_FLAVUS_T_MAX_C: float = 42.0

# ---------------------------------------------------------------------------
# 2. Water Activity (aw) & Equilibrium Relative Humidity (RH %) Thresholds
# Citations:
#   - Marin et al. (2012), Int. J. Food Microbiology 156(2):104-110 (aw >= 0.78)
#   - Abdel-Hadi et al. (2012), Int. J. Food Microbiology (aflatoxinogenesis aw ramp)
# ---------------------------------------------------------------------------
A_FLAVUS_MIN_AW: float = 0.78
A_FLAVUS_RH_THRESHOLD_PCT: float = 75.0
RH_PERCENT_SCALE: float = 100.0
# Grain respiration microclimate offset inside woven polypropylene storage bags (~+0.04 aw)
AW_BAG_RESPIRATION_OFFSET: float = 0.04
AW_EFFECTIVE_CEILING: float = 1.0 + AW_BAG_RESPIRATION_OFFSET
AW_RESPONSE_EXPONENT: float = 0.55

# ---------------------------------------------------------------------------
# 3. Fungal Proliferation & Logistic AFB1 Accumulation Parameters
# Citations:
#   - Baranyi & Roberts (1994), Int. J. Food Microbiology 23:277-294 (logistic growth)
#   - Marin et al. (2012), Int. J. Food Microbiology (broken pericarp colonization)
# ---------------------------------------------------------------------------
A_FLAVUS_MAX_SPECIFIC_GROWTH_PER_HOUR: float = 0.0036  # h^-1 calibrated to BD storage
AFB1_CARRYING_CAPACITY_UG_KG: float = 32.0  # Asymptotic maize/oilcake AFB1 saturation (µg/kg)
BASE_INITIAL_AFB1_UG_KG: float = 0.85  # Basal pre-storage load in intact grain (µg/kg)
DAMAGE_INITIAL_AFB1_COEFF: float = 0.165  # Incremental pre-storage AFB1 per % broken/moldy kernel
DAMAGE_RATE_BASE_FACTOR: float = 0.50  # Baseline colonization susceptibility on intact pericarp
DAMAGE_RATE_SLOPE_PER_PCT: float = 0.022  # Proliferation acceleration per % physical damage
EXP_GROWTH_CLAMP: float = 50.0  # Numerical overflow guard for exp(G)

# Relative substrate susceptibility by feed matrix (oilcake retains higher lipid/moisture load)
FEED_SUBSTRATE_SUSCEPTIBILITY: dict[Literal["maize", "oilcake", "mixed"], float] = {
    "maize": 1.00,
    "mixed": 1.12,
    "oilcake": 1.42,
}

# ---------------------------------------------------------------------------
# 4. Bovine Hepatic Hydroxylation Carry-Over (Feed AFB1 -> Milk AFM1)
# Citations:
#   - Britzi et al. (2013), Toxins 5(6):1102-1114 (1.7%-2.5% transfer across lactation)
#   - Veldman et al. (1992), Animal Production 55:163-168 (2.0% nominal mid-lactation)
#   - EFSA CONTAM Panel (2020), EFSA Journal 18(3):e06040
#   - FAO / BLRI Bangladesh smallholder crossbred ration benchmark: 4.5 kg/d concentrate, 9.0 L/d milk
# ---------------------------------------------------------------------------
HEPATIC_CARRYOVER_MIN_PCT: float = 1.7
HEPATIC_CARRYOVER_NOMINAL_PCT: float = 2.0
HEPATIC_CARRYOVER_MAX_PCT: float = 2.5
PERCENT_SCALE: float = 100.0
DAIRY_COW_CONCENTRATE_DMI_KG_DAY: float = 4.5
DAIRY_COW_MILK_YIELD_L_DAY: float = 9.0
UG_PER_L_TO_NG_PER_L: float = 1000.0

# ---------------------------------------------------------------------------
# 5. Regulatory Thresholds & Fattah & Habib (2026) Bangladesh Dairy Baselines
# Citations:
#   - Commission Regulation (EU) 2023/915 (maximum milk AFM1 = 50 ng/L)
#   - Fattah & Habib (2026): 83% of Bangladesh raw milk samples exceed 50 ng/L EU limit
# ---------------------------------------------------------------------------
EU_AFM1_LIMIT_NG_L: float = 50.0
HIGH_RISK_AFM1_THRESHOLD_NG_L: float = 85.0
FATTAH_HABIB_2026_EXCEEDANCE_PCT: float = 83.0
FATTAH_HABIB_2026_DEFAULT_BASELINE_AFM1_NG_L: float = 62.0

UNION_BASELINE_AFM1_NG_L: dict[str, float] = {
    "shahjadpur": 136.0,
    "bera": 112.0,
    "sirajdikhan": 71.0,
    "savar": 62.0,
    "patiya": 44.0,
    "sherpur": 14.0,
}

# ---------------------------------------------------------------------------
# 6. Storage Interventions (What-If Deltas)
# Citations:
#   - Murdock & Baoua (2014), J. Stored Products Research 58:3-11 (PICS hermetic O2 depletion)
#   - Villers et al. (2014), Food Security (hermetic mycotoxin suppression)
# ---------------------------------------------------------------------------
INTERVENTION_MULTIPLIERS: dict[str, float] = {
    "none": 1.00,
    "sundry": 0.65,  # -35% projected carry-over via 2-day solar drying
    "pics": 0.45,    # -55% projected carry-over via hermetic PICS bagging
}

INTERVENTION_DAILY_GROWTH_DAMPING: dict[str, float] = {
    "none": 1.00,
    "sundry": 0.35,  # Reduced aw slows subsequent 7-day proliferation
    "pics": 0.12,    # Hermetic hypoxia/hypercarbia nearly arrests 7-day proliferation
}

# ---------------------------------------------------------------------------
# 7. Risk Scoring, Countdown Horizon & Bayesian Lab Calibration Bounds
# ---------------------------------------------------------------------------
RISK_SCORE_MIN: float = 0.0
RISK_SCORE_MAX: float = 100.0
RISK_SCORE_EU_ANCHOR: float = 50.0
RISK_SCORE_HIGH_RISK_ANCHOR: float = 75.0
RISK_SCORE_SATURATION_SCALE_NG_L: float = 80.0

HOURS_PER_DAY: int = 24
TRAJECTORY_HORIZON_DAYS: int = 7
COUNTDOWN_MIN_DAYS: int = 0
COUNTDOWN_MAX_DAYS: int = 30
MIN_POSITIVE_GROWTH_RATE: float = 1e-9

CALIBRATION_FACTOR_MIN: float = 0.25
CALIBRATION_FACTOR_MAX: float = 3.0
ASSAY_RELIABILITY_WEIGHTS: dict[Literal["ELISA", "Strip", "HPLC"], float] = {
    "HPLC": 1.00,
    "ELISA": 0.92,
    "Strip": 0.75,
}
