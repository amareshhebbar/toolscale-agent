"use client";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, getToken, isGuest, stream, type StreamEvent } from "@/lib/api";
import Trace from "@/components/Trace";
import ConfirmCard from "@/components/ConfirmCard";
import Markdown from "@/components/Markdown";
import { ExampleList, Marquee, useExamples } from "@/components/Examples";

type Meta = { used: string[]; ms?: number; links?: Record<string, string> };
type Msg = { role: string; content: string; meta?: Meta };

function useProgress(events: StreamEvent[], total: number) {
  return useMemo(() => {
    const used = new Set<string>();
    let label = "Reading your request";
    let candidates = 0;
    for (const e of events) {
      const d = e.data || {};
      if (e.event === "plan") label = d.steps?.length ? `Planned ${d.steps.length} step${d.steps.length > 1 ? "s" : ""}` : "Writing the answer";
      if (e.event === "retrieval") {
        candidates += (d.candidates || []).length;
        label = `Searching ${total.toLocaleString()} tools for step ${d.step}`;
      }
      if (e.event === "selection") label = `Picked ${d.tool_id} for step ${d.step}`;
      if (e.event === "validation") label = "Fixing arguments that did not match the schema";
      if (e.event === "tool_result") {
        used.add(d.tool_id);
        label = `Called ${d.tool_id}, HTTP ${d.status || "error"} in ${d.latency_ms} ms`;
      }
      if (e.event === "repair") label = "Fixing the call after an API error";
      if (e.event === "confirmation_required") label = "Waiting for your approval";
      if (e.event === "final") label = "Writing the answer";
    }
    return { label, used: [...used], candidates };
  }, [events, total]);
}

function Composer({ value, setValue, onSend, busy, big, onExamples }: { value: string; setValue: (v: string) => void; onSend: () => void; busy: boolean; big?: boolean; onExamples?: () => void }) {
  const ref = useRef<HTMLTextAreaElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = "0px";
    el.style.height = Math.min(el.scrollHeight, big ? 220 : 160) + "px";
  }, [value, big]);
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        onSend();
      }}
      className={`flex w-full items-end gap-2 rounded-2xl border border-line bg-panel p-2 focus-within:border-peri ${big ? "shadow-[0_0_0_6px_rgba(140,158,255,0.06)]" : ""}`}
    >
      {onExamples && (
        <button type="button" onClick={onExamples} className="shrink-0 rounded-xl px-3 py-2.5 text-[13px] text-muted hover:bg-raised hover:text-text" title="Show example questions">
          Examples
        </button>
      )}
      <textarea
        ref={ref}
        value={value}
        rows={1}
        disabled={busy}
        onChange={(e) => setValue(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            onSend();
          }
        }}
        placeholder="Ask anything about your PayPal account, or any of the other APIs"
        className={`min-h-[44px] flex-1 resize-none bg-transparent px-3 py-2.5 text-text outline-none placeholder:text-dim ${big ? "text-[17px]" : "text-[15px]"}`}
      />
      <button disabled={busy || !value.trim()} className="shrink-0 rounded-xl bg-peri px-4 py-2.5 text-[14px] font-semibold text-ink hover:brightness-110 disabled:opacity-40">
        Send
      </button>
    </form>
  );
}

