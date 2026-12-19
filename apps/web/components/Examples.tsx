"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

type Group = { group: string; items: { q: string; hint?: string }[] };

export function useExamples() {
  const [groups, setGroups] = useState<Group[]>([]);
  const [mode, setMode] = useState("");
  useEffect(() => {
    api("/examples")
      .then((r) => {
        setGroups(r.groups || []);
        setMode(r.paypal_mode || "");
      })
      .catch(() => setGroups([]));
  }, []);
  return { groups, mode };
}

export default function Examples({ groups, onPick, compact = false }: { groups: Group[]; onPick: (q: string) => void; compact?: boolean }) {
  if (!groups.length) return null;
  return (
    <div className={compact ? "examples compact" : "examples"}>
      {groups.map((g) => (
        <div key={g.group} className="ex-group">
          <div className="ex-title">{g.group}</div>
          {g.items.map((it) => (
            <button key={it.q} className="chip ex" onClick={() => onPick(it.q)} title={it.hint || it.q}>
              <span>{it.q}</span>
              {it.hint && <span className="ex-hint">{it.hint}</span>}
            </button>
          ))}
        </div>
      ))}
    </div>
  );
}
