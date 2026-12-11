import type { Criteria } from "./outputs";

export type RunAgreement = {
  meanAbsoluteDifference: number;
  scoreCount: number;
  rubricCount: number;
  totalRubrics: number;
};

export function summarizeAgreement(criteriaSets: Criteria[]): RunAgreement | null {
  let totalDifference = 0;
  let scoreCount = 0;
  let rubricCount = 0;
  for (const criteria of criteriaSets) {
    if (criteria.agreement === undefined) continue;
    const difference = criteria.agreement.mean_absolute_difference;
    const nouns = Object.keys(criteria.scores);
    const secondScores = criteria.scores_2;
    if (
      !Number.isFinite(difference) || difference < 0 || difference > 4 ||
      !secondScores || nouns.length === 0 ||
      Object.keys(secondScores).length !== nouns.length ||
      nouns.some((noun) => !Object.hasOwn(secondScores, noun))
    ) {
      throw new Error("Invalid two-pass rubric agreement data.");
    }
    totalDifference += difference * nouns.length;
    scoreCount += nouns.length;
    rubricCount += 1;
  }
  return rubricCount === 0 ? null : {
    meanAbsoluteDifference: totalDifference / scoreCount,
    scoreCount,
    rubricCount,
    totalRubrics: criteriaSets.length,
  };
}
