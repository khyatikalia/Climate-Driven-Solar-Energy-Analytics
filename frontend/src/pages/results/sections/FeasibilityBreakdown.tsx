/**
 * src/pages/results/sections/FeasibilityBreakdown.tsx
 * ─────────────────────────────────────────────────────────────────────────
 * Separates city-level climate suitability from household-level technical
 * feasibility (roof & consumption) and financial feasibility (costs,
 * estimated subsidy, budget), plus structured positive factors, limiting
 * factors, actionable suggestions, and documented assumptions.
 * ─────────────────────────────────────────────────────────────────────────
 */

import type { AdvisorResponse } from "@app-types/api/advisor.types";
import { Section } from "@components/layout/Section";
import { Eyebrow, DisplayLG, DisplaySM, Caption } from "@components/ui/Text";
import { formatINR } from "@lib/format/currency";
import { formatKwh } from "@lib/format/number";
import { cn } from "@lib/utils/cn";

export interface FeasibilityBreakdownProps {
  result: AdvisorResponse;
}

function StatusTag({ label, ok }: { label: string; ok: boolean }) {
  return (
    <span
      className={cn(
        "inline-flex w-fit items-center border px-2.5 py-0.5 font-mono text-caption uppercase tracking-eyebrow",
        ok
          ? "border-[#166534] bg-[#DCFCE7] text-[#166534]"
          : "border-[#991B1B] bg-[#FEE2E2] text-[#991B1B]",
      )}
    >
      {label}
    </span>
  );
}

function DetailRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-baseline justify-between gap-4 border-b border-ink-100 py-1.5 last:border-b-0">
      <span className="font-mono text-caption text-ink-500">{label}</span>
      <span className="font-mono text-body-sm font-medium tabular-nums text-ink text-right">
        {value}
      </span>
    </div>
  );
}

