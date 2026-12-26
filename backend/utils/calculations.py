"""
backend/utils/calculations.py
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

PURPOSE
───────
Pure, deterministic calculation functions for the live recomputation path
(AdvisorService / POST /advisor). Every function below is extracted from
Notebook 12 — Residential Solar Investment Advisor — with formulas
preserved exactly as written in the notebook.

SOURCE NOTEBOOK
───────────────
  Notebook 12 — Residential Solar Investment Advisor
    §5  Monthly Consumption Estimation     (Cell 12) → estimate_consumption
    §6  System Size Recommendation Engine  (Cell 14) → recommend_system_sizes
    §7  Annual Energy Generation           (Cell 16) → annual_generation
    §8  Financial Analysis                 (Cell 18) → calc_subsidy,
                                                        net_cost,
                                                        lifetime_savings_series,
                                                        simple_payback
    §9  Investment Recommendation Engine   (Cell 20) → investment_recommendation

FUNCTIONS DELIBERATELY NOT EXTRACTED HERE (per extraction audit)
──────────────────────────────────────────────────────────────
  generate_explanation()   NB12 §10, Cell 22 — text/template rendering,
                            not numerical calculation. Belongs in a
                            presentation/explanations module, not here.
  what_if_analysis()       NB12 §11, Cell 24 — orchestration over the
                            functions below; no corresponding endpoint
                            contract exists yet in schemas/advisor_request.py.
  full_advisor_report()    NB12 §12, Cell 26 — mixes computation with
                            print()-based reporting; not a pure function.
  get_city_row()           NB12 §2, Cell 5  — superseded by
                            data/data_loader.py's typed accessors.

DEPENDENCIES
────────────
  Standard library : typing (Dict, List, Tuple) — type hints only.
  Internal         : .constants (engineering/financial constants, NB12 §3).
  Explicitly NOT imported: fastapi, pydantic, any backend/services/* module,
  data/data_loader.py. No file I/O is performed anywhere in this module.

A NOTE ON investment_recommendation()
──────────────────────────────────────
  In the source notebook, this function resolves a suitability rank via
  a local SUITABILITY_RANK dict keyed on suitability label strings:
      rank = SUITABILITY_RANK.get(suitability_label, 0)
  Two incompatible versions of that dict exist across the codebase: an
  emoji-keyed version in NB12 §9 Cell 20, and a clean-label version that
  is the single authoritative copy in data/data_loader.py. Importing
  data_loader.py here is disallowed (this module must stay free of
  DataLoader imports), and duplicating either dict would reintroduce the
  exact inconsistency the extraction audit flagged.

  Resolution: this function accepts the already-resolved integer rank
  (`suitability_rank`) instead of the label string. The caller (typically
  AdvisorService) supplies it from SDSFRow.suitability_rank, which is
  computed once, authoritatively, in data/data_loader.py. The decision
  logic itself — the threshold comparisons on rank / payback_years /
  budget_adequate — is otherwise byte-for-byte identical to the notebook.

TESTING INSTRUCTIONS
─────────────────────
  This module has no __main__ smoke test by design (pure functions,
  no side effects to exercise standalone). Validate via
  backend/tests/test_calculations.py (Phase 5), exercising each function
  against the worked examples in NB12 (e.g. the three sample profiles in
  NB12 §4, Cell 10, and their results in §6/§7/§8).
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Dict, List, Optional, Tuple

from .constants import (
    AREA_PER_KW,
    CONSUMPTION_SIZING_FACTOR_MIN,
    CONSUMPTION_SIZING_FACTOR_REC,
    COST_PER_KW,
    DEGRAD_RATE,
    HIGHLY_REC_PAYBACK_YEARS,
    HIGHLY_REC_SUITABILITY_RANK,
    LIFETIME,
    MAX_PHASE1_KW,
    MAX_VIABLE_PAYBACK_YEARS,
    MIN_ANNUAL_SAVINGS_INR,
    MIN_HIGH_REC_COVERAGE_RATIO,
    MIN_MEANINGFUL_SAVINGS_RATIO,
    MIN_SYS_KW,
    MODERATE_SUITABILITY_RANK,
    PERF_RATIO,
    RECOMMENDED_PAYBACK_YEARS,
    RECOMMENDED_SUITABILITY_RANK,
    ROOF_UTIL,
    SQ_FT_TO_M2,
    SUBSIDY_3TO10KW,
    SUBSIDY_BELOW_3KW,
    TARIFF,
    TARIFF_ESC,
)

# ─────────────────────────────────────────────────────────────────────────────
# NB12 §5 — Monthly Consumption Estimation (Cell 12)
# ─────────────────────────────────────────────────────────────────────────────

def estimate_consumption(monthly_bill_inr: float, tariff_inr_kwh: float) -> Tuple[float, float]:
    """
    Estimate monthly and annual electricity consumption from a bill amount.

    Formula (unmodified, NB12 §5):
        monthly_kwh = monthly_bill_inr / tariff_inr_kwh
        annual_kwh  = monthly_kwh * 12

    Parameters
    ----------
    monthly_bill_inr : float — Average monthly electricity bill (₹).
    tariff_inr_kwh    : float — Applicable electricity tariff (₹/kWh).

    Returns
    -------
    Tuple[float, float] — (monthly_kwh, annual_kwh).
    """
    monthly_kwh = monthly_bill_inr / tariff_inr_kwh
    annual_kwh = monthly_kwh * 12
    return monthly_kwh, annual_kwh


# ─────────────────────────────────────────────────────────────────────────────
# NB12 §6 — System Size Recommendation Engine (Cell 14)
# ─────────────────────────────────────────────────────────────────────────────

def _snap_to_half_kw(value: float, floor_kw: float) -> float:
    """
    Round to the nearest 0.5 kW (standard commercially available system
    sizes), floored at `floor_kw`.

    Extracted from the nested `snap()` closure inside the notebook's
    recommend_system_sizes() (NB12 §6, Cell 14) and pulled out as a
    private module-level helper per the extraction audit. Formula
    unmodified: max(floor_kw, round(value * 2) / 2).
    """
    return max(floor_kw, round(value * 2) / 2)


def recommend_system_sizes(
    annual_kwh: float,
    roof_sqft: float,
    budget_inr: float,
    mean_ghi: float,
    p10_ghi: float,
    tariff: float = TARIFF,
    cost_kw: float = COST_PER_KW,
    perf: float = PERF_RATIO,
    area_kw: float = AREA_PER_KW,
    roof_util: float = ROOF_UTIL,
    min_kw: float = MIN_SYS_KW,
    max_kw: float = MAX_PHASE1_KW,
) -> Dict[str, float]:
    """
    Compute minimum, recommended, and maximum feasible system sizes (kW),
    rounded to the nearest 0.5 kW.

    Formula (unmodified, NB12 §6):
        roof_m2          = roof_sqft * SQ_FT_TO_M2
        usable_m2        = roof_m2 * roof_util
        min_kw_cons       = (annual_kwh * 0.60) / (p10_ghi  * 365 * perf)
        rec_kw_cons       = (annual_kwh * 0.80) / (mean_ghi * 365 * perf)
        max_kw_roof       = usable_m2 / area_kw
        max_kw_budget     = budget_inr / cost_kw
        max_kw_feasible   = min(max_kw_roof, max_kw_budget, max_kw)
        (then snapped to nearest 0.5 kW, with Min <= Rec <= Max enforced)

    Invariant guaranteed: Min_kW <= Rec_kW <= Max_kW for every output,
    enforced inside the function exactly as in the notebook.

    NOTE: `tariff` is accepted for signature parity with the source
    notebook (NB12 §6, Cell 14), which also declares this parameter but
    never references it in the function body. Preserved as-is — this is
    a notebook artifact, not a defect introduced during extraction.

    Parameters
    ----------
    annual_kwh  : float — Estimated annual electricity consumption (kWh).
    roof_sqft   : float — Total flat roof area available (sq ft).
    budget_inr  : float — Maximum capital available for solar (₹).
    mean_ghi    : float — Mean predicted GHI for the city (kWh/m²/day).
    p10_ghi     : float — 10th-percentile GHI for the city (kWh/m²/day).
    tariff      : float — Unused in this notebook's formula; retained
                  for signature parity. Default: TARIFF.
    cost_kw     : float — Installed system cost (₹/kW). Default: COST_PER_KW.
    perf        : float — Performance ratio. Default: PERF_RATIO.
    area_kw     : float — Roof area required per kW (m²/kW). Default: AREA_PER_KW.
    roof_util   : float — Usable roof fraction. Default: ROOF_UTIL.
    min_kw      : float — Minimum viable system size (kW). Default: MIN_SYS_KW.
    max_kw      : float — Maximum single-phase system size (kW). Default: MAX_PHASE1_KW.

    Returns
    -------
    Dict[str, float] — {"Min_kW", "Rec_kW", "Max_kW", "Roof_m2"}.
    """
    roof_m2 = roof_sqft * SQ_FT_TO_M2
    usable_m2 = roof_m2 * roof_util

    # Consumption-based sizing
    min_kw_cons = (annual_kwh * 0.60) / (p10_ghi * 365 * perf)   # conservative GHI
    rec_kw_cons = (annual_kwh * 0.80) / (mean_ghi * 365 * perf)  # mean GHI

    # Physical / financial / regulatory constraints
    max_kw_roof = usable_m2 / area_kw
    max_kw_budget = budget_inr / cost_kw
    max_kw_feasible = min(max_kw_roof, max_kw_budget, max_kw)

    # Round to nearest 0.5 kW; floor at min_kw
    min_kw_final = _snap_to_half_kw(min_kw_cons, min_kw)
    max_kw_final = _snap_to_half_kw(max_kw_feasible, min_kw)

    # Recommended: consumption-driven but capped by feasibility
    rec_kw_final = _snap_to_half_kw(min(rec_kw_cons, max_kw_feasible), min_kw)

    # Enforce lower bound: Rec >= Min
    if rec_kw_final < min_kw_final:
        rec_kw_final = min_kw_final

    # Enforce upper bound: Rec <= Max
    # (can occur when min_kw_final > max_kw_final on very constrained roofs)
    if rec_kw_final > max_kw_final:
        rec_kw_final = max_kw_final

    return {
        "Min_kW": min_kw_final,
        "Rec_kW": rec_kw_final,
        "Max_kW": max_kw_final,
        "Roof_m2": round(usable_m2, 1),
    }


# ─────────────────────────────────────────────────────────────────────────────
# NB12 §7 — Annual Energy Generation (Cell 16)
# ─────────────────────────────────────────────────────────────────────────────

def annual_generation(system_kw: float, ghi: float, pr: float = PERF_RATIO) -> float:
    """
    Annual generation (kWh) for a system of `system_kw` kW under `ghi`
    irradiance.

    Formula (unmodified, NB12 §7):
        E_annual = system_kw * ghi * 365 * pr

    Parameters
    ----------
    system_kw : float — Installed system capacity (kW).
    ghi       : float — Irradiance to apply (kWh/m²/day) — typically the
                city's Mean / P10 / P50 / P90 GHI value.
    pr        : float — Performance ratio. Default: PERF_RATIO.

    Returns
    -------
    float — Annual generation (kWh).
    """
    return system_kw * ghi * 365 * pr


# ─────────────────────────────────────────────────────────────────────────────
# NB12 §8 — Financial Analysis (Cell 18)
# ─────────────────────────────────────────────────────────────────────────────

def calc_subsidy(
    system_kw: float,
    cost_kw: float = COST_PER_KW,
    sub1: float = SUBSIDY_BELOW_3KW,
    sub2: float = SUBSIDY_3TO10KW,
) -> float:
    """
    PM Surya Ghar Muft Bijli Yojana subsidy (₹).

    Formula (unmodified, NB12 §8):
        tier1   = min(system_kw, 3.0)
        tier2   = max(0.0, min(system_kw, 10.0) - 3.0)
        subsidy = sub1 * cost_kw * tier1 + sub2 * cost_kw * tier2

    NOTE: the 3.0 / 10.0 tier breakpoints are hardcoded literals in the
    source notebook (10.0 corresponds numerically to MAX_PHASE1_KW).
    Preserved exactly as written rather than substituted with the
    constant, per the "preserve formulas exactly" extraction rule.

    Parameters
    ----------
    system_kw : float — Installed system capacity (kW).
    cost_kw   : float — Installed system cost (₹/kW). Default: COST_PER_KW.
    sub1      : float — Subsidy fraction for capacity ≤ 3 kW. Default: SUBSIDY_BELOW_3KW.
    sub2      : float — Subsidy fraction for incremental capacity 3–10 kW. Default: SUBSIDY_3TO10KW.

    Returns
    -------
    float — Subsidy amount (₹).
    """
    tier1 = min(system_kw, 3.0)
    tier2 = max(0.0, min(system_kw, 10.0) - 3.0)
    return sub1 * cost_kw * tier1 + sub2 * cost_kw * tier2


def net_cost(system_kw: float, cost_kw: float = COST_PER_KW) -> float:
    """
    Net installed system cost after government subsidy (₹).

    Formula (unmodified, NB12 §8):
        gross   = system_kw * cost_kw
        net     = gross - calc_subsidy(system_kw, cost_kw)

    Parameters
    ----------
    system_kw : float — Installed system capacity (kW).
    cost_kw   : float — Installed system cost (₹/kW). Default: COST_PER_KW.

    Returns
    -------
    float — Net system cost after subsidy (₹).
    """
    gross = system_kw * cost_kw
    return gross - calc_subsidy(system_kw, cost_kw)


def lifetime_savings_series(
    annual_gen_kwh: float,
    tariff: float,
    years: int = LIFETIME,
    degrad: float = DEGRAD_RATE,
    esc: float = TARIFF_ESC,
) -> List[float]:
    """
    Annual savings (₹) for each year over the system lifetime, accounting
    for panel degradation and tariff escalation.

    Formula (unmodified, NB12 §8):
        S_n = annual_gen_kwh * (1 - degrad)^(n-1) * tariff * (1 + esc)^(n-1)
        for n = 1 .. years

    Parameters
    ----------
    annual_gen_kwh : float — Annual energy generation in Year 1 (kWh).
    tariff         : float — Electricity tariff (₹/kWh).
    years          : int — System lifetime (years). Default: LIFETIME.
    degrad         : float — Annual panel degradation (fraction). Default: DEGRAD_RATE.
    esc            : float — Annual tariff escalation (fraction). Default: TARIFF_ESC.

    Returns
    -------
    List[float] — Annual savings (₹) for each year, length == years.
    """
    return [
        annual_gen_kwh * (1 - degrad) ** (n - 1) * tariff * (1 + esc) ** (n - 1)
        for n in range(1, years + 1)
    ]


def simple_payback(net_cost_inr: float, year1_savings: float) -> float:
    """
    Simple payback period (years).

    Formula (unmodified, NB12 §8):
        payback = net_cost_inr / year1_savings   if year1_savings > 0
        payback = inf                              otherwise

    NOTE: returns float('inf') when year1_savings <= 0, exactly as in
    the notebook. JSON has no native infinity representation; callers at
    the API boundary (e.g. response schemas) are responsible for handling
    that conversion — this module performs no such handling, since it
    must remain free of Pydantic/FastAPI concerns.

    Parameters
    ----------
    net_cost_inr  : float — Net system cost after subsidy (₹).
    year1_savings : float — Year-1 electricity savings (₹).

    Returns
    -------
    float — Payback period in years, or float('inf') if year1_savings <= 0.
    """
    if year1_savings <= 0:
        return float("inf")
    return net_cost_inr / year1_savings


# ─────────────────────────────────────────────────────────────────────────────
# NB12 §9 — Investment Recommendation Engine (Cell 20)
# ─────────────────────────────────────────────────────────────────────────────

def investment_recommendation(
    suitability_rank: int,
    payback_years: float,
    budget_adequate: bool,
) -> Tuple[str, str]:
    """
    Rule-based investment recommendation.

    Decision logic (unmodified, NB12 §9):
        if payback_years > 15 or rank == 0:
            -> ('Not Recommended', 'HIGH_PAYBACK_OR_LOW_SUIT')
        elif rank == 3 and payback_years <= 7 and budget_adequate:
            -> ('Highly Recommended', 'STRONG_RESOURCE_SHORT_PAYBACK')
        elif rank >= 2 and payback_years <= 10:
            -> ('Recommended', 'GOOD_RESOURCE_REASONABLE_PAYBACK')
        elif rank >= 1 and payback_years <= 15:
            -> ('Consider Carefully', 'MODERATE_RESOURCE_OR_LONGER_PAYBACK')
        else:
            -> ('Not Recommended', 'HIGH_PAYBACK_OR_LOW_SUIT')

    NOTE ON `suitability_rank`: the notebook resolves this value via a
    local `SUITABILITY_RANK.get(suitability_label, 0)` lookup. That dict
    is intentionally NOT reproduced in this module — see the module-level
    docstring for why. Callers must pass the pre-resolved integer rank
    (3 = Highly Suitable, 2 = Suitable, 1 = Moderately Suitable,
    0 = Less Suitable / unknown), sourced from the single authoritative
    mapping in data/data_loader.py (e.g. SDSFRow.suitability_rank). The
    threshold comparisons below are otherwise identical to the notebook.

    Parameters
    ----------
    suitability_rank : int — Pre-resolved suitability rank (0-3).
    payback_years    : float — Simple payback period (years).
    budget_adequate  : bool — Whether the homeowner's budget covers the
                       net system cost.

    Returns
    -------
    Tuple[str, str] — (recommendation_str, rationale_code).
    """
    rank = suitability_rank

    if payback_years > 15 or rank == 0:
        return "Not Recommended", "HIGH_PAYBACK_OR_LOW_SUIT"
    elif not budget_adequate:
        return "Not Recommended", "INSUFFICIENT_BUDGET"
    elif rank == 3 and payback_years <= 7 and budget_adequate:
        return "Highly Recommended", "STRONG_RESOURCE_SHORT_PAYBACK"
    elif rank >= 2 and payback_years <= 10:
        return "Recommended", "GOOD_RESOURCE_REASONABLE_PAYBACK"
    elif rank >= 1 and payback_years <= 15:
        return "Consider Carefully", "MODERATE_RESOURCE_OR_LONGER_PAYBACK"
    else:
        return "Not Recommended", "HIGH_PAYBACK_OR_LOW_SUIT"


def _floor_to_half_kw(value: float) -> float:
    """
    Floor to the nearest 0.5 kW so physical roof limits and upfront budget
    limits are NEVER rounded upward into an infeasible system size.
    """
    if value <= 0:
        return 0.0
    return math.floor(value * 2.0 + 1e-9) / 2.0


def required_roof_area_sqft(
    system_kw: float,
    area_kw: float = AREA_PER_KW,
    roof_util: float = ROOF_UTIL,
) -> float:
    """Total flat roof area (sq ft) required to accommodate `system_kw`."""
    if system_kw <= 0:
        return 0.0
    return (system_kw * area_kw) / (SQ_FT_TO_M2 * roof_util)


def assess_solar_investment(
    monthly_bill_inr: float,
    roof_sqft: float,
    budget_inr: float,
    mean_ghi: float,
    p10_ghi: float,
    suitability_label: str,
    suitability_rank: int,
    tariff: float = TARIFF,
    cost_kw: float = COST_PER_KW,
    perf: float = PERF_RATIO,
    area_kw: float = AREA_PER_KW,
    roof_util: float = ROOF_UTIL,
    min_kw: float = MIN_SYS_KW,
    max_kw: float = MAX_PHASE1_KW,
) -> Dict[str, object]:
    """
    Full separated assessment:
      A. Climate & Solar Resource suitability (passed in from SDSF/XGBoost)
      B. Technical feasibility (consumption sizing + usable roof capacity)
      C. Financial feasibility (gross cost, estimated subsidy, net cost, budget,
         savings, payback, ROI, 25-year net benefit)
      D. Multi-gate recommendation engine returning one of:
         - "Highly Recommended"
         - "Recommended with Conditions"
         - "Not Currently Feasible"
         - "Not Recommended"

    Never silently clamps an infeasible roof, budget, or bill upward into a
    recommended system. When solar is infeasible, system_size_kw is 0.0 and
    all financial projections for that installation are 0 / None.
    """
    # ── A. Climate status ────────────────────────────────────────────────────
    if suitability_rank >= HIGHLY_REC_SUITABILITY_RANK:
        climate_status = "Highly Suitable"
        climate_feasible = True
    elif suitability_rank >= RECOMMENDED_SUITABILITY_RANK:
        climate_status = "Suitable"
        climate_feasible = True
    elif suitability_rank >= MODERATE_SUITABILITY_RANK:
        climate_status = "Moderately Suitable"
        climate_feasible = True
    else:
        climate_status = "Poor"
        climate_feasible = False

    # ── B. Consumption & Technical Sizing ────────────────────────────────────
    monthly_kwh, annual_kwh = estimate_consumption(monthly_bill_inr, tariff)

    # Ideal consumption-driven system size (0.80 of annual demand at mean GHI)
    raw_target_kw = (annual_kwh * CONSUMPTION_SIZING_FACTOR_REC) / (mean_ghi * 365 * perf)
    raw_min_kw = (annual_kwh * CONSUMPTION_SIZING_FACTOR_MIN) / (p10_ghi * 365 * perf)
    consumption_feasible = raw_target_kw >= min_kw

    # Target system size capped at single-phase DISCOM limit
    target_kw = (
        min(max_kw, _snap_to_half_kw(raw_target_kw, min_kw))
        if consumption_feasible
        else 0.0
    )

    # Usable roof area & physical capacity (floored — never exceeds roof)
    usable_roof_m2 = roof_sqft * SQ_FT_TO_M2 * roof_util
    raw_max_roof_kw = usable_roof_m2 / area_kw
    max_roof_kw = min(max_kw, _floor_to_half_kw(raw_max_roof_kw))
    roof_physically_fits_min = raw_max_roof_kw >= min_kw

    # Reference minimum system cost (1.0 kW)
    min_sys_gross = round(min_kw * cost_kw)
    min_sys_net = round(net_cost(min_kw, cost_kw))

    # Minimum monthly bill where raw_target_kw reaches min_kw
    min_viable_monthly_bill = round(
        ((min_kw * mean_ghi * 365 * perf) / CONSUMPTION_SIZING_FACTOR_REC / 12) * tariff
    )
    min_roof_sqft_required = round(required_roof_area_sqft(min_kw, area_kw, roof_util))

    # Determine budget capacity (upfront gross cost basis)
    raw_max_budget_gross_kw = budget_inr / cost_kw
    max_budget_gross_kw = min(max_kw, _floor_to_half_kw(raw_max_budget_gross_kw))
    budget_covers_min_gross = budget_inr >= min_sys_gross

    # Largest system affordable on net post-subsidy cost basis (0.5 kW steps)
    max_budget_net_kw = 0.0
    kw_probe = min_kw
    while kw_probe <= max_kw:
        if net_cost(kw_probe, cost_kw) <= budget_inr:
            max_budget_net_kw = kw_probe
        kw_probe += 0.5

    # Check target roof & budget status before choosing final system size
    target_gross = target_kw * cost_kw if target_kw > 0 else 0.0
    target_net = net_cost(target_kw, cost_kw) if target_kw > 0 else 0.0
    target_roof_req_sqft = (
        required_roof_area_sqft(target_kw, area_kw, roof_util)
        if target_kw > 0
        else float(min_roof_sqft_required)
    )

    # Roof status
    if not roof_physically_fits_min:
        roof_status = "Insufficient"
        roof_feasible = False
    elif target_kw > 0 and max_roof_kw < target_kw:
        roof_status = "Constrained"
        roof_feasible = True
    else:
        roof_status = "Suitable"
        roof_feasible = True

    # Consumption status
    consumption_status = "Sufficient" if consumption_feasible else "Low"

    # Budget status (explicitly distinguishes upfront gross vs post-subsidy net)
    if not budget_covers_min_gross and budget_inr < min_sys_net:
        budget_status = "Insufficient"
        budget_feasible = False
    elif not budget_covers_min_gross:
        # Budget is between net cost (~₹38.5k) and gross cost (₹55k) for 1 kW:
        # cannot pay full upfront gross cost without subsidy/bridge financing.
        budget_status = "Insufficient"
        budget_feasible = False
    elif target_kw > 0 and budget_inr >= target_gross:
        budget_status = "Sufficient"
        budget_feasible = True
    elif target_kw > 0 and budget_inr >= target_net:
        budget_status = "Tight (Subsidy / Financing Needed)"
        budget_feasible = True
    elif target_kw > 0:
        # Budget can fund a smaller system (>= 1 kW gross), not the full target
        budget_status = "Constrained"
        budget_feasible = True
    else:
        # Consumption is below 1 kW, budget covers minimum system upfront
        budget_status = "Sufficient"
        budget_feasible = True

    # Final system size selection (never exceeds roof, never fabricates when infeasible)
    positive_factors: List[str] = []
    limiting_factors: List[str] = []
    actionable_suggestions: List[str] = []

    if climate_feasible and suitability_rank >= HIGHLY_REC_SUITABILITY_RANK:
        positive_factors.append(
            f"Strong solar resource ({suitability_label}, Mean GHI: {mean_ghi:.2f} kWh/m²/day)."
        )
    elif climate_feasible and suitability_rank >= RECOMMENDED_SUITABILITY_RANK:
        positive_factors.append(
            f"Good solar resource ({suitability_label}, Mean GHI: {mean_ghi:.2f} kWh/m²/day)."
        )
    elif climate_feasible:
        limiting_factors.append(
            f"Moderate solar resource ({suitability_label}, Mean GHI: {mean_ghi:.2f} kWh/m²/day) "
            "with higher seasonal/monsoon variability."
        )
    else:
        limiting_factors.append(
            f"Poor solar resource suitability ({suitability_label}, Mean GHI: {mean_ghi:.2f} kWh/m²/day)."
        )

    # Critical infeasibility checks
    if not roof_physically_fits_min:
        limiting_factors.append(
            f"Roof area ({roof_sqft:,.0f} sq ft, ~{usable_roof_m2:.1f} m² usable after "
            f"{int(roof_util * 100)}% usability factor) is too small to fit even a minimum "
            f"{min_kw:.1f} kW system (requires at least ~{min_roof_sqft_required} sq ft)."
        )
        actionable_suggestions.append(
            f"Confirm whether at least ~{min_roof_sqft_required} sq ft of unshaded flat roof "
            "(or elevated structure / community solar) is available."
        )
    elif roof_status == "Constrained":
        limiting_factors.append(
            f"Roof area ({roof_sqft:,.0f} sq ft, ~{usable_roof_m2:.1f} m² usable) fits up to "
            f"{max_roof_kw:.1f} kW — smaller than the {target_kw:.1f} kW ideal for your "
            f"₹{monthly_bill_inr:,.0f}/month bill (needs ~{target_roof_req_sqft:.0f} sq ft)."
        )
        actionable_suggestions.append(
            f"A {max_roof_kw:.1f} kW roof-limited system can still offset part of your bill, "
            "or consider higher-efficiency panels to increase capacity per sq ft."
        )
    else:
        positive_factors.append(
            f"Usable roof area (~{usable_roof_m2:.1f} m² from {roof_sqft:,.0f} sq ft) can "
            f"accommodate up to {max_roof_kw:.1f} kW."
        )

    if not consumption_feasible:
        limiting_factors.append(
            f"Estimated electricity usage ({monthly_kwh:,.0f} kWh/month from ₹{monthly_bill_inr:,.0f}/month bill) "
            f"is too low to justify a minimum {min_kw:.1f} kW system "
            f"(typically viable above ~₹{min_viable_monthly_bill:,.0f}/month)."
        )
        actionable_suggestions.append(
            "Avoid installing an oversized system for low consumption; reconsider solar if "
            "your household load grows (e.g., EV charging or additional AC units)."
        )
    else:
        positive_factors.append(
            f"Household consumption (~{monthly_kwh:,.0f} kWh/month) is sufficient to utilise "
            f"a residential solar system (target: {target_kw:.1f} kW)."
        )

    if budget_status == "Insufficient":
        if target_kw > 0:
            limiting_factors.append(
                f"Budget (₹{budget_inr:,.0f}) is below the ₹{min_sys_gross:,} minimum upfront "
                f"cost for a {min_kw:.1f} kW system (estimated post-subsidy net cost: ₹{min_sys_net:,}). "
                f"A {target_kw:.1f} kW system matching your bill costs ~₹{round(target_gross):,} gross "
                f"(~₹{round(target_net):,} net after estimated subsidy)."
            )
        else:
            limiting_factors.append(
                f"Budget (₹{budget_inr:,.0f}) is below the ₹{min_sys_gross:,} minimum upfront "
                f"cost required for a {min_kw:.1f} kW system."
            )
        actionable_suggestions.append(
            f"Increase available budget to at least ₹{min_sys_gross:,} for a {min_kw:.1f} kW entry system"
            + (
                f" (or ~₹{round(target_net):,} net / ₹{round(target_gross):,} gross for {target_kw:.1f} kW), "
                "explore collateral-free solar loans, or verify PM Surya Ghar subsidy eligibility."
                if target_kw > 0
                else ", or evaluate solar financing options."
            )
        )
    elif budget_status == "Tight (Subsidy / Financing Needed)":
        limiting_factors.append(
            f"Budget (₹{budget_inr:,.0f}) covers the estimated post-subsidy net cost "
            f"(₹{round(target_net):,}) for a {target_kw:.1f} kW system, but is below the "
            f"₹{round(target_gross):,} gross upfront cost before subsidy reimbursement."
        )
        actionable_suggestions.append(
            "Plan short-term financing or bridge funds for the gross upfront cost, and confirm "
            "PM Surya Ghar subsidy eligibility before signing with an installer."
        )
    elif budget_status == "Constrained":
        affordable_kw = min(max_roof_kw, max_budget_gross_kw)
        limiting_factors.append(
            f"Budget (₹{budget_inr:,.0f}) cannot fund the full {target_kw:.1f} kW system "
            f"(~₹{round(target_gross):,} gross / ~₹{round(target_net):,} net). "
            f"Upfront budget caps the system at {affordable_kw:.1f} kW."
        )
        actionable_suggestions.append(
            f"Consider starting with a smaller {affordable_kw:.1f} kW system that fits your upfront budget, "
            "or using solar financing to install the full consumption-matched size."
        )
    else:
        positive_factors.append(
            f"Budget (₹{budget_inr:,.0f}) covers the gross upfront installation cost."
        )

    # Decide final feasible system size & compute financials ONLY if feasible
    if not roof_feasible or not budget_feasible or not consumption_feasible:
        system_size_kw = 0.0
    else:
        # Never exceed roof limit or target consumption size.
        # When budget covers target net cost (Tight), keep target size capped by roof.
        # When budget is Constrained (< target net), cap to upfront-affordable size.
        if budget_status == "Constrained":
            system_size_kw = min(target_kw, max_roof_kw, max_budget_gross_kw)
        else:
            system_size_kw = min(target_kw, max_roof_kw)

    overall_feasible = system_size_kw >= min_kw

    if overall_feasible:
        gross_cost_inr = round(system_size_kw * cost_kw)
        estimated_subsidy_inr = round(calc_subsidy(system_size_kw, cost_kw))
        net_cost_inr = gross_cost_inr - estimated_subsidy_inr
        req_roof_sqft = round(required_roof_area_sqft(system_size_kw, area_kw, roof_util), 1)

        gen_kwh_float = annual_generation(system_size_kw, mean_ghi, perf)
        gen_kwh = round(gen_kwh_float)

        # Effective self-consumption offset (cap bill savings at annual demand)
        effective_gen_for_savings = min(gen_kwh_float, annual_kwh)
        coverage_pct = round(min(100.0, (gen_kwh_float / annual_kwh) * 100.0), 1) if annual_kwh > 0 else 0.0

        year1_savings = effective_gen_for_savings * tariff
        monthly_savings = round(year1_savings / 12.0)
        annual_savings = round(year1_savings)

        series = lifetime_savings_series(effective_gen_for_savings, tariff)
        lifetime_savings = round(sum(series))
        net_benefit_inr = round(lifetime_savings - net_cost_inr)

        pb_raw = simple_payback(net_cost_inr, year1_savings)
        payback_years: Optional[float] = None if math.isinf(pb_raw) else round(pb_raw, 1)
        roi_percent: Optional[float] = (
            round((net_benefit_inr / net_cost_inr) * 100.0, 1) if net_cost_inr > 0 else None
        )

        # Economic viability checks
        payback_ok_high = payback_years is not None and payback_years <= HIGHLY_REC_PAYBACK_YEARS
        payback_ok_rec = payback_years is not None and payback_years <= RECOMMENDED_PAYBACK_YEARS
        payback_ok_viable = payback_years is not None and payback_years <= MAX_VIABLE_PAYBACK_YEARS
        savings_meaningful = annual_savings >= MIN_ANNUAL_SAVINGS_INR
        coverage_ratio = effective_gen_for_savings / annual_kwh if annual_kwh > 0 else 0.0

        if payback_years is not None and payback_ok_high:
            positive_factors.append(
                f"Short estimated payback of {payback_years:.1f} years with ₹{net_benefit_inr:,} "
                "estimated 25-year net benefit."
            )
        elif payback_years is not None and not payback_ok_viable:
            limiting_factors.append(
                f"Estimated payback period ({payback_years:.1f} years) exceeds the "
                f"{MAX_VIABLE_PAYBACK_YEARS:.0f}-year economic viability threshold."
            )

        if coverage_ratio < MIN_MEANINGFUL_SAVINGS_RATIO:
            limiting_factors.append(
                f"Feasible {system_size_kw:.1f} kW system covers only ~{coverage_pct:.0f}% "
                "of your estimated annual electricity demand."
            )
        elif coverage_ratio >= MIN_HIGH_REC_COVERAGE_RATIO:
            positive_factors.append(
                f"Covers an estimated ~{coverage_pct:.0f}% of annual electricity consumption."
            )

        if not savings_meaningful:
            limiting_factors.append(
                f"Estimated Year-1 savings (₹{annual_savings:,}) are below the "
                f"₹{MIN_ANNUAL_SAVINGS_INR:,}/year threshold for meaningful returns."
            )

        # ── D. Multi-Gate Recommendation Engine ──────────────────────────────
        if (
            not climate_feasible
            or net_benefit_inr <= 0
            or not payback_ok_viable
            or not savings_meaningful
        ):
            recommendation = "Not Recommended"
        elif (
            suitability_rank >= HIGHLY_REC_SUITABILITY_RANK
            and roof_status == "Suitable"
            and budget_status == "Sufficient"
            and payback_ok_high
            and coverage_ratio >= MIN_HIGH_REC_COVERAGE_RATIO
            and net_benefit_inr > 0
        ):
            recommendation = "Highly Recommended"
        elif payback_ok_rec or payback_ok_viable:
            recommendation = "Recommended with Conditions"
        else:
            recommendation = "Not Recommended"

        if recommendation == "Highly Recommended":
            actionable_suggestions.append(
                "Request 2–3 quotes from MNRE-empanelled installers and verify net-metering "
                "approval and PM Surya Ghar subsidy eligibility before committing."
            )
        elif recommendation == "Recommended with Conditions" and not actionable_suggestions:
            actionable_suggestions.append(
                "Review the limiting factors above, verify local DISCOM tariffs, and compare "
                "subsidy-adjusted quotes before proceeding."
            )
    else:
        # Infeasible installation: do NOT show fabricated system sizing profits!
        gross_cost_inr = 0
        estimated_subsidy_inr = 0
        net_cost_inr = 0
        req_roof_sqft = round(target_roof_req_sqft, 1)
        gen_kwh = 0
        coverage_pct = 0.0
        monthly_savings = 0
        annual_savings = 0
        lifetime_savings = 0
        net_benefit_inr = 0
        payback_years = None
        roi_percent = None

        if not consumption_feasible and roof_feasible and budget_feasible:
            recommendation = "Not Recommended"
        else:
            recommendation = "Not Currently Feasible"

    return {
        # Climate
        "climate_status": climate_status,
        "climate_feasible": climate_feasible,
        # Sizing & technical
        "estimated_monthly_kwh": round(monthly_kwh, 1),
        "estimated_annual_kwh": round(annual_kwh, 1),
        "target_system_kw": target_kw,
        "raw_min_kw": round(raw_min_kw, 2),
        "max_roof_capacity_kw": max_roof_kw,
        "system_size_kw": system_size_kw,
        "usable_roof_area_m2": round(usable_roof_m2, 1),
        "required_roof_area_sqft": req_roof_sqft,
        "annual_generation_kwh": gen_kwh,
        "consumption_coverage_pct": coverage_pct,
        # Financial
        "gross_cost_inr": gross_cost_inr,
        "estimated_subsidy_inr": estimated_subsidy_inr,
        "net_cost_inr": net_cost_inr,
        "min_system_gross_cost_inr": min_sys_gross,
        "min_system_net_cost_inr": min_sys_net,
        "monthly_savings": monthly_savings,
        "annual_savings": annual_savings,
        "payback_years": payback_years,
        "roi_percent": roi_percent,
        "lifetime_savings": lifetime_savings,
        "net_benefit_inr": net_benefit_inr,
        # Feasibility breakdown
        "roof_status": roof_status,
        "roof_feasible": roof_feasible,
        "budget_status": budget_status,
        "budget_feasible": budget_feasible,
        "consumption_status": consumption_status,
        "consumption_feasible": consumption_feasible,
        "overall_feasible": overall_feasible,
        # Verdict & explanations
        "investment_recommendation": recommendation,
        "positive_factors": positive_factors,
        "limiting_factors": limiting_factors,
        "actionable_suggestions": actionable_suggestions,
    }
