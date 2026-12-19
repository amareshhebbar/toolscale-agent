"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { CODE, code } from "@/lib/repo";

const ORIGIN: Record<string, { label: string; chip: string }> = {
  given: { label: "From the task", chip: "bg-mint/15 text-mint" },
  added: { label: "Added by me", chip: "bg-peri/15 text-peri" },
  built: { label: "Built in", chip: "bg-amber/15 text-amber" },
};

const EFFECT: Record<string, string> = {
  read: "border-mint/40 text-mint",
  write: "border-peri/40 text-peri",
  money: "border-amber/40 text-amber",
  destructive: "border-rose/40 text-rose",
};

export default function Tools() {
  const [q, setQ] = useState("");
  const [service, setService] = useState("");
  const [effect, setEffect] = useState("");
  const [origin, setOrigin] = useState("");
  const [sources, setSources] = useState<any>(null);
  const [data, setData] = useState<any>({ items: [], total: 0 });
  const [stats, setStats] = useState<any>(null);
  const [detail, setDetail] = useState<any>(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    api("/tools/stats").then(setStats).catch((e) => setErr(e.message));
    api("/tools/sources").then(setSources).catch(() => {});
    const o = new URLSearchParams(window.location.search).get("origin");
    if (o) setOrigin(o);
  }, []);

  useEffect(() => {
    const t = setTimeout(() => {
      const p = new URLSearchParams({ q, service, side_effect: effect, origin, limit: "60" });
      api(`/tools?${p}`).then(setData).catch((e) => setErr(e.message));
    }, 200);
    return () => clearTimeout(t);
  }, [q, service, effect, origin]);

  const services = stats ? Object.entries(stats.by_service as Record<string, number>).sort((a, b) => b[1] - a[1]) : [];

  return (
    <div className="mx-auto max-w-6xl px-5 py-10">
      <h1 className="font-display text-[40px] font-semibold leading-tight tracking-tight">{stats ? stats.total.toLocaleString() : ""} tools, all generated from API specs</h1>
      <p className="mt-3 max-w-3xl text-[15.5px] leading-relaxed text-muted">
        A tool here is one API operation: a method, a path and a JSON schema for its arguments. A parser builds them from Postman and OpenAPI files. None is hand written.
      </p>
      <p className="mt-2 max-w-3xl text-[15.5px] leading-relaxed text-muted">
        The model never sees this full list. For each step of a request, a search ranks all of them and the model gets only the top 8. Type a request in the search box below to see that ranking.
      </p>

      {sources && (
        <section id="sources" className="mt-8">
          <h2 className="font-display text-[22px] font-semibold">Where the {sources.total.toLocaleString()} come from</h2>
          <p className="mt-2 font-mono text-[14px] text-text">
            <span className="text-mint">{(sources.by_origin.given || 0).toLocaleString()} given in the task</span>
            <span className="text-dim"> + </span>
            <span className="text-peri">{(sources.by_origin.added || 0).toLocaleString()} added by me</span>
            <span className="text-dim"> + </span>
            <span className="text-amber">{sources.by_origin.built || 0} built in</span>
            <span className="text-dim"> = </span>
            {sources.total.toLocaleString()}
          </p>
          <p className="mt-2 max-w-3xl text-[14px] leading-relaxed text-muted">
            The task gave one dataset, the PayPal Postman collection, and asked how the design would scale to hundreds of APIs from many services. So I added four public API specs and measured it. Each card links to the original file and to the code that parses it.
          </p>
          <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {sources.sources.map((s: any) => (
              <div key={s.key} className={`flex flex-col rounded-2xl border bg-panel p-4 ${s.origin === "given" ? "border-mint/50 sm:col-span-2 lg:col-span-3" : "border-line"}`}>
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <span className={`rounded-full px-2 py-0.5 text-[11.5px] font-medium ${ORIGIN[s.origin].chip}`}>{ORIGIN[s.origin].label}</span>
                    <h3 className="mt-2 font-display text-[17px] font-semibold">{s.label}</h3>
                  </div>
                  <div className="text-right">
                    <div className={`font-display text-[26px] font-semibold leading-none ${s.origin === "given" ? "text-mint" : "text-text"}`}>{s.tools.toLocaleString()}</div>
                    <div className="mt-1 text-[12px] text-dim">tools</div>
                  </div>
                </div>
                <p className="mt-2 flex-1 text-[13.5px] leading-relaxed text-muted">{s.note}</p>
                <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-[13px]">
                  {s.url && (
                    <a href={s.url} target="_blank" rel="noreferrer" className="text-peri hover:underline">
                      Original file
                    </a>
                  )}
                  {s.code && (
                    <a href={code(s.code)} target="_blank" rel="noreferrer" className="text-peri hover:underline">
                      Code on GitHub
                    </a>
                  )}
                  <button onClick={() => { setOrigin(s.origin); setService(""); }} className="text-muted hover:text-text">
                    List these tools
                  </button>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      <input
        value={q}
        onChange={(e) => setQ(e.target.value)}
        placeholder="Type a request, for example: refund a captured payment"
        className="mt-7 w-full rounded-2xl border border-line bg-panel px-5 py-4 text-[17px] text-text outline-none placeholder:text-dim focus:border-peri"
      />

      <div className="mt-4 flex flex-wrap gap-2">
        <button onClick={() => setService("")} className={`rounded-full border px-3 py-1.5 text-[13px] ${!service ? "border-peri bg-peri/10 text-text" : "border-line text-muted hover:text-text"}`}>
          All services
        </button>
        {services.map(([s, n]) => (
          <button key={s} onClick={() => setService(s === service ? "" : s)} className={`rounded-full border px-3 py-1.5 text-[13px] ${service === s ? "border-peri bg-peri/10 text-text" : "border-line text-muted hover:text-text"}`}>
            {s} <span className="text-dim">{n}</span>
          </button>
        ))}
        <span className="mx-1 w-px self-stretch bg-line" />
        {["given", "added", "built"].map((o) => (
          <button key={o} onClick={() => setOrigin(o === origin ? "" : o)} className={`rounded-full border px-3 py-1.5 text-[13px] ${origin === o ? "border-mint bg-mint/10 text-text" : "border-line text-muted hover:text-text"}`}>
            {ORIGIN[o].label}
          </button>
        ))}
        <span className="mx-1 w-px self-stretch bg-line" />
        {["read", "write", "money", "destructive"].map((e) => (
          <button key={e} onClick={() => setEffect(e === effect ? "" : e)} className={`rounded-full border px-3 py-1.5 text-[13px] ${effect === e ? EFFECT[e] + " bg-raised" : "border-line text-muted hover:text-text"}`}>
            {e}
          </button>
        ))}
      </div>

      {err && <div className="mt-4 rounded-xl border border-rose/40 bg-rose/5 px-4 py-3 text-[13.5px] text-rose">{err}</div>}

      <p className="mt-6 text-[13px] text-dim">
        {origin ? `${ORIGIN[origin].label}. ` : ""}{q ? `Top ${data.items.length} for this request, ranked by keyword search plus vector search plus rerank${data.timings ? ` in ${data.timings.total_ms.toFixed(1)} ms` : ""}. The agent would show the model the first 8.` : `${data.total.toLocaleString()} tools match the filters. Showing the first 60. Click a row for its full schema.`}
      </p>

      <div className="mt-2 overflow-x-auto rounded-2xl border border-line">
        <table className="w-full min-w-[820px] table-fixed text-left text-[13.5px]">
          <colgroup>
            <col className="w-[34%]" />
            <col />
            <col className="w-[24%]" />
            <col className="w-[110px]" />
            {q && <col className="w-[80px]" />}
          </colgroup>
          <thead className="sticky top-0 bg-panel text-[12.5px] text-muted">
            <tr>
              <th className="px-4 py-3 font-medium">Tool</th>
              <th className="px-4 py-3 font-medium">What it does</th>
              <th className="px-4 py-3 font-medium">Call</th>
              <th className="px-4 py-3 font-medium">Effect</th>
              {q && <th className="px-4 py-3 text-right font-medium">Score</th>}
            </tr>
          </thead>
          <tbody>
            {data.items.map((t: any) => (
              <tr key={t.tool_id} onClick={() => api(`/tools/${t.tool_id}`).then(setDetail)} className="cursor-pointer border-t border-line/60 hover:bg-panel">
                <td className="px-4 py-2.5">
                  <div className="truncate font-mono text-[12.5px] text-text" title={t.tool_id}>{t.tool_id}</div>
                  {t.origin && <span className={`mt-1 inline-block rounded-full px-1.5 py-px text-[10.5px] ${ORIGIN[t.origin]?.chip}`}>{ORIGIN[t.origin]?.label}</span>}
                </td>
                <td className="px-4 py-2.5 text-muted">{t.summary}</td>
                <td className="truncate px-4 py-2.5 font-mono text-[11.5px] text-dim" title={`${t.method} ${t.path}`}>
                  {t.method} {t.path}
                </td>
                <td className="px-4 py-2.5">
                  <span className={`rounded border px-1.5 py-px text-[11px] ${EFFECT[t.side_effect]}`}>{t.side_effect}</span>
                </td>
                {q && <td className="px-4 py-2.5 text-right tabular-nums text-muted">{t.score}</td>}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {detail && (
        <div className="fixed inset-0 z-20 flex justify-end bg-ink/70" onClick={() => setDetail(null)}>
          <div className="h-full w-full max-w-2xl overflow-y-auto border-l border-line bg-panel p-6" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-start justify-between gap-4">
              <h2 className="break-all font-mono text-[16px] text-text">{detail.id}</h2>
              <button onClick={() => setDetail(null)} className="rounded-md px-2 py-1 text-[13px] text-muted hover:bg-raised hover:text-text">Close</button>
            </div>
            {detail.origin && <span className={`mt-3 inline-block rounded-full px-2 py-0.5 text-[12px] ${ORIGIN[detail.origin]?.chip}`}>{ORIGIN[detail.origin]?.label}</span>}
            <p className="mt-3 text-[14.5px] leading-relaxed text-muted">{detail.description || detail.summary}</p>
            <div className="mt-3 overflow-x-auto whitespace-nowrap rounded-lg bg-ink px-3 py-2 font-mono text-[12px] text-dim">
              {detail.method} {detail.base_url}
              {detail.path}
            </div>
            <h3 className="mt-6 font-display text-[16px] font-semibold">Argument schema (what the model must fill)</h3>
            <pre className="mt-2 max-h-[45vh] overflow-auto rounded-xl border border-line bg-ink p-3 font-mono text-[12px] leading-relaxed text-muted">{JSON.stringify(detail.params, null, 2)}</pre>
            <h3 className="mt-6 font-display text-[16px] font-semibold">Example requests stored with this tool for search</h3>
            <ul className="mt-2 space-y-1.5">
              {(detail.examples || []).map((x: string) => (
                <li key={x} className="rounded-lg bg-ink px-3 py-2 text-[13.5px] text-muted">{x}</li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </div>
  );
}
