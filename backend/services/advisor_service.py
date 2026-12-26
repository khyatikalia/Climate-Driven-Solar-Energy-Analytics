"""
backend/services/advisor_service.py
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

PURPOSE
───────
Core computation service for POST /advisor.

Orchestrates the separated residential solar assessment workflow:
  A. Climate & Solar Resource Suitability (frozen NB11 / SDSF data)
  B. Technical Feasibility (consumption sizing & usable roof area)
  C. Financial Feasibility (gross cost, estimated subsidy, net cost, budget,
     savings, payback, ROI, 25-year net benefit)
  D. Multi-gate Recommendation & Structured Explanations

All engineering formulas and thresholds live in utils/calculations.py and
utils/constants.py. No hardcoded favorable fallbacks exist here.
"""

from __future__ import annotations

import logging

from data.data_loader import loader
from schemas.advisor_request import AdvisorRequest
from schemas.advisor_response import AdvisorResponse, AssessmentAssumptions
from utils.calculations import assess_solar_investment
from utils.constants import (
    AREA_PER_KW,
    COST_PER_KW,
    LIFETIME,
    PERF_RATIO,
    ROOF_ASSUMPTION_NOTE,
    ROOF_UTIL,
    SUBSIDY_ASSUMPTION_NOTE,
    TARIFF,
    TARIFF_ASSUMPTION_NOTE,
)
from utils.exceptions import CityNotFoundError

logger = logging.getLogger(__name__)


def _build_explanation(city: str, result: dict[str, object]) -> str:
    """Build a crisp, accurate narrative grounded in the actual feasibility output."""
    rec = str(result["investment_recommendation"])
    climate_status = str(result["climate_status"])
    roof_status = str(result["roof_status"])
    budget_status = str(result["budget_status"])
    kw = float(result["system_size_kw"])
    gen = int(result["annual_generation_kwh"])
    annual_savings = int(result["annual_savings"])
    lifetime = int(result["lifetime_savings"])
    payback = result["payback_years"]
    limiting = list(result["limiting_factors"])  # type: ignore[arg-type]

    if rec == "Highly Recommended":
        pb_text = f"{payback:.1f} years" if isinstance(payback, (int, float)) else "N/A"
        return (
            f"Solar is Highly Recommended for your home in {city}. "
            f"Climate suitability is {climate_status}, your rooftop is {roof_status}, and your "
            f"budget covers the gross upfront cost for a {kw:.1f} kW system. "
            f"It is projected to generate ~{gen:,} kWh/year, saving ~₹{annual_savings:,} in Year 1 "
            f"and ~₹{lifetime:,} over {LIFETIME} years with an estimated payback of {pb_text}."
        )

    if rec == "Recommended with Conditions":
        pb_text = f"{payback:.1f} years" if isinstance(payback, (int, float)) else "N/A"
        primary_note = f" Key constraint: {limiting[0]}" if limiting else ""
        return (
            f"Solar is Recommended with Conditions for your home in {city}. "
            f"A {kw:.1f} kW system is technically feasible (projected ~{gen:,} kWh/year, "
            f"~₹{annual_savings:,} Year-1 savings, ~{pb_text} payback), but one or more "
            f"constraints affect your setup (climate: {climate_status}, roof: {roof_status}, "
            f"budget: {budget_status}).{primary_note}"
        )

    # Not Currently Feasible or Not Recommended
    reasons_text = " ".join(limiting) if limiting else "Minimum feasibility conditions were not met."
    return (
        f"Solar is {rec} for your home in {city} with your current inputs "
        f"(climate: {climate_status}, roof: {roof_status}, budget: {budget_status}). "
        f"{reasons_text}"
    )


