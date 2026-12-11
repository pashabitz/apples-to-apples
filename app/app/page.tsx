import Link from "next/link";
import { RunTrends } from "@/components/run-trends";
import { formatRun, getRunAnalysis, getRunDescription, getRuns } from "@/lib/outputs";
import { trendSeries, trendValues } from "@/lib/run-trends";

export const dynamic = "force-dynamic";

export default async function Home() {
  const runs = await getRuns();
  const [descriptions, analyses] = await Promise.all([
    Promise.all(runs.map(getRunDescription)),
    Promise.all(runs.map(getRunAnalysis)),
  ]);

  return (
    <main className="shell">
      <header className="page-header home-header">
        <p className="eyebrow">Apples to apples / Output explorer</p>
        <h1>Explore your scoring runs.</h1>
        <p className="lead">Compare rubrics and see what the numbers have to say.</p>
      </header>

      <RunTrends runs={runs.map((run, index) => ({ run, analysis: analyses[index] })).reverse()} />

      <section aria-labelledby="runs-heading">
        <div className="section-heading">
          <div>
            <p className="eyebrow">Archive</p>
            <h2 id="runs-heading">All runs</h2>
          </div>
          <span className="count">{runs.length} {runs.length === 1 ? "run" : "runs"}</span>
        </div>
        {runs.length === 0 ? (
          <p className="empty">No output runs found.</p>
        ) : (
          <div className="run-list">
            {runs.map((run, index) => {
              const values = trendValues(analyses[index]);
              return (
                <Link className="run-row" href={`/${encodeURIComponent(run)}`} key={run}>
                  <span className="run-index">{String(index + 1).padStart(2, "0")}</span>
                  <span>
                    <span className="run-name">{formatRun(run)}</span>
                    {descriptions[index] && <span className="run-description">{descriptions[index]}</span>}
                    {values ? (
                      <span className="run-stats">
                        {trendSeries.map(({ key, label }) => (
                          <span key={key}>{label}: <strong>{values[key].toFixed(2)}</strong></span>
                        ))}
                      </span>
                    ) : <span className="run-stats-unavailable">Run-level statistics unavailable</span>}
                  </span>
                  <span className="run-id">{run}</span>
                  <span className="arrow" aria-hidden="true">↗</span>
                </Link>
              );
            })}
          </div>
        )}
      </section>
    </main>
  );
}
