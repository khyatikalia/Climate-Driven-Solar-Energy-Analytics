"""
backend/tests/test_advisor.py
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Tests for POST /advisor covering:
  - Standard profile regression match against pre-computed NB12 CSV outputs
  - Separated climate, technical, and financial feasibility fields
  - All 7 required feasibility scenarios (Test Cases 1–7)
  - Edge cases and HTTP 422 validation boundaries
  - All 15 supported cities
"""

from __future__ import annotations

import pytest

STANDARD_PROFILE = {
    "city": "Bengaluru",
    "monthly_bill": 3000.0,
    "roof_area_sqft": 500.0,
    "budget": 400_000.0,
}

EXPECTED_BENGALURU = {
    "city": "Bengaluru",
    "city_slug": "bengaluru",
    "system_size_kw": 2.5,
    "annual_generation_kwh": 3752,
    "annual_savings": 26266,
    "payback_years": 3.7,
    "lifetime_savings": 1_020_356,
    "investment_recommendation": "Highly Recommended",
    "suitability": "Highly Suitable",
    "prediction_confidence": "High",
}

VALID_RECOMMENDATIONS: frozenset[str] = frozenset(
    {
        "Highly Recommended",
        "Recommended with Conditions",
        "Not Currently Feasible",
        "Not Recommended",
    }
)
VALID_SUITABILITY: frozenset[str] = frozenset(
    {"Highly Suitable", "Suitable", "Moderately Suitable"}
)
VALID_CONFIDENCE: frozenset[str] = frozenset({"High", "Medium", "Low"})

ALL_CITIES: list[str] = [
    "Ahmedabad", "Bengaluru", "Bhopal", "Bhubaneswar", "Chandigarh",
    "Chennai", "Delhi", "Guwahati", "Hyderabad", "Jaipur",
    "Kochi", "Kolkata", "Mangalore", "Mumbai", "Pune",
]

REQUIRED_FIELDS: set[str] = {
    "city", "city_slug",
    "suitability", "climate_status", "climate_feasible", "mean_ghi",
    "reliability_score", "prediction_confidence",
    "estimated_monthly_kwh", "estimated_annual_kwh",
    "target_system_kw", "max_roof_capacity_kw", "system_size_kw",
    "usable_roof_area_m2", "required_roof_area_sqft",
    "annual_generation_kwh", "consumption_coverage_pct",
    "roof_feasible", "roof_status", "consumption_feasible", "consumption_status",
    "available_budget_inr", "gross_cost_inr", "estimated_subsidy_inr", "net_cost_inr",
    "min_system_gross_cost_inr", "min_system_net_cost_inr",
    "budget_feasible", "budget_status",
    "monthly_savings", "annual_savings", "payback_years", "roi_percent",
    "lifetime_savings", "net_benefit_inr",
    "overall_feasible", "investment_recommendation", "recommendation_explanation",
    "positive_factors", "limiting_factors", "actionable_suggestions", "assumptions",
}


def _post(client, payload: dict) -> tuple[int, dict]:
    r = client.post("/advisor", json=payload)
    return r.status_code, r.json()


class TestAdvisorStandardProfile:
    @pytest.fixture(autouse=True)
    def response(self, client):
        self._status, self._data = _post(client, STANDARD_PROFILE)

    def test_returns_200(self):
        assert self._status == 200

    def test_all_required_fields_present(self):
        missing = REQUIRED_FIELDS - set(self._data.keys())
        assert not missing, f"Missing fields: {missing}"

    def test_matches_baseline_bengaluru_outputs(self):
        assert self._data["city"] == EXPECTED_BENGALURU["city"]
        assert self._data["city_slug"] == EXPECTED_BENGALURU["city_slug"]
        assert abs(self._data["system_size_kw"] - EXPECTED_BENGALURU["system_size_kw"]) <= 0.1
        assert abs(self._data["annual_generation_kwh"] - EXPECTED_BENGALURU["annual_generation_kwh"]) <= 1
        assert abs(self._data["annual_savings"] - EXPECTED_BENGALURU["annual_savings"]) <= 1
        assert abs(self._data["payback_years"] - EXPECTED_BENGALURU["payback_years"]) <= 0.1
        assert abs(self._data["lifetime_savings"] - EXPECTED_BENGALURU["lifetime_savings"]) <= 1
        assert self._data["investment_recommendation"] == EXPECTED_BENGALURU["investment_recommendation"]
        assert self._data["overall_feasible"] is True
        assert self._data["gross_cost_inr"] == 137_500
        assert self._data["estimated_subsidy_inr"] == 41_250
        assert self._data["net_cost_inr"] == 96_250