class AdvisorService:
    """Personalised residential solar feasibility & investment advisor."""

    def calculate(self, request: AdvisorRequest) -> AdvisorResponse:
        # ── Step 1: Resolve city ──────────────────────────────────────────────
        try:
            canonical = loader.resolve_city(request.city)
        except KeyError:
            raise CityNotFoundError(
                f"City not supported: {repr(request.city)}. "
                f"Supported cities: {loader.city_list()}"
            )

        # ── Step 2: Fetch SDSF climate row (frozen NB11 XGBoost outputs) ──────
        row = loader.get_sdsf_row(canonical)

        logger.debug(
            "[advisor_service] Assessing '%s' (bill=%.0f, roof=%.0f sqft, budget=%.0f).",
            canonical,
            request.monthly_bill,
            request.roof_area_sqft,
            request.budget,
        )

        # ── Step 3: Run separated climate/technical/financial assessment ──────
        result = assess_solar_investment(
            monthly_bill_inr=request.monthly_bill,
            roof_sqft=request.roof_area_sqft,
            budget_inr=request.budget,
            mean_ghi=row.mean_ghi,
            p10_ghi=row.p10_ghi,
            suitability_label=row.suitability,
            suitability_rank=row.suitability_rank,
        )

        # ── Step 4: Build explanation grounded in actual checks ───────────────
        explanation = _build_explanation(canonical, result)

        # ── Step 5: Documented assumptions ────────────────────────────────────
        assumptions = AssessmentAssumptions(
            tariff_inr_per_kwh=TARIFF,
            cost_per_kw_inr=COST_PER_KW,
            roof_utilization_fraction=ROOF_UTIL,
            area_per_kw_m2=AREA_PER_KW,
            performance_ratio=PERF_RATIO,
            system_lifetime_years=LIFETIME,
            tariff_note=TARIFF_ASSUMPTION_NOTE,
            subsidy_note=SUBSIDY_ASSUMPTION_NOTE,
            roof_note=ROOF_ASSUMPTION_NOTE,
        )

        # ── Step 6: Return structured AdvisorResponse ─────────────────────────
        return AdvisorResponse(
            city=row.city,
            city_slug=row.city_slug,
            # A. Climate context
            suitability=row.suitability,
            climate_status=result["climate_status"],          # type: ignore[arg-type]
            climate_feasible=bool(result["climate_feasible"]),
            mean_ghi=row.mean_ghi,
            reliability_score=row.reliability_score,
            prediction_confidence=row.prediction_confidence,
            # B. Consumption & technical feasibility
            estimated_monthly_kwh=float(result["estimated_monthly_kwh"]),
            estimated_annual_kwh=float(result["estimated_annual_kwh"]),
            target_system_kw=float(result["target_system_kw"]),
            max_roof_capacity_kw=float(result["max_roof_capacity_kw"]),
            system_size_kw=float(result["system_size_kw"]),
            usable_roof_area_m2=float(result["usable_roof_area_m2"]),
            required_roof_area_sqft=float(result["required_roof_area_sqft"]),
            annual_generation_kwh=int(result["annual_generation_kwh"]),
            consumption_coverage_pct=float(result["consumption_coverage_pct"]),
            roof_feasible=bool(result["roof_feasible"]),
            roof_status=result["roof_status"],                # type: ignore[arg-type]
            consumption_feasible=bool(result["consumption_feasible"]),
            consumption_status=result["consumption_status"],  # type: ignore[arg-type]
            # C. Financial feasibility
            available_budget_inr=round(request.budget),
            gross_cost_inr=int(result["gross_cost_inr"]),
            estimated_subsidy_inr=int(result["estimated_subsidy_inr"]),
            net_cost_inr=int(result["net_cost_inr"]),
            min_system_gross_cost_inr=int(result["min_system_gross_cost_inr"]),
            min_system_net_cost_inr=int(result["min_system_net_cost_inr"]),
            budget_feasible=bool(result["budget_feasible"]),
            budget_status=result["budget_status"],            # type: ignore[arg-type]
            monthly_savings=int(result["monthly_savings"]),
            annual_savings=int(result["annual_savings"]),
            payback_years=result["payback_years"],            # type: ignore[arg-type]
            roi_percent=result["roi_percent"],                # type: ignore[arg-type]
            lifetime_savings=int(result["lifetime_savings"]),
            net_benefit_inr=int(result["net_benefit_inr"]),
            # D. Verdict & structured explanations
            overall_feasible=bool(result["overall_feasible"]),
            investment_recommendation=result["investment_recommendation"],  # type: ignore[arg-type]
            recommendation_explanation=explanation,
            positive_factors=list(result["positive_factors"]),              # type: ignore[arg-type]
            limiting_factors=list(result["limiting_factors"]),              # type: ignore[arg-type]
            actionable_suggestions=list(result["actionable_suggestions"]),  # type: ignore[arg-type]
            assumptions=assumptions,
        )


advisor_service = AdvisorService()
