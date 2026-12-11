import { trendSeries, trendValues, type RunTrend } from "@/lib/run-trends";

export function RunTrends({ runs }: { runs: RunTrend[] }) {
  const points = runs.flatMap(({ run, analysis }) => {
    const values = trendValues(analysis);
    return values ? [{ run, values }] : [];
  });
  const width = Math.max(600, 60 + (points.length - 1) * 112 + 60);
  const left = 50;
  const right = width - 25;
  const top = 20;
  const bottom = 220;
  const maximum = Math.max(1, Math.ceil(Math.max(0, ...points.flatMap(({ values }) => Object.values(values))) * 2) / 2);
  const x = (index: number) => points.length === 1 ? (left + right) / 2 : left + index * (right - left) / (points.length - 1);
  const y = (value: number) => bottom - value / maximum * (bottom - top);

  return (
    <section className="run-trends" aria-labelledby="trends-heading">
      <div className="section-heading">
        <div><p className="eyebrow">Across runs</p><h2 id="trends-heading">Score trends</h2></div>
        <span className="count">{points.length} of {runs.length} runs with complete analysis</span>
      </div>
      {points.length === 0 ? (
        <p className="empty">No complete run-level analyses available yet.</p>
      ) : (
        <>
          <p className="trends-note">Run-level pooled scores, oldest to newest. Standard deviation and total variation are averaged across the two criteria sets. Runs without complete statistics are excluded.</p>
          <div className="trends-legend">
            {trendSeries.map(({ key, label, color }) => (
              <span key={key}><i style={{ backgroundColor: color }} aria-hidden="true" />{label}</span>
            ))}
          </div>
          <div className="trends-scroll">
            <svg className="trends-chart" viewBox={`0 0 ${width} 260`} style={{ minWidth: width }} aria-hidden="true">
              {Array.from({ length: 5 }, (_, index) => {
                const value = maximum * index / 4;
                return <g key={index}><line x1={left} x2={right} y1={y(value)} y2={y(value)} className="trends-gridline" /><text x={left - 10} y={y(value) + 4} textAnchor="end">{value.toFixed(2)}</text></g>;
              })}
              {trendSeries.map(({ key, label, color }) => {
                const path = points.map(({ values }, index) => {
                  const command = index === 0 ? "M" : "L";
                  return `${command} ${x(index)} ${y(values[key])}`;
                }).join(" ");
                return (
                  <g key={key} fill="none" stroke={color}>
                    <path d={path} strokeWidth="2" />
                    {points.map(({ run, values }, index) => (
                      <circle key={run} cx={x(index)} cy={y(values[key])} r="4" fill={color}>
                        <title>{`${run}: ${label} ${values[key].toFixed(2)}`}</title>
                      </circle>
                    ))}
                  </g>
                );
              })}
              {points.map(({ run }, index) => <text key={run} x={x(index)} y="243" textAnchor="middle">{run}</text>)}
            </svg>
          </div>
        </>
      )}
    </section>
  );
}
