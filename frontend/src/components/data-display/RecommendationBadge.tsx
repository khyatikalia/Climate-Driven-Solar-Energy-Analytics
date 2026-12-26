/**
 * src/components/data-display/RecommendationBadge.tsx
 */

import type { InvestmentRecommendation } from "@app-types/shared.types";
import { cn } from "@lib/utils/cn";

export interface RecommendationBadgeProps {
  recommendation: InvestmentRecommendation;
}

const CONFIG: Record<InvestmentRecommendation, { className: string }> = {
  "Highly Recommended": { className: "bg-orange text-cream border-orange" },
  "Recommended with Conditions": { className: "bg-[#92400E] text-cream border-[#92400E]" },
  "Not Currently Feasible": { className: "bg-[#991B1B] text-cream border-[#991B1B]" },
  "Not Recommended": { className: "bg-[#B91C1C] text-cream border-[#B91C1C]" },
};

export function RecommendationBadge({ recommendation }: RecommendationBadgeProps) {
  const config = CONFIG[recommendation];
  return (
    <span
      className={cn(
        "inline-flex items-center border px-4 py-1.5 font-mono text-caption uppercase tracking-eyebrow",
        config.className,
      )}
    >
      {recommendation}
    </span>
  );
}