export function FeasibilityBreakdown({ result }: FeasibilityBreakdownProps) {
  const showTargetCosts = !result.overall_feasible;
  const grossDisplay = showTargetCosts ? result.min_system_gross_cost_inr : result.gross_cost_inr;
  const netDisplay = showTargetCosts ? result.min_system_net_cost_inr : result.net_cost_inr;
  const subsidyDisplay = showTargetCosts
    ? Math.max(0, result.min_system_gross_cost_inr - result.min_system_net_cost_inr)
    : result.estimated_subsidy_inr;

  return (
    <Section divider spacing="default">
      <div className="flex flex-col gap-10">
        <div className="flex flex-col gap-2 max-w-2xl">
          <Eyebrow>Feasibility Breakdown</Eyebrow>
          <DisplayLG>Climate vs. your home's feasibility</DisplayLG>
        </div>

        {/* 3 separated gate cards */}
        <div className="grid gap-px border border-ink bg-ink md:grid-cols-3">
          {/* A. Climate Suitability */}
          <div className="flex flex-col gap-4 bg-cream p-6">
            <div className="flex flex-col gap-2">
              <span className="font-mono text-caption uppercase tracking-eyebrow text-ink-300">
                1. Climate Suitability
              </span>
              <StatusTag label={result.climate_status} ok={result.climate_feasible} />
            </div>
            <div className="flex flex-col">
              <DetailRow label="Mean GHI" value={`${result.mean_ghi.toFixed(2)} kWh/m²/d`} />
              <DetailRow label="Reliability Score" value={`${result.reliability_score.toFixed(1)} / 100`} />
              <DetailRow label="Model Confidence" value={result.prediction_confidence} />
            </div>
            <Caption className="text-ink-300">
              Measures city solar resource potential only — not affordability or roof fit.
            </Caption>
          </div>

          {/* B. Technical & Roof Feasibility */}
          <div className="flex flex-col gap-4 bg-cream p-6">
            <div className="flex flex-col gap-2">
              <span className="font-mono text-caption uppercase tracking-eyebrow text-ink-300">
                2. Technical Feasibility
              </span>
              <StatusTag
                label={`Roof: ${result.roof_status}`}
                ok={result.roof_feasible && result.consumption_feasible}
              />
            </div>
            <div className="flex flex-col">
              <DetailRow label="Est. Monthly Usage" value={formatKwh(result.estimated_monthly_kwh)} />
              <DetailRow label="Target System Size" value={result.target_system_kw > 0 ? `${result.target_system_kw} kW` : "< 1.0 kW"} />
              <DetailRow label="Usable Roof Area" value={`${result.usable_roof_area_m2.toFixed(1)} m²`} />
              <DetailRow label="Max Roof Capacity" value={`${result.max_roof_capacity_kw} kW`} />
              <DetailRow label="Required Roof Area" value={`${Math.round(result.required_roof_area_sqft)} sq ft`} />
              <DetailRow label="Demand Level" value={result.consumption_status} />
            </div>
          </div>

          {/* C. Financial & Budget Feasibility */}
          <div className="flex flex-col gap-4 bg-cream p-6">
            <div className="flex flex-col gap-2">
              <span className="font-mono text-caption uppercase tracking-eyebrow text-ink-300">
                3. Financial Feasibility
              </span>
              <StatusTag label={`Budget: ${result.budget_status}`} ok={result.budget_feasible && result.budget_status === "Sufficient"} />
            </div>
            <div className="flex flex-col">
              <DetailRow label="Available Budget" value={formatINR(result.available_budget_inr)} />
              <DetailRow
                label={showTargetCosts ? "Min. 1 kW Gross Cost" : "Est. Gross Cost"}
                value={formatINR(grossDisplay)}
              />
              <DetailRow
                label={showTargetCosts ? "Est. Subsidy (1 kW)*" : "Est. Subsidy*"}
                value={`−${formatINR(subsidyDisplay)}`}
              />
              <DetailRow
                label={showTargetCosts ? "Min. 1 kW Net Cost*" : "Est. Net Cost*"}
                value={formatINR(netDisplay)}
              />
            </div>
            <Caption className="text-ink-300">
              *Subsidy is estimated and NOT guaranteed; subject to scheme eligibility.
            </Caption>
          </div>
        </div>

        {/* Positive / Limiting / Suggestions */}
        <div className="grid gap-px border border-ink bg-ink md:grid-cols-3">
          <div className="flex flex-col gap-3 bg-cream p-6">
            <DisplaySM>Positive factors</DisplaySM>
            {result.positive_factors.length > 0 ? (
              <ul className="flex flex-col gap-2 font-body text-body-sm text-ink-700 list-disc pl-4">
                {result.positive_factors.map((f, i) => (
                  <li key={i}>{f}</li>
                ))}
              </ul>
            ) : (
              <Caption className="text-ink-300">None meeting feasibility thresholds.</Caption>
            )}
          </div>

          <div className="flex flex-col gap-3 bg-cream p-6">
            <DisplaySM>Limiting factors</DisplaySM>
            {result.limiting_factors.length > 0 ? (
              <ul className="flex flex-col gap-2 font-body text-body-sm text-[#991B1B] list-disc pl-4">
                {result.limiting_factors.map((f, i) => (
                  <li key={i}>{f}</li>
                ))}
              </ul>
            ) : (
              <Caption className="text-ink-300">No major constraints identified.</Caption>
            )}
          </div>

          <div className="flex flex-col gap-3 bg-cream p-6">
            <DisplaySM>Actionable suggestions</DisplaySM>
            {result.actionable_suggestions.length > 0 ? (
              <ul className="flex flex-col gap-2 font-body text-body-sm text-ink-700 list-disc pl-4">
                {result.actionable_suggestions.map((s, i) => (
                  <li key={i}>{s}</li>
                ))}
              </ul>
            ) : (
              <Caption className="text-ink-300">No additional actions required.</Caption>
            )}
          </div>
        </div>

        {/* Documented assumptions */}
        <div className="border border-ink-100 bg-cream p-5 flex flex-col gap-1.5">
          <span className="font-mono text-caption uppercase tracking-eyebrow text-ink-300">
            Key Assumptions
          </span>
          <Caption className="text-ink-500">{result.assumptions.tariff_note}</Caption>
          <Caption className="text-ink-500">{result.assumptions.roof_note}</Caption>
          <Caption className="text-ink-500">{result.assumptions.subsidy_note}</Caption>
        </div>
      </div>
    </Section>
  );
}
