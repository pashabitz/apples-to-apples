import Link from "next/link";
import { notFound } from "next/navigation";
import { AnalysisReport } from "@/components/analysis";
import { CriteriaCard } from "@/components/criteria-card";
import { formatRun, getAdjectiveData, getAdjectives, getRunAgreement, getRunAnalysis } from "@/lib/outputs";

export const dynamic = "force-dynamic";

export default async function RunPage({ params, searchParams }: PageProps<"/[run]">) {
  const { run } = await params;
  const { adjective } = await searchParams;
  const adjectives = await getAdjectives(run);
  if (!adjectives) notFound();
  if (adjective !== undefined && (typeof adjective !== "string" || !adjectives.includes(adjective))) notFound();
  const [analysis, selected] = await Promise.all([
    getRunAnalysis(run),
    adjective ? getAdjectiveData(run, adjective) : null,
  ]);
  if (adjective && !selected) notFound();
  const agreement = analysis ? await getRunAgreement(run, adjectives) : null;

  return (
    <main className="shell">
      <nav className="breadcrumbs" aria-label="Breadcrumb"><Link href="/">All runs</Link><span>/</span><span>{run}</span></nav>
      <header className="page-header compact">
        <p className="eyebrow">Run overview</p>
        <h1>{formatRun(run)}<span className="accent">.</span></h1>
        <p className="lead">An overview of the scores and rubrics generated in this run.</p>
      </header>
      {analysis ? (
        <AnalysisReport analysis={analysis} unit="adjective-noun pairs" id="run-analysis-heading" title="Run score analysis" pooled agreement={agreement} />
      ) : (
        <p className="empty run-empty">No run-level analysis is available for this run. Select an adjective to view its analysis.</p>
      )}
      <section className="adjectives" aria-labelledby="adjectives-heading">
        <div className="section-heading">
          <div><p className="eyebrow">Explore the details</p><h2 id="adjectives-heading">Adjectives</h2></div>
          <span className="count">{adjectives.length} {adjectives.length === 1 ? "adjective" : "adjectives"}</span>
        </div>
        {adjectives.length ? (
          <>
            <nav className="adjective-list" aria-label="Select an adjective">
              {adjectives.map((item) => (
                <Link
                  className="adjective-link"
                  key={item}
                  href={`/${encodeURIComponent(run)}?adjective=${encodeURIComponent(item)}`}
                  aria-current={item === adjective ? "true" : undefined}
                  scroll={false}
                >
                  {item}
                </Link>
              ))}
            </nav>
            {!selected && <p className="selection-hint">Select an adjective to view its analysis.</p>}
          </>
        ) : <p className="empty">No adjectives found in this run.</p>}
      </section>
      {selected && (
        <>
          <AnalysisReport analysis={selected.analysis} unit="nouns" id="adjective-analysis-heading" title={`${adjective} score analysis`} />
          <section className="rubrics" aria-labelledby="rubrics-heading">
            <div className="section-heading">
              <div><p className="eyebrow">Side by side</p><h2 id="rubrics-heading">Criteria comparison</h2></div>
            </div>
            <div className="criteria-grid">
              <CriteriaCard criteria={selected.first} number={1} />
              <CriteriaCard criteria={selected.second} number={2} />
            </div>
          </section>
        </>
      )}
    </main>
  );
}
