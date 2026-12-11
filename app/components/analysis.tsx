import type { Analysis } from "@/lib/outputs";
import type { RunAgreement } from "@/lib/agreement";

const format = (number: number) => number.toFixed(2);

function pooledDistribution(analysis: Analysis): Analysis["criteria_1"] {
  const counts = [1, 2, 3, 4, 5].map((score) => ({
    score,
    count: analysis.criteria_1.counts_by_score[String(score)].count
      + analysis.criteria_2.counts_by_score[String(score)].count,
  }));
  const total = counts.reduce((sum, { count }) => sum + count, 0);
  const mean = counts.reduce((sum, { score, count }) => sum + score * count, 0) / total;
  return {
    mean,
    population_standard_deviation: Math.sqrt(
      counts.reduce((sum, { score, count }) => sum + count * (score - mean) ** 2, 0) / total,
    ),
    total_variation_from_uniform: counts.reduce(
      (sum, { count }) => sum + Math.abs(count / total - 0.2), 0,
    ) / 2,
    counts_by_score: Object.fromEntries(
      counts.map(({ score, count }) => [String(score), { count, percent: count * 100 / total }]),
    ),
  };
}

export function AnalysisReport({ analysis, unit, id, title, pooled = false, agreement }: {
  analysis: Analysis;
  unit: string;
  id: string;
  title: string;
  pooled?: boolean;
  agreement?: RunAgreement | null;
}) {
  const distributions = pooled
    ? [pooledDistribution(analysis)]
    : [analysis.criteria_1, analysis.criteria_2];
  const maxCount = Math.max(
    1,
    ...distributions.flatMap((criteria) =>
      Object.values(criteria.counts_by_score).map(({ count }) => count),
    ),
  );

  return (
    <section className="analysis" aria-labelledby={id}>
      <div className="section-heading">
        <div>
          <p className="eyebrow">The numbers</p>
          <h2 id={id}>{title}</h2>
        </div>
        <span className="count">{analysis.noun_count} {unit}</span>
      </div>
      <div className="difference">
        <div>
          <span className="metric-label">Mean absolute difference</span>
          <p>Average difference between first-pass criteria scores for each pair. 0 is identical; 4 is the maximum.</p>
        </div>
        <strong>{format(analysis.mean_absolute_difference)}</strong>
      </div>
      {agreement && (
        <div className="difference">
          <div>
            <span className="metric-label">Average pass agreement (mean absolute difference)</span>
            <p>
              Average difference between the two passes for the same rubric and noun.
              0 is identical; 4 is the maximum. Based on {agreement.scoreCount} scores
              across {agreement.rubricCount} of {agreement.totalRubrics} rubrics.
            </p>
          </div>
          <strong>{format(agreement.meanAbsoluteDifference)}</strong>
        </div>
      )}
      <div className={`distribution-grid${pooled ? " pooled" : ""}`}>
        {distributions.map((criteria, index) => (
          <article className="distribution" key={index}>
            <div className="card-title">
              {!pooled && <span className={`number-tag tone-${index + 1}`}>0{index + 1}</span>}
              <h3>{pooled ? "Combined criteria" : `Criteria ${index + 1}`}</h3>
            </div>
            {pooled && <p className="analysis-note">First-pass scores from both criteria are combined across all adjective-noun pairs.</p>}
            <dl className="metrics">
              <div><dt>Mean</dt><dd>{format(criteria.mean)}</dd></div>
              <div><dt>Population standard deviation</dt><dd>{format(criteria.population_standard_deviation)}</dd></div>
              <div><dt>Total variation from uniform</dt><dd>{format(criteria.total_variation_from_uniform)}</dd></div>
            </dl>
            <div className="chart-heading"><span>Score distribution</span><span>Count / %</span></div>
            <div className="chart">
              {Object.entries(criteria.counts_by_score).map(([score, { count, percent }]) => (
                <div className="chart-row" key={score}>
                  <span className="chart-score">{score}</span>
                  <div className="bar-track" aria-hidden="true">
                    <div className={`bar tone-${index + 1}`} style={{ width: `${(count / maxCount) * 100}%` }} />
                  </div>
                  <span className="chart-value">{count} <span>/ {percent.toFixed(1)}%</span></span>
                </div>
              ))}
            </div>
          </article>
        ))}
      </div>
      <p className="analysis-note">
        Mean indicates average fit; standard deviation measures spread. Total
        variation is 0 for an even distribution and increases as the distribution
        becomes less even. Scores range from 1 (weakest) to 5 (strongest).
      </p>
    </section>
  );
}
