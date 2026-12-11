import type { Analysis } from "@/lib/outputs";

const format = (number: number) => number.toFixed(2);

export function AnalysisReport({ analysis, unit, id, title }: {
  analysis: Analysis;
  unit: string;
  id: string;
  title: string;
}) {
  const maxCount = Math.max(
    1,
    ...[analysis.criteria_1, analysis.criteria_2].flatMap((criteria) =>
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
          <p>Average difference between the two scores. 0 is identical; 4 is the maximum.</p>
        </div>
        <strong>{format(analysis.mean_absolute_difference)}</strong>
      </div>
      <div className="distribution-grid">
        {[analysis.criteria_1, analysis.criteria_2].map((criteria, index) => (
          <article className="distribution" key={index}>
            <div className="card-title">
              <span className={`number-tag tone-${index + 1}`}>0{index + 1}</span>
              <h3>Criteria {index + 1}</h3>
            </div>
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
