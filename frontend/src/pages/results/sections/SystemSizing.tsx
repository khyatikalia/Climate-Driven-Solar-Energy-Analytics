/**
 * src/pages/results/sections/SystemSizing.tsx
 */

import type { AdvisorResponse } from "@app-types/api/advisor.types";
import { Section } from "@components/layout/Section";
import { Eyebrow, DisplayLG } from "@components/ui/Text";
import { MetricCard } from "@components/data-display/MetricCard";
import { formatKwh } from "@lib/format/number";

export interface SystemSizingProps {
  result: Pick<
    AdvisorResponse,
    | "system_size_kw"
    | "annual_generation_kwh"
    | "consumption_coverage_pct"
    | "required_roof_area_sqft"
  >;
}

export function SystemSizing({ result }: SystemSizingProps) {
  return (
    <Section divider spacing="default">
      <div className="flex flex-col gap-8">
        <div className="flex flex-col gap-2">
          <Eyebrow>System Design</Eyebrow>
          <DisplayLG>Feasible system sizing</DisplayLG>
        </div>
        <div className="grid grid-cols-2 gap-px border border-ink bg-ink md:grid-cols-4">
          <div className="bg-cream">
            <MetricCard
              label="System Size"
              value={`${result.system_size_kw}`}
              unit="kW"
              emphasis
            />
          </div>
          <div className="bg-cream">
            <MetricCard
              label="Annual Generation"
              value={formatKwh(result.annual_generation_kwh)}
            />
          </div>
          <div className="bg-cream">
            <MetricCard
              label="Bill Offset"
              value={`${result.consumption_coverage_pct.toFixed(0)}%`}
            />
          </div>
          <div className="bg-cream">
            <MetricCard
              label="Roof Needed"
              value={`${Math.round(result.required_roof_area_sqft)}`}
              unit="sq ft"
            />
          </div>
        </div>
      </div>
    </Section>
  );
}
