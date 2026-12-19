"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function Tools() {
  const [q, setQ] = useState("");
  const [service, setService] = useState("");
  const [effect, setEffect] = useState("");
  const [data, setData] = useState<any>({ items: [], total: 0 });
  const [stats, setStats] = useState<any>(null);
  const [detail, setDetail] = useState<any>(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    api("/tools/stats").then(setStats).catch((e) => setErr(e.message));
  }, []);

  useEffect(() => {
    const t = setTimeout(() => {
      const p = new URLSearchParams({ q, service, side_effect: effect, limit: "50" });
      api(`/tools?${p}`).then(setData).catch((e) => setErr(e.message));
    }, 200);
    return () => clearTimeout(t);
  }, [q, service, effect]);

  return (
    <div className="page">
      <h1>Tool registry</h1>
      {stats && (
        <p className="muted">
          {stats.total.toLocaleString()} tools in {Object.keys(stats.by_service).length} services and {stats.groups} groups. Generated from the PayPal Postman collection and OpenAPI specs, no hand written tools.
        </p>
      )}
      <div className="filters">
        <input placeholder="Search like the agent does, e.g. refund a payment" value={q} onChange={(e) => setQ(e.target.value)} />
        <select value={service} onChange={(e) => setService(e.target.value)}>
          <option value="">All services</option>
          {stats && Object.keys(stats.by_service).map((s) => <option key={s} value={s}>{s} ({stats.by_service[s]})</option>)}
        </select>
        <select value={effect} onChange={(e) => setEffect(e.target.value)}>
          <option value="">Any effect</option>
          {["read", "write", "money", "destructive"].map((s) => <option key={s} value={s}>{s}</option>)}
        </select>
      </div>
      {err && <div className="error">{err}</div>}
      <div className="muted small">{q ? `Top ${data.items.length} by hybrid retrieval${data.timings ? ` in ${data.timings.total_ms.toFixed(1)} ms` : ""}` : `${data.total.toLocaleString()} matching tools, first 50 shown`}</div>
      <table className="grid">
        <thead>
          <tr>
            <th>Tool</th>
            <th>Summary</th>
            <th>Method</th>
            <th>Effect</th>
            {q && <th className="num">Score</th>}
          </tr>
        </thead>
        <tbody>
          {data.items.map((t: any) => (
            <tr key={t.tool_id} onClick={() => api(`/tools/${t.tool_id}`).then(setDetail)} className="clickable">
              <td className="mono">{t.tool_id}</td>
              <td>{t.summary}</td>
              <td className="mono small">{t.method} {t.path}</td>
              <td><span className={`tag ${t.side_effect}`}>{t.side_effect}</span></td>
              {q && <td className="num">{t.score}</td>}
            </tr>
          ))}
        </tbody>
      </table>
      {detail && (
        <div className="drawer" onClick={() => setDetail(null)}>
          <div className="card" onClick={(e) => e.stopPropagation()}>
            <div className="row between">
              <h2 className="mono">{detail.id}</h2>
              <button className="ghost" onClick={() => setDetail(null)}>Close</button>
            </div>
            <p>{detail.description || detail.summary}</p>
            <div className="mono small">{detail.method} {detail.base_url}{detail.path}</div>
            <h3>Arguments schema</h3>
            <pre className="json">{JSON.stringify(detail.params, null, 1)}</pre>
            <h3>Synthetic queries used for retrieval</h3>
            <ul>{(detail.examples || []).map((x: string) => <li key={x}>{x}</li>)}</ul>
          </div>
        </div>
      )}
    </div>
  );
}
