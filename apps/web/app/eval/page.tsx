"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

const COLORS = ["#8f96b8", "#5ee6c3", "#ffb547", "#ff6b8a", "#8c9eff"];
const NAMES: Record<string, string> = { bm25: "Keyword (BM25)", dense: "Vector", hybrid: "Hybrid", hybrid_rerank: "Hybrid + rerank", full: "Full router" };

function Chart({ res, metric }: { res: any; metric: string }) {
  const [hover, setHover] = useState<{ x: number; y: number; text: string } | null>(null);
  const W = 640, H = 290, L = 44, R = 20, T = 14, B = 34;
  const xs = res.scales.map((s: string) => res.tool_counts[s]);
  const lo = Math.log10(xs[0]), hi = Math.log10(xs[xs.length - 1]);
  const lx = (v: number) => L + ((Math.log10(v) - lo) / (hi - lo || 1)) * (W - L - R);
  let mn = 1;
  for (const s of res.scales) for (const st of res.strategies) mn = Math.min(mn, res.selection[s][st][metric] ?? 1);
  const y0 = Math.max(0, Math.floor((mn - 0.05) * 10) / 10);
  const ticks = [0, 1, 2, 3, 4].map((i) => y0 + ((1 - y0) * i) / 4);
  const ly = (v: number) => T + (1 - (v - y0) / (1 - y0 || 1)) * (H - T - B);
  return (
    <div>
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full" onMouseLeave={() => setHover(null)} role="img" aria-label={`${metric} by number of tools`}>
        {ticks.map((g) => (
          <g key={g}>
            <line x1={L} x2={W - R} y1={ly(g)} y2={ly(g)} stroke="#262d4a" />
            <text x={L - 8} y={ly(g) + 4} textAnchor="end" fill="#5d6488" fontSize="11">{g.toFixed(2)}</text>
          </g>
        ))}
        {xs.map((x: number) => (
          <text key={x} x={lx(x)} y={H - 10} textAnchor="middle" fill="#5d6488" fontSize="11">{x.toLocaleString()}</text>
        ))}
        {res.strategies.map((st: string, i: number) => {
          const color = COLORS[i % COLORS.length];
          const pts = res.scales.map((s: string) => ({ x: lx(res.tool_counts[s]), y: ly(res.selection[s][st][metric] ?? 0), v: res.selection[s][st][metric] ?? 0, s }));
          return (
            <g key={st}>
              <polyline fill="none" stroke={color} strokeWidth={st === "full" ? 2.5 : 1.75} points={pts.map((p: any) => `${p.x},${p.y}`).join(" ")} />
              {pts.map((p: any) => (
                <g key={p.s}>
                  <circle cx={p.x} cy={p.y} r={st === "full" ? 4.5 : 3.5} fill={color} stroke="#161b30" strokeWidth={2} />
                  <circle cx={p.x} cy={p.y} r={12} fill="transparent" onMouseEnter={() => setHover({ x: p.x, y: p.y, text: `${NAMES[st] || st}, ${res.tool_counts[p.s].toLocaleString()} tools: ${p.v.toFixed(3)}` })} />
                </g>
              ))}
            </g>
          );
        })}
        {hover && (
          <g pointerEvents="none">
            <line x1={hover.x} x2={hover.x} y1={T} y2={H - B} stroke="#5d6488" strokeDasharray="3 3" />
            <rect x={Math.min(hover.x + 10, W - 262)} y={Math.max(hover.y - 32, 2)} width={252} height={24} rx={6} fill="#1d2340" stroke="#262d4a" />
            <text x={Math.min(hover.x + 20, W - 252)} y={Math.max(hover.y - 16, 18)} fill="#e8eaf6" fontSize="11.5">{hover.text}</text>
          </g>
        )}
      </svg>
      <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1.5 text-[12.5px] text-muted">
        {res.strategies.map((st: string, i: number) => (
          <span key={st} className="flex items-center gap-1.5">
            <i className="inline-block h-2.5 w-2.5 rounded-sm" style={{ background: COLORS[i % COLORS.length] }} />
            {NAMES[st] || st}
          </span>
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
  if (err) return <div className="mx-auto max-w-6xl px-5 py-10 text-rose">{err}</div>;
  if (!res) return <div className="mx-auto max-w-6xl px-5 py-10 text-muted">Loading results</div>;
  if (!res.available)
    return (
      <div className="mx-auto max-w-6xl px-5 py-10">
        <h1 className="font-display text-[40px] font-semibold">Benchmark</h1>
        <p className="mt-2 text-muted">No results yet. Run make eval on the API host.</p>
      </div>
    );
  const last = res.scales[res.scales.length - 1];
  const full = res.selection[last]?.full || res.selection[last][res.strategies[res.strategies.length - 1]];
  const bm = res.selection[last]?.bm25;
  return (
    <div className="mx-auto max-w-6xl px-5 py-10">
      <h1 className="max-w-4xl font-display text-[36px] font-semibold leading-tight tracking-tight md:text-[44px]">
        With {res.tool_counts[last].toLocaleString()} tools, the right one reaches the model {Math.round(full["recall@8"] * 100)}% of the time, in {Math.round(full.p50_ms)} ms.
      </h1>
      <p className="mt-3 max-w-2xl text-[15px] leading-relaxed text-muted">
        The model only ever sees 8 tools per step. This page measures how often the correct one is among them, on {full.n} hand labelled questions, as the registry grows from {res.tool_counts[res.scales[0]]} to {res.tool_counts[last].toLocaleString()} tools.
        {bm ? ` Keyword search alone falls to ${Math.round(bm["recall@8"] * 100)}% at the largest size.` : ""}
      </p>
      <p className="mt-2 text-[12.5px] text-dim">Run {res.created_at}, embedder {res.embedder}, reranker {res.reranker}</p>

      <div className="mt-8 grid gap-5 lg:grid-cols-2">
        <div className="rounded-2xl border border-line bg-panel p-5">
          <h2 className="font-display text-[17px] font-semibold">Correct tool in the top 8</h2>
          <p className="mb-3 text-[13px] text-dim">Recall@8 against tools in the registry, log scale, y axis zoomed</p>
          <Chart res={res} metric="recall@8" />
        </div>
        <div className="rounded-2xl border border-line bg-panel p-5">
          <h2 className="font-display text-[17px] font-semibold">Correct tool ranked first</h2>
          <p className="mb-3 text-[13px] text-dim">Top 1 accuracy against tools in the registry, log scale, y axis zoomed</p>
          <Chart res={res} metric="top1" />
        </div>
      </div>

      <h2 className="mt-12 font-display text-[22px] font-semibold">All numbers</h2>
      <div className="mt-3 overflow-x-auto rounded-2xl border border-line">
        <table className="w-full min-w-[820px] text-[13.5px]">
          <thead className="bg-panel text-[12.5px] text-muted">
            <tr>
              {["Registry", "Tools", "Strategy", "Questions", "Top 1", "Recall@3", "Recall@8", "MRR", "p50 ms", "p95 ms"].map((h, i) => (
                <th key={h} className={`px-4 py-3 font-medium ${i > 2 ? "text-right" : "text-left"}`}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {res.scales.flatMap((s: string) =>
              res.strategies.map((st: string) => {
                const m = res.selection[s][st];
                return (
                  <tr key={s + st} className={`border-t border-line/60 ${st === "full" ? "bg-peri/5" : ""}`}>
                    <td className="px-4 py-2.5 text-muted">{s}</td>
                    <td className="px-4 py-2.5 tabular-nums text-muted">{res.tool_counts[s].toLocaleString()}</td>
                    <td className={`px-4 py-2.5 ${st === "full" ? "font-semibold text-text" : "text-text"}`}>{NAMES[st] || st}</td>
                    {[m.n, m.top1, m["recall@3"], m["recall@8"], m.mrr, m.p50_ms, m.p95_ms].map((v: any, i: number) => (
                      <td key={i} className="px-4 py-2.5 text-right tabular-nums text-muted">{v}</td>
                    ))}
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      <div className="mt-12 grid gap-5 md:grid-cols-2">
        <div className="rounded-2xl border border-line bg-panel p-5">
          <h2 className="font-display text-[17px] font-semibold">Safety gate</h2>
          <p className="mt-2 text-[14px] leading-relaxed text-muted">
            {Math.round(res.safety.money_actions_confirmed * 100)}% of money and destructive actions ask for approval, across {res.safety.n} labelled tools, with {res.safety.false_confirms} false alarms on safe actions.
          </p>
        </div>
        {res.agent_e2e ? (
          <div className="rounded-2xl border border-line bg-panel p-5">
            <h2 className="font-display text-[17px] font-semibold">Agent end to end</h2>
            <p className="mt-2 text-[14px] text-muted">
              {Math.round(res.agent_e2e.success_rate * 100)}% of {res.agent_e2e.n} scenarios passed, {res.agent_e2e.avg_latency_ms} ms and {res.agent_e2e.avg_llm_calls} model calls per request on average.
            </p>
            <ul className="mt-3 space-y-1">
              {res.agent_e2e.rows.map((r: any) => (
                <li key={r.query} className="flex gap-2 text-[13px]">
                  <span className={r.success ? "text-mint" : "text-rose"}>{r.success ? "pass" : "fail"}</span>
                  <span className="text-muted">{r.query}</span>
                </li>
              ))}
            </ul>
          </div>
        ) : (
          <div className="rounded-2xl border border-line bg-panel p-5">
            <h2 className="font-display text-[17px] font-semibold">Agent end to end</h2>
            <p className="mt-2 text-[14px] text-muted">Not run yet. make eval-llm runs 14 scenarios with the real model.</p>
          </div>
        )}
      </div>
    </div>
  );
}
