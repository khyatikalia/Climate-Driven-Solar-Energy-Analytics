/**
 * src/types/api/advisor.types.ts
 * ─────────────────────────────────────────────────────────────────────────
 * Request/response contract for POST /advisor.
 * Mirrors backend/schemas/advisor_request.py & advisor_response.py 1:1.
 * ─────────────────────────────────────────────────────────────────────────
 */

import type {
  BudgetStatus,
  ClimateStatus,
  ConsumptionStatus,
  InvestmentRecommendation,
  PredictionConfidence,
  RoofStatus,
  Suitability,
  SupportedCity,
} from "@app-types/shared.types";

export interface AdvisorRequest {
  /** Must be one of the 15 supported Indian cities. */
  city: SupportedCity;

  /** Average monthly electricity bill in ₹. Bounds: 500 – 100,000. */
  monthly_bill: number;

  /** Total flat roof area available, in sq ft. Bounds: 50 – 5,000. */
  roof_area_sqft: number;

  /** Maximum capital available in ₹. Bounds: 50,000 – 50,00,000. */
  budget: number;
}

export interface AssessmentAssumptions {
  tariff_inr_per_kwh: number;
  cost_per_kw_inr: number;
  roof_utilization_fraction: number;
  area_per_kw_m2: number;
  performance_ratio: number;
  system_lifetime_years: number;
  tariff_note: string;
  subsidy_note: string;
  roof_note: string;
}

export interface AdvisorResponse {
  // City identity
  city: string;
  city_slug: string;

  // A. Climate & Solar Resource Context (SDSF / NB11)
  suitability: Suitability;
  climate_status: ClimateStatus;
  climate_feasible: boolean;
  mean_ghi: number;
  reliability_score: number;
  prediction_confidence: PredictionConfidence;

  // B. Consumption & Technical Feasibility
  estimated_monthly_kwh: number;
  estimated_annual_kwh: number;
  target_system_kw: number;
  max_roof_capacity_kw: number;
  system_size_kw: number;
  usable_roof_area_m2: number;
  required_roof_area_sqft: number;
  annual_generation_kwh: number;
  consumption_coverage_pct: number;
  roof_feasible: boolean;
  roof_status: RoofStatus;
  consumption_feasible: boolean;
  consumption_status: ConsumptionStatus;

  // C. Financial Feasibility & Cost Breakdown
  available_budget_inr: number;
  gross_cost_inr: number;
  estimated_subsidy_inr: number;
  net_cost_inr: number;
  min_system_gross_cost_inr: number;
  min_system_net_cost_inr: number;
  budget_feasible: boolean;
  budget_status: BudgetStatus;

  monthly_savings: number;
  annual_savings: number;
  payback_years: number | null;
  roi_percent: number | null;
  lifetime_savings: number;
  net_benefit_inr: number;

  // D. Overall Verdict & Structured Explanations
  overall_feasible: boolean;
  investment_recommendation: InvestmentRecommendation;
  recommendation_explanation: string;
  positive_factors: string[];
  limiting_factors: string[];
  actionable_suggestions: string[];
  assumptions: AssessmentAssumptions;
}
