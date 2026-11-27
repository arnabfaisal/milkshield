"""Scientific & regulatory constants for A. flavus growth and bovine AFM1 carry-over.

All kinetic constants are isolated here with literature & regulatory citations
so functions contain zero magic numbers (see .agents/rules/03-ml-vision-kinetics.md).
"""

from __future__ import annotations

# Aspergillus flavus cardinal growth temperatures (°C)
# Citation: Pitt & Miscamble (1995); Giorni et al. (2008), J. Food Protection
A_FLAVUS_T_MIN_C: float = 10.0
A_FLAVUS_T_OPT_C: float = 32.5
A_FLAVUS_T_MAX_C: float = 42.0

# Minimum relative humidity (%) / water activity (aw >= 0.78) supporting aflatoxinogenesis
# Citation: Marin et al. (2012), Int. J. Food Microbiology
A_FLAVUS_MIN_AW: float = 0.78
A_FLAVUS_RH_THRESHOLD_PCT: float = 75.0

# Bovine hepatic hydroxylation carry-over rate (feed AFB1 -> milk AFM1)
# Citation: Britzi et al. (2013), Toxins; EFSA CONTAM Panel (2020)
HEPATIC_CARRYOVER_MIN_PCT: float = 1.7
HEPATIC_CARRYOVER_NOMINAL_PCT: float = 2.0
HEPATIC_CARRYOVER_MAX_PCT: float = 2.5

# Regulatory milk AFM1 thresholds (ng/L)
# Citation: Commission Regulation (EU) 2023/915 (infants/dairy benchmark = 50 ng/L)
EU_AFM1_LIMIT_NG_L: float = 50.0
HIGH_RISK_AFM1_THRESHOLD_NG_L: float = 85.0

# Intervention reduction multipliers (empirically calibrated field targets)
INTERVENTION_MULTIPLIERS: dict[str, float] = {
    "none": 1.0,
    "sundry": 0.65,  # -35% projected accumulation via 2-day sun drying
    "pics": 0.45,    # -55% projected accumulation via hermetic PICS bagging
}
