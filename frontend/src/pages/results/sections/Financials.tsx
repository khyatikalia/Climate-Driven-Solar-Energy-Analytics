/**
 * src/pages/results/sections/Financials.tsx
 */

import type { AdvisorResponse } from "@app-types/api/advisor.types";
import { Section } from "@components/layout/Section";
import { Eyebrow, DisplayLG, Caption } from "@components/ui/Text";
import { MetricCard } from "@components/data-display/MetricCard";
import { ProgressBar } from "@components/data-display/ProgressBar";
import { formatINR, formatINRCompact } from "@lib/format/currency";
import { formatYears } from "@lib/format/number";

export interface FinancialsProps {
  result: Pick<
    AdvisorResponse,
    | "gross_cost_inr"
    | "estimated_subsidy_inr"
    | "net_cost_inr"
    | "monthly_savings"
    | "annual_savings"
    | "payback_years"
    | "roi_percent"
    | "lifetime_savings"
    | "net_benefit_inr"
  >;
}

export function Financials({ result }: FinancialsProps) {
  const costMetrics = [
    { label: "Gross Cost", value: formatINR(result.gross_cost_inr) },
    { label: "Est. Subsidy*", value: `−${formatINR(result.estimated_subsidy_inr)}` },
    { label: "Est. Net Cost*", value: formatINR(result.net_cost_inr), emphasis: true },
    { label: "ROI (25yr)", value: result.roi_percent !== null ? `${result.roi_percent.toFixed(0)}%` : "N/A" },
  ];

  const savingsMetrics = [
    { label: "Monthly Savings", value: formatINR(result.monthly_savings) },
    { label: "Annual Savings", value: formatINRCompact(result.annual_savings), emphasis: true },
    { label: "Payback Period", value: result.payback_years !== null ? formatYears(result.payback_years) : "N/A" },
    { label: "Lifetime Savings (25yr)", value: formatINRCompact(result.lifetime_savings), emphasis: true },
    { label: "Net Benefit (25yr)", value: formatINR(result.net_benefit_inr) },
  ];

  return (
    <Section divider spacing="default">
      <div className="flex flex-col gap-8">
        <div className="flex flex-col gap-2">
          <Eyebrow>Financial Projection</Eyebrow>
          <DisplayLG>25-year investment outlook</DisplayLG>
        </div>

        <div className="grid grid-cols-2 gap-px border border-ink bg-ink md:grid-cols-4">
          {costMetrics.map((m) => (
            <div key={m.label} className="bg-cream">
              <MetricCard label={m.label} value={m.value} emphasis={m.emphasis} />
            </div>
          ))}
        </div>

        <div className="grid grid-cols-2 gap-px border border-ink bg-ink md:grid-cols-5">
          {savingsMetrics.map((m) => (
            <div key={m.label} className="bg-cream">
              <MetricCard label={m.label} value={m.value} emphasis={m.emphasis} />
            </div>
          ))}
        </div>

        {result.payback_years !== null && (
          <div className="flex flex-col gap-2 max-w-xl">
            <span className="font-mono text-caption text-ink-300">
              Payback progress ({result.payback_years.toFixed(1)} of 25 years)
            </span>
            <ProgressBar value={result.payback_years} max={25} />
          </div>
        )}

        <Caption className="text-ink-300">
          *Subsidy is estimated using PM Surya Ghar (2024) reference tiers and is not guaranteed.
          Final net cost depends on scheme eligibility, vendor quotes, and state DISCOM rules.
        </Caption>
      </div>
    </Section>
  );
}