class TestAdvisorFeasibilityScenarios:
    """Test Cases 1–7 from specification."""

    def test_case_1_bengaluru_3k_300sqft_50k_budget(self, client):
        status, data = _post(client, {
            "city": "Bengaluru",
            "monthly_bill": 3000.0,
            "roof_area_sqft": 300.0,
            "budget": 50_000.0,
        })
        assert status == 200
        assert data["climate_status"] == "Highly Suitable"
        assert data["roof_status"] == "Suitable"
        assert data["budget_feasible"] is False
        assert data["budget_status"] == "Insufficient"
        assert data["overall_feasible"] is False
        assert data["system_size_kw"] == 0.0
        assert data["investment_recommendation"] == "Not Currently Feasible"
        assert any("Budget" in f for f in data["limiting_factors"])

    def test_case_2_good_climate_good_roof_constrained_budget(self, client):
        status, data = _post(client, {
            "city": "Bengaluru",
            "monthly_bill": 3000.0,
            "roof_area_sqft": 500.0,
            "budget": 60_000.0,
        })
        assert status == 200
        assert data["climate_status"] == "Highly Suitable"
        assert data["roof_status"] == "Suitable"
        assert data["budget_status"] == "Constrained"
        assert data["system_size_kw"] == 1.0  # downsized to budget limit, not 3.0 kW
        assert data["investment_recommendation"] == "Recommended with Conditions"

    def test_case_3_good_climate_good_budget_insufficient_roof(self, client):
        status, data = _post(client, {
            "city": "Bengaluru",
            "monthly_bill": 3000.0,
            "roof_area_sqft": 50.0,
            "budget": 400_000.0,
        })
        assert status == 200
        assert data["roof_feasible"] is False
        assert data["roof_status"] == "Insufficient"
        assert data["overall_feasible"] is False
        assert data["system_size_kw"] == 0.0
        assert data["investment_recommendation"] == "Not Currently Feasible"
        assert any("Roof area" in f for f in data["limiting_factors"])

    def test_case_4_all_conditions_satisfied_highly_recommended(self, client):
        status, data = _post(client, STANDARD_PROFILE)
        assert status == 200
        assert data["climate_feasible"] is True
        assert data["roof_status"] == "Suitable"
        assert data["budget_status"] == "Sufficient"
        assert data["overall_feasible"] is True
        assert data["investment_recommendation"] == "Highly Recommended"

    def test_case_5_poor_climate_suitability(self):
        from utils.calculations import assess_solar_investment
        res = assess_solar_investment(
            monthly_bill_inr=3000.0,
            roof_sqft=500.0,
            budget_inr=400_000.0,
            mean_ghi=2.8,
            p10_ghi=1.9,
            suitability_label="Less Suitable",
            suitability_rank=0,
        )
        assert res["climate_feasible"] is False
        assert res["climate_status"] == "Poor"
        assert res["investment_recommendation"] == "Not Recommended"
        assert any("Poor solar resource" in f for f in res["limiting_factors"])

    def test_case_6_low_bill_large_roof_high_budget_not_oversized(self, client):
        status, data = _post(client, {
            "city": "Bengaluru",
            "monthly_bill": 500.0,
            "roof_area_sqft": 1000.0,
            "budget": 500_000.0,
        })
        assert status == 200
        assert data["consumption_feasible"] is False
        assert data["consumption_status"] == "Low"
        assert data["system_size_kw"] == 0.0
        assert data["overall_feasible"] is False
        assert data["investment_recommendation"] == "Not Recommended"

    def test_case_7_multiple_constraints_reported(self, client):
        status, data = _post(client, {
            "city": "Bengaluru",
            "monthly_bill": 500.0,
            "roof_area_sqft": 50.0,
            "budget": 50_000.0,
        })
        assert status == 200
        assert data["roof_feasible"] is False
        assert data["budget_feasible"] is False
        assert data["consumption_feasible"] is False
        assert data["overall_feasible"] is False
        assert data["investment_recommendation"] == "Not Currently Feasible"
        assert len(data["limiting_factors"]) >= 3


