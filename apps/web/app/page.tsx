"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { api, getToken, stream, type StreamEvent } from "@/lib/api";
import Trace from "@/components/Trace";
import ConfirmCard from "@/components/ConfirmCard";

type Msg = { role: string; content: string };

const EXAMPLES = [
  "Send an invoice for $50 to bob@example.com for web design",
  "What was my total sales volume last month?",
  "Is there a dispute open from user_123?",
  "Refund 20 dollars on capture CAP-1001",
  "How do PayPal refunds work?",
  "What tools are available for managing invoices?",
  "What's the status of my last request?",
];

export default function Chat() {
  const [threads, setThreads] = useState<any[]>([]);
  const [tid, setTid] = useState<string | null>(null);
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [events, setEvents] = useState<StreamEvent[]>([]);
  const [pending, setPending] = useState<any>(null);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const bottom = useRef<HTMLDivElement>(null);

  const loadThreads = useCallback(async () => setThreads(await api("/threads")), []);

  useEffect(() => {
    if (!getToken()) {
      window.location.href = "/login";
      return;
    }
    loadThreads().catch((e) => setErr(e.message));
  }, [loadThreads]);

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth" });
  }, [msgs, pending]);

  async function openThread(id: string) {
    setTid(id);
    setEvents([]);
    const r = await api(`/threads/${id}/messages`);
    setMsgs(r.messages);
    setPending(r.pending?.[0] || null);
  }

  function handle(e: StreamEvent) {
    setEvents((x) => [...x, e]);
    if (e.event === "run" && e.data.thread_id) setTid(e.data.thread_id);
    if (e.event === "final") setMsgs((m) => [...m, { role: "assistant", content: e.data.text }]);
    if (e.event === "confirmation_required") setPending(e.data);
    if (e.event === "error") setErr(e.data.error);
  }

  async function send(text: string) {
    if (!text.trim() || busy) return;
    setBusy(true);
    setErr("");
    setPending(null);
    setEvents([]);
    setInput("");
    setMsgs((m) => [...m, { role: "user", content: text }]);
    try {
      await stream("/chat", { message: text, thread_id: tid }, handle);
      await loadThreads();
    } catch (x: any) {
      setErr(x.message);
    } finally {
      setBusy(false);
    }
  }

  async function decide(ok: boolean) {
    if (!pending) return;
    setBusy(true);
    const conf = pending;
    setPending(null);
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

  return (
    <div className="chat-layout">
      <aside className="threads">
        <button
          className="primary wide"
          onClick={() => {
            setTid(null);
            setMsgs([]);
            setEvents([]);
            setPending(null);
          }}
        >
          New chat
        </button>
        {threads.map((t) => (
          <div key={t.id} className={`thread ${t.id === tid ? "active" : ""}`}>
            <button className="link left" onClick={() => openThread(t.id)}>
              {t.title}
            </button>
            <button className="x" title="Delete chat" onClick={() => remove(t.id)}>
              ×
            </button>
          </div>
        ))}
      </aside>
      <section className="conversation">
        <div className="messages">
          {!msgs.length && (
            <div className="empty">
              <h2>Ask in plain English</h2>
              <p className="muted">The agent finds the right API among thousands, fills the arguments, asks before moving money, and shows every step on the right.</p>
              <div className="chips">
                {EXAMPLES.map((x) => (
                  <button key={x} className="chip" onClick={() => send(x)}>
                    {x}
                  </button>
                ))}
              </div>
            </div>
          )}
          {msgs.map((m, i) => (
            <div key={i} className={`msg ${m.role}`}>
              {m.content}
            </div>
          ))}
          {pending && <ConfirmCard conf={pending} busy={busy} onDecide={decide} />}
          {busy && <div className="msg assistant muted">Working...</div>}
          {err && <div className="error">{err}</div>}
          <div ref={bottom} />
        </div>
        <form
          className="composer"
          onSubmit={(e) => {
            e.preventDefault();
            send(input);
          }}
        >
          <input value={input} onChange={(e) => setInput(e.target.value)} placeholder="Send an invoice, check disputes, total last month's sales..." disabled={busy} />
          <button className="primary" disabled={busy || !input.trim()}>
            Send
          </button>
        </form>
      </section>
      <aside className="trace-panel">
        <div className="panel-title">Live trace</div>
        <Trace events={events} />
      </aside>
    </div>
  );
}
