"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

type Item = { q: string; hint?: string };
type Group = { group: string; items: Item[] };

const ROWS: string[][] = [
  ["The three task questions", "Invoices"],
  ["Payments and refunds", "Reports", "Other services (simulated APIs)"],
  ["Docs questions (RAG tool)", "System questions (System Search tool)", "Safety demo"],
];

const TONE: Record<string, string> = {
  "The three task questions": "bg-peri",
  Invoices: "bg-peri",
  "Payments and refunds": "bg-amber",
  Reports: "bg-mint",
  "Other services (simulated APIs)": "bg-muted",
  "Docs questions (RAG tool)": "bg-mint",
  "System questions (System Search tool)": "bg-peri",
  "Safety demo": "bg-rose",
};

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

function Chip({ item, group, onPick }: { item: Item; group: string; onPick: (q: string) => void }) {
  return (
    <button
      onClick={() => onPick(item.q)}
      title={item.hint ? `${group}. ${item.hint}` : group}
      className="group flex shrink-0 items-center gap-2.5 rounded-full border border-line bg-panel/80 py-2 pl-3 pr-4 text-[14px] text-text transition-colors hover:border-peri hover:bg-raised"
    >
      <span className={`h-2 w-2 shrink-0 rounded-full ${TONE[group] || "bg-muted"}`} aria-hidden />
      <span className="whitespace-nowrap">{item.q}</span>
    </button>
  );
}

export function Marquee({ groups, onPick, speed = 1 }: { groups: Group[]; onPick: (q: string) => void; speed?: number }) {
  const byName = Object.fromEntries(groups.map((g) => [g.group, g]));
  const rows = ROWS.map((names) => names.flatMap((n) => (byName[n]?.items || []).map((it) => ({ it, g: n })))).filter((r) => r.length);
  if (!rows.length) return null;
  return (
    <div className="flex w-full flex-col gap-3" aria-label="Example questions">
      {rows.map((row, i) => {
        const dir = i % 2 === 0 ? "animate-marquee-left" : "animate-marquee-right";
        const loop = row.length < 6 ? [...row, ...row, ...row] : row;
        return (
          <div key={i} className="marquee-mask overflow-hidden">
            <div className={`marquee-track flex w-max gap-3 ${dir}`} style={{ animationDuration: `${(60 + loop.length * 4) / speed}s` }}>
              {[0, 1].map((copy) =>
                loop.map(({ it, g }, j) => <Chip key={`${copy}-${j}`} item={it} group={g} onPick={onPick} />)
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}

export function ExampleList({ groups, onPick }: { groups: Group[]; onPick: (q: string) => void }) {
  return (
    <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
      {groups.map((g) => (
        <div key={g.group}>
          <div className="mb-2 flex items-center gap-2 text-[13px] font-medium text-muted">
            <span className={`h-2 w-2 rounded-full ${TONE[g.group] || "bg-muted"}`} aria-hidden />
            {g.group}
          </div>
          <div className="flex flex-col gap-1.5">
            {g.items.map((it) => (
              <button key={it.q} onClick={() => onPick(it.q)} className="rounded-lg border border-transparent px-3 py-2 text-left text-[14px] text-text hover:border-line hover:bg-raised">
                {it.q}
                {it.hint && <span className="mt-0.5 block text-[12px] text-dim">{it.hint}</span>}
              </button>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
