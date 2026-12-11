import type { Analysis } from "./outputs";

export type RunTrend = {
  run: string;
  analysis: Analysis | null;
};

export const trendSeries = [
  { key: "difference", label: "Mean absolute difference", color: "#2861c9" },
  { key: "deviation", label: "Avg. population standard deviation", color: "#a0546c" },
  { key: "variation", label: "Avg. total variation from uniform", color: "#397b5e" },
] as const;

export function trendValues(analysis: Analysis | null) {
  if (
    !analysis ||
    !Number.isFinite(analysis.mean_absolute_difference) ||
    !Number.isFinite(analysis.criteria_1?.population_standard_deviation) ||
    !Number.isFinite(analysis.criteria_2?.population_standard_deviation) ||
    !Number.isFinite(analysis.criteria_1?.total_variation_from_uniform) ||
    !Number.isFinite(analysis.criteria_2?.total_variation_from_uniform)
  ) return null;

  return {
    difference: analysis.mean_absolute_difference,
    deviation: (analysis.criteria_1.population_standard_deviation + analysis.criteria_2.population_standard_deviation) / 2,
    variation: (analysis.criteria_1.total_variation_from_uniform + analysis.criteria_2.total_variation_from_uniform) / 2,
  };
}
