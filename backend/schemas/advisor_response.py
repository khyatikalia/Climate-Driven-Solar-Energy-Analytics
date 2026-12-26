"""
backend/schemas/advisor_response.py
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

PURPOSE
───────
Response contract for POST /advisor.

Separates:
  A. Climate & Solar Resource Suitability (frozen NB11 / SDSF outputs)
  B. Technical Feasibility (consumption sizing & usable rooftop capacity)
  C. Financial Feasibility (gross cost, estimated subsidy, net cost, budget,
     savings, payback period, ROI, 25-year net benefit)
  D. Multi-gate Recommendation & Structured Explanations

No business logic. No calculations. No service or data-layer imports.
"""

from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from schemas.readiness_response import PredictionConfidence, Suitability

# ─────────────────────────────────────────────────────────────────────────────
# Categorical literals
# ─────────────────────────────────────────────────────────────────────────────

InvestmentRecommendation = Literal[
    "Highly Recommended",
    "Recommended with Conditions",
    "Not Currently Feasible",
    "Not Recommended",
]

ClimateStatus = Literal[
    "Highly Suitable",
    "Suitable",
    "Moderately Suitable",
    "Poor",
]

RoofStatus = Literal["Suitable", "Constrained", "Insufficient"]

BudgetStatus = Literal[
    "Sufficient",
    "Tight (Subsidy / Financing Needed)",
    "Constrained",
    "Insufficient",
]

ConsumptionStatus = Literal["Sufficient", "Low"]


class AssessmentAssumptions(BaseModel):
    """Documented engineering, tariff, and subsidy assumptions."""

    tariff_inr_per_kwh: float = Field(..., description="Fixed flat residential tariff assumption (₹/kWh).")
    cost_per_kw_inr: int = Field(..., description="Reference gross installed system cost (₹/kW).")
    roof_utilization_fraction: float = Field(..., description="Usable roof fraction after setbacks/shading.")
    area_per_kw_m2: float = Field(..., description="Usable rooftop area required per kW (m²/kW).")
    performance_ratio: float = Field(..., description="System performance ratio (MNRE standard).")
    system_lifetime_years: int = Field(..., description="Financial projection horizon (years).")
    tariff_note: str
    subsidy_note: str
    roof_note: str

    model_config = ConfigDict(extra="forbid")


# ─────────────────────────────────────────────────────────────────────────────
# Response schema
# ─────────────────────────────────────────────────────────────────────────────

