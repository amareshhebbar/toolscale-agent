"use client";
import type { StreamEvent } from "@/lib/api";

function Details({ label, value }: { label: string; value: any }) {
  const text = typeof value === "string" ? value : JSON.stringify(value, null, 2);
  if (!text || text === "{}" || text === "null") return null;
  return (
    <details className="group mt-2">
      <summary className="cursor-pointer select-none text-[12px] text-dim hover:text-muted">{label}</summary>
      <pre className="mt-1.5 max-h-64 overflow-auto whitespace-pre rounded-lg border border-line bg-ink p-2.5 font-mono text-[11.5px] leading-relaxed text-muted">{text}</pre>
    </details>
  );
}

function Badge({ tone, children }: { tone: "ok" | "bad" | "warn" | "info" | "money"; children: React.ReactNode }) {
  const cls = {
    ok: "border-mint/40 text-mint",
    bad: "border-rose/40 text-rose",
    warn: "border-amber/40 text-amber",
    money: "border-amber/40 text-amber",
    info: "border-peri/40 text-peri",
  }[tone];
  return <span className={`rounded border px-1.5 py-px text-[11px] font-medium ${cls}`}>{children}</span>;
}

const effectTone = (e: string) => (e === "money" || e === "destructive" ? "money" : e === "read" ? "ok" : "info");

function Card({ title, right, children, accent }: { title: React.ReactNode; right?: React.ReactNode; children?: React.ReactNode; accent?: string }) {
  return (
    <div className={`rounded-xl border bg-panel px-3 py-2.5 ${accent || "border-line"}`}>
      <div className="flex items-center justify-between gap-2">
        <div className="min-w-0 text-[13px] text-text">{title}</div>
        {right && <div className="flex shrink-0 items-center gap-1.5 text-[11.5px] text-dim">{right}</div>}
      </div>
      {children}
    </div>
  );
}

function Item({ e, total }: { e: StreamEvent; total: number }) {
  const d = e.data || {};
  switch (e.event) {
    case "plan":
      if (d.reply) return <Card title="Planner: no API call needed, answering directly" />;
      if (d.clarify) return <Card title="Planner: one detail is missing, asking you" accent="border-amber/40" />;
      return (
        <Card title={<span className="font-medium">Planner split the request into {(d.steps || []).length} step{(d.steps || []).length === 1 ? "" : "s"}</span>}>
          <ol className="mt-2 space-y-1.5">
            {(d.steps || []).map((s: any) => (
              <li key={s.id} className="flex gap-2 text-[12.5px] text-muted">
                <span className="font-mono text-[11px] text-peri">{s.id}</span>
                <span>
                  {s.goal}
                  {s.depends_on?.length ? <span className="text-dim"> (after {s.depends_on.join(", ")})</span> : null}
                </span>
              </li>
            ))}
          </ol>
        </Card>
      );
    case "retrieval": {
      const c = d.candidates || [];
      const max = Math.max(...c.map((x: any) => x.score || 0), 0.0001);
      return (
        <Card
          title={<span>Router: top 8 of {total ? total.toLocaleString() : "all"} tools for <span className="font-mono text-[11.5px] text-peri">{d.step}</span>{d.retry ? " (new search)" : ""}</span>}
          right={d.timings?.cache_hit ? <Badge tone="ok">cached</Badge> : d.timings?.total_ms ? <span>{Math.round(d.timings.total_ms)} ms</span> : null}
        >
          <div className="mt-2 space-y-1">
            {c.slice(0, 8).map((x: any, i: number) => (
              <div key={x.tool_id} className="flex items-center gap-2">
                <div className="h-1.5 w-14 shrink-0 overflow-hidden rounded-full bg-raised">
                  <div className={`h-full rounded-full ${i === 0 ? "bg-mint" : "bg-peri/60"}`} style={{ width: `${Math.max(6, ((x.score || 0) / max) * 100)}%` }} />
                </div>
                <span className={`truncate font-mono text-[11.5px] ${i === 0 ? "text-text" : "text-muted"}`}>{x.tool_id}</span>
              </div>
            ))}
          </div>
        </Card>
      );
    }
    case "validation":
      return (
        <Card title="Schema check failed, model is fixing the arguments" right={<Badge tone="warn">fixing</Badge>} accent="border-amber/40">
          <Details label="Errors" value={d.errors} />
        </Card>
      );
    case "selection":
      return (
        <Card title={<span>Model picked <span className="font-mono text-[12px] text-text">{d.tool_id}</span></span>} right={<Badge tone={effectTone(d.side_effect)}>{d.side_effect}</Badge>}>
          {d.reason && <p className="mt-1 text-[12px] text-dim">{d.reason}</p>}
          <Details label="Arguments" value={d.args} />
        </Card>
      );
    case "confirmation_required":
      return <Card title="Paused: this call moves money or deletes data" right={<Badge tone="warn">paused</Badge>} accent="border-amber/50" />;
    case "confirmation_result":
      return (
        <Card
          title={d.approved?.length ? "You approved the action" : "You rejected the action"}
          right={<Badge tone={d.approved?.length ? "ok" : "bad"}>{d.approved?.length ? "approved" : "rejected"}</Badge>}
        />
      );
    case "tool_result":
      return (
        <Card
          title={<span>HTTP call <span className="font-mono text-[12px] text-text">{d.tool_id}</span></span>}
          right={
            <>
              <span>{d.latency_ms} ms</span>
              <Badge tone={d.ok ? "ok" : "bad"}>{d.status || "error"}</Badge>
            </>
          }
          accent={d.ok ? "border-line" : "border-rose/40"}
        >
          {d.request?.url && (
            <div className="mt-1 overflow-x-auto whitespace-nowrap font-mono text-[11px] text-dim">
              {d.request.method} {d.request.url}
            </div>
          )}
          {d.error && <p className="mt-1.5 text-[12px] text-rose">{d.error}</p>}
          <Details label="Response" value={d.preview} />
        </Card>
      );
    case "repair":
      return <Card title="API returned an error, model is fixing the call" right={<Badge tone="warn">repair</Badge>} accent="border-amber/40"><p className="mt-1 text-[12px] text-amber">{d.error}</p></Card>;
    case "error":
      return <Card title="Request failed" accent="border-rose/50"><p className="mt-1 text-[12px] text-rose">{d.error}</p></Card>;
    case "done":
      return (
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 px-1 text-[12px] text-dim">
          <span>Finished in {(d.latency_ms / 1000).toFixed(1)} s</span>
          {d.trace_links?.langfuse && <a className="text-peri hover:underline" href={d.trace_links.langfuse} target="_blank" rel="noreferrer">Langfuse trace</a>}
          {d.trace_links?.langsmith && <a className="text-peri hover:underline" href={d.trace_links.langsmith} target="_blank" rel="noreferrer">LangSmith trace</a>}
        </div>
      );
    default:
      return null;
  }
}

export default function Trace({ events, total = 0 }: { events: StreamEvent[]; total?: number }) {
  if (!events.length)
    return <p className="px-4 py-4 text-[13px] leading-relaxed text-dim">Each request shows its plan, the tools the search found, the tool picked, every API call, repairs and approvals here.</p>;
  return (
    <div className="space-y-2.5 p-3">
      {events.map((e, i) => (
        <Item key={i} e={e} total={total} />
      ))}
    </div>
  );
}
