/**
 * src/pages/results/ResultsPage.tsx
 */

import { useLocation, useParams, Link } from "react-router-dom";
import type { AdvisorResponse } from "@app-types/api/advisor.types";
import { PageShell } from "@components/layout/PageShell";
import { Section } from "@components/layout/Section";
import { EmptyState } from "@components/feedback/EmptyState";
import { buttonClasses } from "@components/ui/Button";
import { Eyebrow, DisplayLG, Body } from "@components/ui/Text";
import { Recommendation } from "@pages/results/sections/Recommendation";
import { SystemSizing } from "@pages/results/sections/SystemSizing";
import { Financials } from "@pages/results/sections/Financials";
import { EconomicsVsSuitabilityPanel } from "@pages/results/sections/EconomicsVsSuitabilityPanel";
import { ScoreBreakdown } from "@pages/results/sections/ScoreBreakdown";
import { AIExplanationPanel } from "@pages/results/sections/AIExplanationPanel";

interface ResultsLocationState {
  result?: AdvisorResponse;
}

export function ResultsPage() {
  const { citySlug } = useParams<{ citySlug: string }>();
  const location = useLocation();
  const state = location.state as ResultsLocationState | null;
  const result = state?.result;

  void citySlug;

  if (!result) {
    return (
      <PageShell>
        <div className="flex items-center justify-center min-h-[60vh]">
          <EmptyState
            title="Assessment session expired"
            description="Your results are only available immediately after completing the assessment. Start a new one to get your personalised solar recommendation."
            action={
              <Link to="/assessment" className={buttonClasses("primary", "md")}>
                Start assessment →
              </Link>
            }
          />
        </div>
      </PageShell>
    );
  }

  const isNotRecommended = result.investment_recommendation === "Not Recommended";

  return (
    <PageShell>
      <Recommendation result={result} />
      {isNotRecommended ? (
        <Section divider spacing="default">
          <div className="flex flex-col gap-6 max-w-2xl">
            <div className="flex flex-col gap-2">
              <Eyebrow>Next Steps</Eyebrow>
              <DisplayLG>Solar is not feasible with your current inputs.</DisplayLG>
              <Body className="text-ink-500">
                System sizing, 25-year financial projections, and weighted scores are hidden
                because your home does not meet the minimum requirements for a viable solar
                installation yet. Adjust your budget, roof area, or monthly bill to re-check
                feasibility.
              </Body>
            </div>
            <div className="flex flex-wrap gap-3">
              <Link to="/assessment" className={buttonClasses("primary", "md")}>
                Adjust your inputs →
              </Link>
              <Link
                to={`/readiness/${result.city_slug}`}
                className={buttonClasses("outline", "md")}
              >
                View {result.city} climate data
              </Link>
            </div>
          </div>
        </Section>
      ) : (
        <>
          <SystemSizing result={result} />
          <Financials result={result} />
          <ScoreBreakdown result={result} />
          <EconomicsVsSuitabilityPanel result={result} />
          <AIExplanationPanel result={result} />
        </>
      )}
    </PageShell>
  );
}
