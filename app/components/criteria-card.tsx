import { text, type Criteria } from "@/lib/outputs";

export function CriteriaCard({ criteria, number }: { criteria: Criteria; number: number }) {
  return (
    <article className="criteria-card">
      <div className="criteria-header">
        <span className={`number-tag tone-${number}`}>0{number}</span>
        <div><p className="eyebrow">Rubric</p><h3>Criteria {number}</h3></div>
      </div>
      <section className="card-section">
        <h4>Scoring criteria</h4>
        <div className="criteria-list">
          {Object.entries(criteria.criteria).map(([score, description]) => (
            <div className="criterion" key={score}>
              <span className={`score-badge tone-${number}`}>{score}</span>
              <p className="preserve">{text(description)}</p>
            </div>
          ))}
        </div>
      </section>
      <section className="card-section">
        <h4>Prompt used</h4>
        <div className="prompt preserve" tabIndex={0}>{text(criteria.prompt)}</div>
      </section>
      <section className="card-section">
        <div className="table-heading"><h4>Noun scores</h4><span>{Object.keys(criteria.scores).length} nouns</span></div>
        {criteria.agreement && (
          <p className="analysis-note">
            Pass agreement (mean absolute difference): <strong>{criteria.agreement.mean_absolute_difference.toFixed(2)}</strong>.
            {" "}0 means identical scores; 4 is the maximum difference.
          </p>
        )}
        <table>
          <thead><tr><th scope="col">Noun</th><th scope="col">{criteria.scores_2 ? "Pass 1" : "Score"}</th>{criteria.scores_2 && <th scope="col">Pass 2</th>}</tr></thead>
          <tbody>
            {Object.entries(criteria.scores).map(([noun, score]) => (
              <tr key={noun}><td>{noun}</td><td><span className={`score-badge tone-${number}`}>{score}</span></td>{criteria.scores_2 && <td><span className={`score-badge tone-${number}`}>{criteria.scores_2[noun]}</span></td>}</tr>
            ))}
          </tbody>
        </table>
      </section>
    </article>
  );
}
