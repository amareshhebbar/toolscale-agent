"use client";
import { useState } from "react";
import { api, setToken } from "@/lib/api";

export default function Login() {
  const [mode, setMode] = useState<"login" | "signup">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr("");
    try {
      const r = await api(`/auth/${mode}`, { method: "POST", body: JSON.stringify({ email, password }) });
      setToken(r.token, false);
      window.location.href = "/";
    } catch (x: any) {
      setErr(x.message);
    } finally {
      setBusy(false);
    }
  }

  async function guest() {
    setBusy(true);
    setErr("");
    try {
      const r = await api("/auth/guest", { method: "POST" });
      setToken(r.token, true);
      window.location.href = "/";
    } catch (x: any) {
      setErr(x.message);
      setBusy(false);
    }
  }

  return (
    <div className="center">
      <div className="login-wrap">
        <div className="card login">
          <h1>Use without login</h1>
          <p className="muted small">Start chatting right away. You are not logged in, so your chats are not stored in the database. They live only in server memory and are cleared when the server restarts.</p>
          <button className="primary" disabled={busy} onClick={guest}>
            Continue without login
          </button>
        </div>
        <form className="card login" onSubmit={submit}>
          <h1>{mode === "login" ? "Log in" : "Create account"}</h1>
          <p className="muted small">Log in to keep your chats and request history in the database.</p>
          <label>
            Email
            <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
          </label>
          <label>
            Password
            <input type="password" value={password} minLength={6} onChange={(e) => setPassword(e.target.value)} required />
          </label>
          {err && <div className="error">{err}</div>}
          <button className="ghost" disabled={busy}>
            {busy ? "Please wait" : mode === "login" ? "Log in" : "Sign up"}
          </button>
          <button type="button" className="link" onClick={() => setMode(mode === "login" ? "signup" : "login")}>
            {mode === "login" ? "New here? Create an account" : "Have an account? Log in"}
          </button>
        </form>
      </div>
    </div>
  );
}
