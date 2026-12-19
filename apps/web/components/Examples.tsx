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

const FALLBACK: Group[] = [
  { group: "The three task questions", items: [{ q: "Send an invoice for $50 to bob@example.com for web design" }, { q: "What was my total sales volume last month?" }, { q: "Is there a dispute open from user_123?" }] },
  { group: "Invoices", items: [{ q: "Show my 5 most recent invoices" }, { q: "Create a draft invoice to sam@example.com for 2 hours of consulting at $40 per hour" }] },
  { group: "Payments and refunds", items: [{ q: "Create a $30 checkout order for a hoodie and give me the approval link" }] },
  { group: "Reports", items: [{ q: "List my PayPal transactions from the last 7 days" }, { q: "What is my PayPal balance?" }] },
  { group: "Other services (simulated APIs)", items: [{ q: "Create a GitHub issue in acme/api titled Login bug" }, { q: "Text +15551234567 saying your order shipped, using Twilio" }, { q: "Post Deploy done to the Slack channel general" }] },
  { group: "Docs questions (RAG tool)", items: [{ q: "How do PayPal refunds work and how long do I have?" }, { q: "What does UNPROCESSABLE_ENTITY mean in PayPal?" }] },
  { group: "System questions (System Search tool)", items: [{ q: "What tools are available for managing invoices?" }, { q: "What's the status of my last request?" }, { q: "Is anything waiting for my approval?" }] },
];

export function useExamples() {
  const [groups, setGroups] = useState<Group[]>(FALLBACK);
  const [mode, setMode] = useState("");
  useEffect(() => {
    let stop = false;
    let tries = 0;
    const load = () =>
      api("/examples")
        .then((r) => {
          if (r.groups?.length) setGroups(r.groups);
          setMode(r.paypal_mode || "");
        })
        .catch(() => {
          tries += 1;
          if (!stop && tries < 30) setTimeout(load, 5000);
        });
    load();
    return () => {
      stop = true;
    };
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
