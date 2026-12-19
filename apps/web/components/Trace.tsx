"use client";
import type { StreamEvent } from "@/lib/api";

function Json({ v }: { v: any }) {
  return <pre className="json">{typeof v === "string" ? v : JSON.stringify(v, null, 1)}</pre>;
}

function Item({ e }: { e: StreamEvent }) {
  const d = e.data || {};
  switch (e.event) {
    case "run":
      return <div className="tr muted">Run {String(d.run_id).slice(0, 8)}</div>;
    case "plan":
      if (d.reply) return <div className="tr"><b>Plan</b> direct reply, no tools</div>;
      if (d.clarify) return <div className="tr"><b>Plan</b> needs clarification</div>;
      return (
        <div className="tr">
          <b>Plan</b>
          <ol>
            {(d.steps || []).map((s: any) => (
              <li key={s.id}>
                <span className="tag">{s.id}</span> {s.goal} {s.depends_on?.length ? <span className="muted">after {s.depends_on.join(", ")}</span> : null}
              </li>
            ))}
          </ol>
        </div>
      );
    case "retrieval":
      return (
        <div className="tr">
          <b>Retrieve {d.step}</b> {d.retry ? <span className="tag warn">retry</span> : null}
          <span className="muted"> {d.timings?.total_ms ? `${d.timings.total_ms} ms` : d.timings?.cache_hit ? "cache hit" : ""}</span>
          <table className="mini">
            <tbody>
              {(d.candidates || []).slice(0, 8).map((c: any) => (
                <tr key={c.tool_id}>
                  <td className="mono">{c.tool_id}</td>
                  <td className="num">{c.score?.toFixed?.(3)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
    case "validation":
      return <div className="tr"><b>Validation</b> <span className="tag warn">repair</span> <Json v={d.errors} /></div>;
    case "selection":
      return (
        <div className="tr">
          <b>Select {d.step}</b> <span className="mono">{d.tool_id}</span> <span className={`tag ${d.side_effect}`}>{d.side_effect}</span>
          <Json v={d.args} />
        </div>
      );
    case "confirmation_required":
      return <div className="tr"><b>Waiting for approval</b></div>;
    case "confirmation_result":
      return <div className="tr"><b>Approval</b> approved {d.approved?.join(", ") || "none"} · cancelled {d.cancelled?.join(", ") || "none"}</div>;
    case "tool_result":
      return (
        <div className="tr">
          <b>Call {d.step}</b> <span className="mono">{d.tool_id}</span> <span className={`tag ${d.ok ? "ok" : "bad"}`}>{d.status || "ERR"}</span>
          <span className="muted"> {d.latency_ms} ms</span>
          {d.request?.url && <div className="mono small">{d.request.method} {d.request.url}</div>}
          {d.error ? <div className="error small">{d.error}</div> : <Json v={d.preview} />}
        </div>
      );
    case "repair":
      return <div className="tr"><b>Repair {d.step}</b> <span className="error small">{d.error}</span></div>;
    case "error":
      return <div className="tr error">{d.error}</div>;
    case "done":
      return (
        <div className="tr muted">
          Done · {d.status} · {d.latency_ms} ms
          {d.trace_links?.langfuse && (
            <>
              {" · "}
              <a href={d.trace_links.langfuse} target="_blank" rel="noreferrer">Langfuse trace</a>
            </>
          )}
          {d.trace_links?.langsmith && (
            <>
              {" · "}
              <a href={d.trace_links.langsmith} target="_blank" rel="noreferrer">LangSmith trace</a>
            </>
          )}
        </div>
      );
    default:
      return null;
  }
}

export default function Trace({ events }: { events: StreamEvent[] }) {
  if (!events.length) return <div className="muted pad">The live trace of each request shows here: plan, retrieved tools with scores, chosen tool and arguments, HTTP calls, repairs and approvals.</div>;
  return (
    <div className="trace">
      {events.map((e, i) => (
        <Item key={i} e={e} />
      ))}
    </div>
  );
}
