"use client";
import { useEffect, useState } from "react";
import { api, setToken } from "@/lib/api";

export default function Login() {
  const [open, setOpen] = useState<"" | "login" | "signup">("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [total, setTotal] = useState(0);

  useEffect(() => {
    api("/health").then((h) => setTotal(h.tools)).catch(() => {});
  }, []);

  async function guest() {
    setBusy(true);
    setErr("");
    try {
      const r = await api("/auth/guest", { method: "POST" });
      setToken(r.token, true);
      window.location.href = "/";
    } catch (x: any) {
      setErr(x.message === "Failed to fetch" ? "Cannot reach the API. Start it with make api, or wait a minute if the server is waking up." : x.message);
      setBusy(false);
    }
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!open) return;
    setBusy(true);
    setErr("");
    try {
      const r = await api(`/auth/${open}`, { method: "POST", body: JSON.stringify({ email, password }) });
      setToken(r.token, false);
      window.location.href = "/";
    } catch (x: any) {
      setErr(x.message === "Failed to fetch" ? "Cannot reach the API. Start it with make api, or wait a minute if the server is waking up." : x.message);
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-[calc(100vh-3.5rem)] items-center justify-center px-5 py-12">
      <div className="w-full max-w-xl">
        <h1 className="font-display text-[44px] font-semibold leading-[1.05] tracking-tight md:text-[56px]">
          One chat.
          <span className="block text-muted">Thousands of APIs behind it.</span>
        </h1>
        <p className="mt-4 max-w-lg text-[15.5px] leading-relaxed text-muted">
          ToolScale is a chat agent over {total ? total.toLocaleString() : "thousands of"} API operations. For each step of your request it searches them, gives the model the best 8, and calls the API. Anything that moves money asks you first.
        </p>

        <button onClick={guest} disabled={busy} className="mt-8 w-full rounded-2xl bg-peri px-6 py-4 text-left font-display text-[20px] font-semibold text-ink hover:brightness-110 disabled:opacity-60">
          {busy && !open ? "Starting" : "Continue without login"}
          <span className="mt-0.5 block font-sans text-[13.5px] font-normal text-ink/70">Nothing is stored in the database. Chats live in server memory until it restarts.</span>
        </button>

        {err && <div className="mt-4 rounded-xl border border-rose/40 bg-rose/5 px-4 py-3 text-[13.5px] text-rose">{err}</div>}

        {!open ? (
          <p className="mt-5 text-[14px] text-muted">
            Want your chats saved?{" "}
            <button onClick={() => setOpen("login")} className="text-peri hover:underline">Log in</button> or{" "}
            <button onClick={() => setOpen("signup")} className="text-peri hover:underline">create an account</button>.
          </p>
        ) : (
          <form onSubmit={submit} className="mt-6 space-y-3 rounded-2xl border border-line bg-panel p-5">
            <div className="flex items-center justify-between">
              <h2 className="font-display text-[18px] font-semibold">{open === "login" ? "Log in" : "Create an account"}</h2>
              <button type="button" onClick={() => setOpen("")} className="text-[13px] text-dim hover:text-text">Close</button>
            </div>
            <label className="block text-[13px] text-muted">
              Email
              <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} className="mt-1 w-full rounded-lg border border-line bg-ink px-3 py-2.5 text-[15px] text-text outline-none focus:border-peri" />
            </label>
            <label className="block text-[13px] text-muted">
              Password
              <input type="password" required minLength={6} value={password} onChange={(e) => setPassword(e.target.value)} className="mt-1 w-full rounded-lg border border-line bg-ink px-3 py-2.5 text-[15px] text-text outline-none focus:border-peri" />
            </label>
            <button disabled={busy} className="w-full rounded-lg border border-peri px-4 py-2.5 text-[14px] font-semibold text-peri hover:bg-peri hover:text-ink disabled:opacity-50">
              {busy ? "Please wait" : open === "login" ? "Log in" : "Create account"}
            </button>
            <button type="button" onClick={() => setOpen(open === "login" ? "signup" : "login")} className="w-full text-center text-[13px] text-muted hover:text-text">
              {open === "login" ? "New here? Create an account" : "Have an account? Log in"}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