export default function Chat() {
  const [threads, setThreads] = useState<any[]>([]);
  const [tid, setTid] = useState<string | null>(null);
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [events, setEvents] = useState<StreamEvent[]>([]);
  const [pending, setPending] = useState<any>(null);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [guest, setGuest] = useState(false);
  const [showEx, setShowEx] = useState(false);
  const [traceOpen, setTraceOpen] = useState(true);
  const [total, setTotal] = useState(0);
  const [sources, setSources] = useState<any>(null);
  const [waking, setWaking] = useState(false);
  const { groups, mode } = useExamples();
  const progress = useProgress(events, total);
  const bottom = useRef<HTMLDivElement>(null);
  const runUsed = useRef<Set<string>>(new Set());

  const loadThreads = useCallback(async () => setThreads(await api("/threads")), []);

  useEffect(() => {
    if (!getToken()) {
      window.location.href = "/login/";
      return;
    }
    setGuest(isGuest());
    let stop = false;
    const ping = () =>
      api("/health")
        .then((h) => {
          setTotal(h.tools);
          setWaking(false);
          api("/tools/sources").then(setSources).catch(() => {});
        })
        .catch(() => {
          setWaking(true);
          if (!stop) setTimeout(ping, 5000);
        });
    ping();
    loadThreads().catch(() => {});
    return () => {
      stop = true;
    };
  }, [loadThreads]);

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [msgs, pending, busy]);

  async function openThread(id: string) {
    setTid(id);
    setEvents([]);
    setErr("");
    const r = await api(`/threads/${id}/messages`);
    setMsgs(r.messages);
    setPending(r.pending?.[0] || null);
  }

  function handle(e: StreamEvent) {
    setEvents((x) => [...x, e]);
    const d = e.data || {};
    if (e.event === "run" && d.thread_id) setTid(d.thread_id);
    if (e.event === "tool_result") runUsed.current.add(d.tool_id);
    if (e.event === "final") setMsgs((m) => [...m, { role: "assistant", content: d.text }]);
    if (e.event === "confirmation_required") setPending(d);
    if (e.event === "error") setErr(d.error);
    if (e.event === "done" && d.status !== "awaiting_confirmation") {
      const meta: Meta = { used: [...runUsed.current], ms: d.latency_ms, links: d.trace_links };
      setMsgs((m) => {
        const copy = [...m];
        for (let i = copy.length - 1; i >= 0; i--) {
          if (copy[i].role === "assistant") {
            copy[i] = { ...copy[i], meta };
            break;
          }
        }
        return copy;
      });
    }
  }

  async function send(text: string) {
    if (!text.trim() || busy) return;
    setShowEx(false);
    setBusy(true);
    setErr("");
    setPending(null);
    setEvents([]);
    runUsed.current = new Set();
    setInput("");
    setMsgs((m) => [...m, { role: "user", content: text }]);
    try {
      await stream("/chat", { message: text, thread_id: tid }, handle);
      await loadThreads();
    } catch (x: any) {
      setErr(x.message === "Failed to fetch" ? "Lost the connection to the server. On the free tier it may be waking up or restarting. Wait a minute and send again." : x.message);
    } finally {
      setBusy(false);
    }
  }

  async function decide(ok: boolean) {
    if (!pending) return;
    const conf = pending;
    setPending(null);
    setBusy(true);
    try {
      await stream(`/confirmations/${conf.confirmation_id}`, { approved: ok }, handle);
    } catch (x: any) {
      setErr(x.message);
    } finally {
      setBusy(false);
    }
  }

  async function remove(id: string) {
    await api(`/threads/${id}`, { method: "DELETE" });
    if (id === tid) {
      setTid(null);
      setMsgs([]);
      setEvents([]);
    }
    loadThreads();
  }

  function newChat() {
    setTid(null);
    setMsgs([]);
    setEvents([]);
    setPending(null);
    setErr("");
  }

  const empty = !msgs.length && !busy;

  return (
    <div className="flex h-[calc(100vh-3.5rem)] overflow-hidden">
      <aside className="hidden w-64 shrink-0 flex-col border-r border-line bg-ink md:flex">
        <div className="p-3">
          <button onClick={newChat} className="w-full rounded-xl border border-line bg-panel px-3 py-2.5 text-left text-[14px] font-medium hover:border-peri">
            New chat
          </button>
        </div>
        <div className="flex-1 space-y-0.5 overflow-y-auto px-2 pb-3">
          {threads.map((t) => (
            <div key={t.id} className={`group flex items-center rounded-lg ${t.id === tid ? "bg-raised" : "hover:bg-panel"}`}>
              <button onClick={() => openThread(t.id)} className="min-w-0 flex-1 truncate px-3 py-2 text-left text-[13.5px] text-muted group-hover:text-text">
                {t.title}
              </button>
              <button onClick={() => remove(t.id)} title="Delete chat" className="px-2 text-dim opacity-0 hover:text-rose group-hover:opacity-100">
                ×
              </button>
            </div>
          ))}
          {!threads.length && <p className="px-3 py-2 text-[12.5px] text-dim">Your chats show up here.</p>}
        </div>
      </aside>

      <section className="flex min-w-0 flex-1 flex-col">
        {guest && (
          <div className="border-b border-amber/30 bg-amber/5 px-5 py-2 text-[13px] text-text">
            You are not logged in, so your chats are not stored in the database. They live only in server memory and are cleared when the server restarts.{" "}
            <a href="/login/" className="text-amber underline underline-offset-2">Log in to keep them</a>
          </div>
        )}

        {waking && (
          <div className="border-b border-peri/30 bg-peri/5 px-5 py-2 text-[13px] text-text">
            The server is waking up. On the free tier this takes up to a minute. This page connects on its own when it is ready.
          </div>
        )}

        {empty ? (
          <div className="flex flex-1 flex-col items-center justify-center overflow-y-auto px-5 py-10">
            <h1 className="max-w-3xl text-center font-display text-[42px] font-semibold leading-[1.05] tracking-tight md:text-[60px]">
              Ask once.
              <span className="block text-muted">The agent finds the right API out of {total ? total.toLocaleString() : "thousands"}.</span>
            </h1>
            <p className="mt-5 max-w-2xl text-center text-[15px] leading-relaxed text-muted">
              Type a request in plain English. The agent splits it into steps, searches all {total ? total.toLocaleString() : ""} tools for the 8 that fit each step, fills the arguments, calls the API and answers with real ids.
            </p>
            <p className="mt-2 max-w-2xl text-center text-[13.5px] leading-relaxed text-dim">
              {mode === "mock" ? "PayPal calls go to a built in PayPal mock." : "PayPal calls go to the real PayPal sandbox."} Stripe, GitHub, Twilio and Slack calls go to a server that answers from their API specs. Anything that moves money or deletes data waits for your approval.
            </p>
            <div className="mt-8 w-full max-w-3xl">
              <Composer value={input} setValue={setInput} onSend={() => send(input)} busy={busy} big />
            </div>
            <div className="mt-8 w-full max-w-6xl">
              <Marquee groups={groups} onPick={send} />
            </div>
            <p className="mt-5 text-[12.5px] text-dim">Hover a row to pause it. Click a question to ask it.</p>
            {sources && (
              <p className="mt-6 max-w-2xl text-center text-[13.5px] leading-relaxed text-muted">
                {sources.total.toLocaleString()} tools ={" "}
                <a href={sources.sources.find((x: any) => x.key === "task")?.url} target="_blank" rel="noreferrer" className="text-mint hover:underline">{(sources.by_origin.given || 0).toLocaleString()} from the PayPal Postman collection in the task</a>
                {" "}+ {(sources.by_origin.added || 0).toLocaleString()} from 4 public API specs I added to test scale + {sources.by_origin.built || 0} built in.{" "}
                <a href="/tools/#sources" className="text-peri hover:underline">See every source</a>
              </p>
            )}
          </div>
        ) : (
          <>
            <div className="flex-1 overflow-y-auto">
              <div className="mx-auto flex max-w-3xl flex-col gap-5 px-5 py-8">
                {msgs.map((m, i) =>
                  m.role === "user" ? (
                    <div key={i} className="self-end max-w-[85%] whitespace-pre-wrap rounded-2xl rounded-br-md bg-peri/15 px-4 py-2.5 text-[15px] text-text">
                      {m.content}
                    </div>
                  ) : (
                    <div key={i} className="max-w-full">
                      <div className="rounded-2xl rounded-bl-md border border-line bg-panel px-4 py-3">
                        <Markdown text={m.content} />
                      </div>
                      {m.meta && (
                        <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 px-1 text-[12px] text-dim">
                          <span>
                            Used <b className="font-semibold text-mint">{m.meta.used.length}</b> of {total.toLocaleString()} tools
                          </span>
                          {m.meta.used.length > 0 && <span className="font-mono text-[11px]">{m.meta.used.join(", ")}</span>}
                          {m.meta.ms ? <span>{(m.meta.ms / 1000).toFixed(1)} s</span> : null}
                          {m.meta.links?.langfuse && <a className="text-peri hover:underline" href={m.meta.links.langfuse} target="_blank" rel="noreferrer">Langfuse</a>}
                          {m.meta.links?.langsmith && <a className="text-peri hover:underline" href={m.meta.links.langsmith} target="_blank" rel="noreferrer">LangSmith</a>}
                        </div>
                      )}
                    </div>
                  )
                )}
                {pending && <ConfirmCard conf={pending} busy={busy} onDecide={decide} />}
                {busy && (
                  <div className="flex items-center gap-3 rounded-xl border border-line bg-panel/60 px-4 py-3 text-[13.5px]">
                    <span className="relative flex h-2.5 w-2.5">
                      <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-peri opacity-60" />
                      <span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-peri" />
                    </span>
                    <span className="min-w-0 flex-1 truncate text-text">{progress.label}</span>
                    <span className="shrink-0 text-[12px] text-dim">
                      {progress.used.length} of {total.toLocaleString()} tools used
                    </span>
                  </div>
                )}
                {err && <div className="rounded-xl border border-rose/40 bg-rose/5 px-4 py-3 text-[13.5px] text-rose">{err}</div>}
                <div ref={bottom} />
              </div>
            </div>
            <div className="border-t border-line bg-ink px-5 pb-4 pt-3">
              <div className="mx-auto max-w-3xl">
                {showEx && (
                  <div className="mb-3 max-h-[45vh] overflow-y-auto rounded-2xl border border-line bg-panel p-4">
                    <ExampleList groups={groups} onPick={send} />
                  </div>
                )}
                <Composer value={input} setValue={setInput} onSend={() => send(input)} busy={busy} onExamples={() => setShowEx(!showEx)} />
              </div>
            </div>
          </>
        )}
      </section>

      {traceOpen ? (
        <aside className="hidden w-[380px] shrink-0 flex-col border-l border-line bg-ink lg:flex">
          <div className="flex items-center justify-between border-b border-line px-4 py-3">
            <div>
              <div className="font-display text-[15px] font-semibold">Live trace</div>
              <div className="text-[12px] text-dim">{events.length ? `${progress.used.length} of ${total.toLocaleString()} tools called so far` : "Every step of the next request shows here"}</div>
            </div>
            <button onClick={() => setTraceOpen(false)} className="rounded-md px-2 py-1 text-[12.5px] text-muted hover:bg-raised hover:text-text">
              Hide
            </button>
          </div>
          <div className="flex-1 overflow-y-auto">
            <Trace events={events} total={total} />
          </div>
        </aside>
      ) : (
        <button onClick={() => setTraceOpen(true)} className="hidden shrink-0 border-l border-line px-2 text-[12.5px] text-muted [writing-mode:vertical-rl] hover:bg-panel hover:text-text lg:block">
          Show live trace
        </button>
      )}
    </div>
  );
}
