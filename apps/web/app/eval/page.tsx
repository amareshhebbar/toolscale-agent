"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

const SLOTS = ["var(--series-1)", "var(--series-2)", "var(--series-3)", "var(--series-4)", "var(--series-5)"];

function Chart({ res, metric }: { res: any; metric: string }) {
  const [hover, setHover] = useState<{ x: number; y: number; text: string } | null>(null);
  const W = 640, H = 280, L = 44, R = 24, T = 16, B = 36;
  const xs = res.scales.map((s: string) => res.tool_counts[s]);
  const lx = (v: number) => L + ((Math.log10(v) - Math.log10(xs[0])) / (Math.log10(xs[xs.length - 1]) - Math.log10(xs[0]) || 1)) * (W - L - R);
  const ly = (v: number) => T + (1 - v) * (H - T - B);
  return (
    <div className="chart-wrap">
      <svg viewBox={`0 0 ${W} ${H}`} className="chart" onMouseLeave={() => setHover(null)}>
        {[0, 0.25, 0.5, 0.75, 1].map((g) => (
          <g key={g}>
            <line x1={L} x2={W - R} y1={ly(g)} y2={ly(g)} className="gridline" />
            <text x={L - 6} y={ly(g) + 4} className="axis" textAnchor="end">{g.toFixed(2)}</text>
          </g>
        ))}
        {xs.map((x: number) => (
          <text key={x} x={lx(x)} y={H - 12} className="axis" textAnchor="middle">{x.toLocaleString()}</text>
        ))}
        {res.strategies.map((st: string, i: number) => {
          const pts = res.scales.map((s: string) => [lx(res.tool_counts[s]), ly(res.selection[s][st][metric] ?? 0), res.selection[s][st][metric] ?? 0, s]);
          return (
            <g key={st}>
              <polyline fill="none" stroke={SLOTS[i % SLOTS.length]} strokeWidth={2} points={pts.map((p: any) => `${p[0]},${p[1]}`).join(" ")} />
              {pts.map((p: any) => (
                <g key={p[3]}>
                  <circle cx={p[0]} cy={p[1]} r={4} fill={SLOTS[i % SLOTS.length]} stroke="var(--surface-1)" strokeWidth={2} />
                  <circle cx={p[0]} cy={p[1]} r={12} fill="transparent" onMouseEnter={() => setHover({ x: p[0], y: p[1], text: `${st} · ${res.tool_counts[p[3]].toLocaleString()} tools · ${metric} ${p[2].toFixed(3)}` })} />
                </g>
              ))}
            </g>
          );
        })}
        {hover && (
          <g>
            <line x1={hover.x} x2={hover.x} y1={T} y2={H - B} className="crosshair" />
            <rect x={Math.min(hover.x + 8, W - 250)} y={Math.max(hover.y - 30, 0)} width={240} height={22} rx={4} className="tip" />
            <text x={Math.min(hover.x + 16, W - 242)} y={Math.max(hover.y - 15, 15)} className="tiptext">{hover.text}</text>
          </g>
        )}
      </svg>
      <div className="legend">
        {res.strategies.map((st: string, i: number) => (
          <span key={st}><i style={{ background: SLOTS[i % SLOTS.length] }} /> {st}</span>
        ))}
      </div>
    </div>
  );
}

export default function Eval() {
  const [res, setRes] = useState<any>(null);
  const [err, setErr] = useState("");
  useEffect(() => {
    api("/eval/results").then(setRes).catch((e) => setErr(e.message));
  }, []);
  if (err) return <div className="page error">{err}</div>;
  if (!res) return <div className="page muted">Loading</div>;
  if (!res.available) return <div className="page"><h1>Eval</h1><p>No results yet. Run <code>make eval</code> on the API host.</p></div>;
  return (
    <div className="page">
      <h1>Benchmark</h1>
      <p className="muted">
        Run {res.created_at} · embedder {res.embedder} · reranker {res.reranker}. {res.selection[res.scales[0]][res.strategies[0]].n} to {res.selection[res.scales[res.scales.length - 1]][res.strategies[0]].n} hand labelled queries per scale. The LLM only ever sees the top 8 tools.
      </p>
      <div className="two">
        <div className="card">
          <h3>Recall@8: correct tool reaches the LLM</h3>
          <Chart res={res} metric="recall@8" />
        </div>
        <div className="card">
          <h3>Top 1: correct tool ranked first</h3>
          <Chart res={res} metric="top1" />
        </div>
      </div>
      <h2>Table view</h2>
      <table className="grid">
        <thead>
          <tr><th>Scale</th><th className="num">Tools</th><th>Strategy</th><th className="num">n</th><th className="num">Top 1</th><th className="num">R@3</th><th className="num">R@8</th><th className="num">MRR</th><th className="num">p50 ms</th><th className="num">p95 ms</th></tr>
        </thead>
        <tbody>
          {res.scales.flatMap((s: string) =>
            res.strategies.map((st: string) => {
              const m = res.selection[s][st];
              return (
                <tr key={s + st}>
                  <td>{s}</td><td className="num">{res.tool_counts[s].toLocaleString()}</td><td>{st}</td><td className="num">{m.n}</td><td className="num">{m.top1}</td><td className="num">{m["recall@3"]}</td><td className="num">{m["recall@8"]}</td><td className="num">{m.mrr}</td><td className="num">{m.p50_ms}</td><td className="num">{m.p95_ms}</td>
                </tr>
              );
            })
          )}
        </tbody>
      </table>
      <h2>Safety gate</h2>
      <p>Accuracy {res.safety.accuracy} on {res.safety.n} labelled tools. Money and destructive actions confirmed: {res.safety.money_actions_confirmed}. False confirms: {res.safety.false_confirms}.</p>
      {res.llm_baseline && (
        <>
          <h2>Baseline: all tools in the prompt</h2>
          <table className="grid">
            <thead><tr><th>Scale</th><th className="num">n</th><th className="num">Top 1</th><th className="num">Errors</th><th className="num">Prompt chars</th></tr></thead>
            <tbody>{Object.entries(res.llm_baseline).map(([s, m]: any) => <tr key={s}><td>{s}</td><td className="num">{m.n}</td><td className="num">{m.top1}</td><td className="num">{m.errors}</td><td className="num">{m.prompt_chars.toLocaleString()}</td></tr>)}</tbody>
          </table>
        </>
      )}
      {res.agent_e2e && (
        <>
          <h2>Agent end to end</h2>
          <p>Success {res.agent_e2e.success_rate} over {res.agent_e2e.n} scenarios, average {res.agent_e2e.avg_latency_ms} ms and {res.agent_e2e.avg_llm_calls} LLM calls per request.</p>
          <ul>{res.agent_e2e.rows.map((r: any) => <li key={r.query}><span className={`tag ${r.success ? "ok" : "bad"}`}>{r.success ? "pass" : "fail"}</span> {r.query}</li>)}</ul>
        </>
      )}
    </div>
  );
}
