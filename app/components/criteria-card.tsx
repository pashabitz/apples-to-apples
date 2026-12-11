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
        <table>
          <thead><tr><th scope="col">Noun</th><th scope="col">Score</th></tr></thead>
          <tbody>
            {Object.entries(criteria.scores).map(([noun, score]) => (
              <tr key={noun}><td>{noun}</td><td><span className={`score-badge tone-${number}`}>{score}</span></td></tr>
            ))}
          </tbody>
        </table>
      </section>
    </article>
  );
}