class TestAdvisorBoundaryInputs:
    def test_roof_constrained_resizes_system(self, client):
        """200 sq ft roof fits ~2.0 kW max, smaller than 3.0 kW ideal."""
        status, data = _post(client, {
            "city": "Bengaluru",
            "monthly_bill": 3000.0,
            "roof_area_sqft": 200.0,
            "budget": 400_000.0,
        })
        assert status == 200
        assert data["roof_status"] == "Constrained"
        assert data["system_size_kw"] == 2.0
        assert data["investment_recommendation"] == "Recommended with Conditions"

    def test_maximum_inputs_cap_at_10kw(self, client):
        status, data = _post(client, {
            "city": "Chennai",
            "monthly_bill": 100_000.0,
            "roof_area_sqft": 5_000.0,
            "budget": 50_00_000.0,
        })
        assert status == 200
        assert data["system_size_kw"] <= 10.0

    def test_direct_zero_inputs_handled_safely(self):
        from utils.calculations import assess_solar_investment
        res = assess_solar_investment(
            monthly_bill_inr=0.0,
            roof_sqft=0.0,
            budget_inr=0.0,
            mean_ghi=5.0,
            p10_ghi=3.5,
            suitability_label="Highly Suitable",
            suitability_rank=3,
        )
        assert res["overall_feasible"] is False
        assert res["system_size_kw"] == 0.0
        assert res["payback_years"] is None
        assert res["investment_recommendation"] == "Not Currently Feasible"


class TestAdvisorInvalidRequests:
    @pytest.mark.parametrize("payload,label", [
        ({"monthly_bill": 3000.0, "roof_area_sqft": 500.0, "budget": 400_000.0}, "missing city"),
        ({"city": "Bengaluru", "roof_area_sqft": 500.0, "budget": 400_000.0}, "missing monthly_bill"),
        ({"city": "Bengaluru", "monthly_bill": 3000.0, "budget": 400_000.0}, "missing roof_area_sqft"),
        ({"city": "Bengaluru", "monthly_bill": 3000.0, "roof_area_sqft": 500.0}, "missing budget"),
        ({**STANDARD_PROFILE, "city": "Varanasi"}, "unsupported city"),
        ({**STANDARD_PROFILE, "city": "bengaluru"}, "lowercase city"),
        ({**STANDARD_PROFILE, "monthly_bill": 499.99}, "bill below minimum"),
        ({**STANDARD_PROFILE, "roof_area_sqft": 49.99}, "roof below minimum"),
        ({**STANDARD_PROFILE, "budget": 49_999.99}, "budget below minimum"),
    ])
    def test_invalid_input_returns_422(self, client, payload, label):
        status, _ = _post(client, payload)
        assert status == 422, f"{label}: expected 422, got {status}"


class TestAdvisorAllCities:
    @pytest.mark.parametrize("city", ALL_CITIES)
    def test_all_cities_return_valid_response(self, client, city):
        status, data = _post(client, {**STANDARD_PROFILE, "city": city})
        assert status == 200
        assert data["city"] == city
        assert data["investment_recommendation"] in VALID_RECOMMENDATIONS
        assert data["suitability"] in VALID_SUITABILITY
        assert data["prediction_confidence"] in VALID_CONFIDENCE
        assert not (REQUIRED_FIELDS - set(data.keys()))
