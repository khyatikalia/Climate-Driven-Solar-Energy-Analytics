/**
 * src/pages/results/sections/Recommendation.tsx
 */

import type { AdvisorResponse } from "@app-types/api/advisor.types";
import { Section } from "@components/layout/Section";
import { Eyebrow, Body } from "@components/ui/Text";
import { RecommendationBadge } from "@components/data-display/RecommendationBadge";

export interface RecommendationProps {
  result: Pick<
    AdvisorResponse,
    "investment_recommendation" | "recommendation_explanation" | "city" | "limiting_factors"
  >;
}

export function Recommendation({ result }: RecommendationProps) {
  const isNotHigh = result.investment_recommendation !== "Highly Recommended";

  return (
    <Section spacing="compact">
      <div className="flex flex-col gap-5">
        <Eyebrow>{result.city} — Solar Assessment</Eyebrow>
        <RecommendationBadge recommendation={result.investment_recommendation} />
        <Body className="max-w-2xl text-ink-500">{result.recommendation_explanation}</Body>
        {isNotHigh && result.limiting_factors.length > 0 && (
          <div className="max-w-2xl border border-[#991B1B] bg-[#FEE2E2] px-4 py-3">
            <p className="font-mono text-caption uppercase tracking-eyebrow text-[#991B1B] mb-1">
              Key Constraint{result.limiting_factors.length > 1 ? "s" : ""}
            </p>
            <p className="font-body text-body-sm text-[#7F1D1D]">
              {result.limiting_factors[0]}
            </p>
          </div>
        )}
      </div>
    </Section>
  );
}