class AdvisorResponse(BaseModel):
    """
    Personalised solar investment and feasibility assessment for one homeowner.
    Returned by POST /advisor.
    """

    # ── City identity ─────────────────────────────────────────────────────────
    city: str = Field(..., description="City name, echoed from the request.", examples=["Bengaluru"])
    city_slug: str = Field(..., description="URL-safe slug for the city.", examples=["bengaluru"])

    # ── A. Climate & Solar Resource Context (SDSF / NB11) ─────────────────────
    suitability: Suitability = Field(
        ...,
        description="Solar resource suitability classification from SDSF (NB11), emoji stripped.",
        examples=["Highly Suitable"],
    )
    climate_status: ClimateStatus = Field(
        ...,
        description="Separate climate suitability status answering whether the city is good for solar.",
        examples=["Highly Suitable"],
    )
    climate_feasible: bool = Field(..., description="Whether city-level climate supports viable solar generation.")
    mean_ghi: float = Field(..., ge=0, description="Mean daily predicted GHI (kWh/m²/day).")
    reliability_score: float = Field(..., ge=0, le=100, description="Composite SDSF reliability score (0–100).")
    prediction_confidence: PredictionConfidence = Field(
        ...,
        description="Model prediction confidence tier for this city (NB11).",
        examples=["High"],
    )

    # ── B. Consumption & Technical Feasibility ────────────────────────────────
    estimated_monthly_kwh: float = Field(..., ge=0, description="Estimated monthly electricity usage (kWh).")
    estimated_annual_kwh: float = Field(..., ge=0, description="Estimated annual electricity usage (kWh).")
    target_system_kw: float = Field(
        ...,
        ge=0,
        description="Ideal consumption-driven system size (kW) before roof/budget constraints; 0 if usage is too low.",
    )
    max_roof_capacity_kw: float = Field(
        ...,
        ge=0,
        description="Maximum solar capacity (kW) that physically fits on the usable roof (floored to 0.5 kW).",
    )
    system_size_kw: float = Field(
        ...,
        ge=0,
        description="Feasible recommended system size (kW), snapped to 0.5 kW. 0.0 when installation is infeasible.",
        examples=[3.0],
    )
    usable_roof_area_m2: float = Field(..., ge=0, description="Usable roof area after applying usability factor (m²).")
    required_roof_area_sqft: float = Field(
        ...,
        ge=0,
        description="Total flat roof area (sq ft) required for the recommended (or minimum target) system.",
    )
    annual_generation_kwh: int = Field(
        ...,
        ge=0,
        description="Estimated Year-1 generation (kWh) for the feasible system (0 when infeasible).",
        examples=[4503],
    )
    consumption_coverage_pct: float = Field(
        ...,
        ge=0,
        le=100,
        description="Estimated percentage of annual household consumption offset by the feasible system.",
    )
    roof_feasible: bool = Field(..., description="Whether usable roof space fits at least the minimum 1.0 kW system.")
    roof_status: RoofStatus = Field(..., description="Rooftop feasibility tier.")
    consumption_feasible: bool = Field(..., description="Whether household demand justifies at least 1.0 kW.")
    consumption_status: ConsumptionStatus = Field(..., description="Electricity consumption tier.")

    # ── C. Financial Feasibility & Cost Breakdown ─────────────────────────────
    available_budget_inr: int = Field(..., ge=0, description="User-entered installation budget (₹).")
    gross_cost_inr: int = Field(..., ge=0, description="Estimated gross installation cost before subsidy (₹).")
    estimated_subsidy_inr: int = Field(
        ...,
        ge=0,
        description="Estimated PM Surya Ghar subsidy (₹) — NOT guaranteed; subject to eligibility.",
    )
    net_cost_inr: int = Field(..., ge=0, description="Estimated net cost after estimated subsidy (₹).")
    min_system_gross_cost_inr: int = Field(..., ge=0, description="Gross upfront cost of a minimum 1.0 kW system (₹).")
    min_system_net_cost_inr: int = Field(..., ge=0, description="Post-subsidy net cost of a minimum 1.0 kW system (₹).")
    budget_feasible: bool = Field(..., description="Whether available budget can fund a minimum feasible installation.")
    budget_status: BudgetStatus = Field(..., description="Budget affordability tier.")

    monthly_savings: int = Field(..., ge=0, description="Estimated Year-1 monthly electricity savings (₹).")
    annual_savings: int = Field(..., ge=0, description="Estimated Year-1 annual electricity savings (₹).")
    payback_years: Optional[float] = Field(
        default=None,
        ge=0,
        description="Estimated simple payback period (years) on net cost; null when infeasible.",
        examples=[3.7],
    )
    roi_percent: Optional[float] = Field(
        default=None,
        description="Estimated 25-year net return on net installed cost (%); null when infeasible.",
    )
    lifetime_savings: int = Field(..., ge=0, description="Estimated cumulative 25-year savings (₹).")
    net_benefit_inr: int = Field(..., description="Estimated 25-year net financial benefit (₹).")

    # ── D. Overall Verdict & Structured Explanations ──────────────────────────
    overall_feasible: bool = Field(
        ...,
        description="True only when roof space, budget, and consumption allow at least a 1.0 kW system.",
    )
    investment_recommendation: InvestmentRecommendation = Field(
        ...,
        description="Multi-gate recommendation combining climate, technical, and financial feasibility.",
        examples=["Highly Recommended"],
    )
    recommendation_explanation: str = Field(
        ...,
        description="Plain-language summary of the overall assessment and key constraints.",
    )
    positive_factors: List[str] = Field(default_factory=list, description="Factors supporting solar installation.")
    limiting_factors: List[str] = Field(default_factory=list, description="Constraints or risks identified.")
    actionable_suggestions: List[str] = Field(default_factory=list, description="Practical next steps for the homeowner.")
    assumptions: AssessmentAssumptions = Field(..., description="Key documented assumptions used in this assessment.")

    model_config = ConfigDict(extra="forbid")
